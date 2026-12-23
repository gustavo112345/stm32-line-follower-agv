"""
Telemetria do AGV: liga ao JDY-23, deixa controlar o carro e, quando carregas
em 't', para o carro, pede o buffer gravado no STM32 e mostra os graficos.

Teclas:  1 = arrancar   2 = parar   + / - = velocidade   t = enviar telemetria   q = sair

Uso:
    python3 telemetry_plot.py -m            telemetria dos motores (rodas, bateria, PD)
    python3 telemetry_plot.py -p            telemetria da posicao (5 sensores IR, PD)
    python3 telemetry_plot.py -m -n 1       so 1 passagem (mais rapido, sem votacao)
    python3 telemetry_plot.py -m telem_AAAAMMDD_HHMMSS_p*.bin
                                            volta a processar uma captura antiga
                                            (um .bin por passagem)

O modo tem de bater com a struct telem que esta gravada no firmware.

Formato de cada amostra (16 bytes, little-endian), igual a struct telem
(modo motors; o modo position esta descrito no dicionario MODES, mais abaixo):
    uint16 sample
    int16  w_target_right, w_target_left, w_right, w_left   (rad/s x100)
    uint16 v_bat                                            (V x1000)
    int16  position                                         (x100)
    int16  w_car_ref                                        (rad/s x100)
"""

import asyncio
import csv
import os
import re
import struct
import sys
import time
from datetime import datetime

from bleak import BleakScanner, BleakClient

if os.name == 'nt':
    import msvcrt
else:
    import select
    import termios
    import tty

MAC_ADDRESS = "20:D1:01:79:78:0B"
UART_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"

# Formatos de cada modo, iguais a struct telem do firmware.
# As escalas sao as TELEM_SCALE_* do telemetry.h (ordem dos campos depois do sample).
MODES = {
    'motors': {
        'fmt': '<H4hH2h',
        'fields': ['sample', 'w_target_right', 'w_target_left', 'w_right', 'w_left',
                   'v_bat', 'position', 'w_car_ref'],
        'scales': (100.0, 100.0, 100.0, 100.0, 1000.0, 100.0, 100.0),
    },
    'position': {
        'fmt': '<H7h',
        'fields': ['sample', 'ir0', 'ir1', 'ir2', 'ir3', 'ir4', 'position', 'w_car_ref'],
        'scales': (1000.0,) * 5 + (100.0, 100.0),
    },
}

# Preenchidos pelo set_mode() a partir dos argumentos da linha de comandos
MODE = None
SAMPLE_FMT = None
FIELDS = None
SCALES = None
SAMPLE_SIZE = None


def set_mode(mode):
    global MODE, SAMPLE_FMT, FIELDS, SCALES, SAMPLE_SIZE
    MODE = mode
    SAMPLE_FMT = MODES[mode]['fmt']
    FIELDS = MODES[mode]['fields']
    SCALES = MODES[mode]['scales']
    SAMPLE_SIZE = struct.calcsize(SAMPLE_FMT)   # 16 nos dois modos

DT = 0.005                                      # 5 ms entre amostras
MIN_RUN = 4            # amostras seguidas para aceitar um bloco
BUFFER_SIZE = 2000     # igual ao BUFFER_SIZE do telemetry.c
IDLE_TIMEOUT = 2.0      # s sem chegar nada -> acabou
MAX_PASSES = 3          # por defeito; muda-se com -n (o STM32 guarda o buffer ate voltar a arrancar)
MAX_TIMEOUT = 120.0     # s no maximo para o envio todo

# Linha de estado que o main manda a cada 100 ms: "%d,%f,%u\n"
STATUS_LINE = re.compile(rb'[01],-?\d+\.\d+,\d+\n')

rx_text = ""
capturing = False
capture = bytearray()
last_rx = 0.0


def notification_handler(sender, data):
    global rx_text, last_rx
    last_rx = time.monotonic()

    if capturing:
        capture.extend(data)
        return

    # Fora da captura so chegam as linhas de estado: mostra a ultima
    rx_text += data.decode('utf-8', errors='ignore')
    while '\n' in rx_text:
        line, rx_text = rx_text.split('\n', 1)
        parts = line.strip().split(',')
        if len(parts) == 3:
            estado = "A ANDAR" if parts[0] == '1' else "PARADO"
            print(f"\r{estado:8s} | v_ref {parts[1]:>9s} | bateria {parts[2]:>3s}%   ", end="", flush=True)


def get_key():
    if os.name == 'nt':
        if msvcrt.kbhit():
            return msvcrt.getch().decode('utf-8', errors='ignore')
        return None
    ready, _, _ = select.select([sys.stdin], [], [], 0)
    return sys.stdin.read(1) if ready else None


def _consecutive(a, b):
    """True se b e a amostra a seguir a a (o sample de 16 bits da a volta aos 65535)."""
    return (b - a) & 0xFFFF == 1


def _scan(raw, min_run, accept):
    """Procura sequencias de pelo menos min_run amostras seguidas."""
    found = {}
    i = 0
    n = len(raw)
    while i + min_run * SAMPLE_SIZE <= n:
        first = struct.unpack_from('<H', raw, i)[0]
        if not accept(first) or any(
                not _consecutive(struct.unpack_from('<H', raw, i + (k - 1) * SAMPLE_SIZE)[0],
                                 struct.unpack_from('<H', raw, i + k * SAMPLE_SIZE)[0])
                for k in range(1, min_run)):
            i += 1
            continue
        # Cada amostra so e aceite se a seguinte tambem estiver no sitio certo:
        # se se perderam bytes dentro de uma amostra, o 'sample' dela ainda bate
        # certo mas os valores nao, e e a seguinte que denuncia o problema.
        j = i
        while j + 2 * SAMPLE_SIZE <= n:
            cur = struct.unpack_from(SAMPLE_FMT, raw, j)
            nxt = struct.unpack_from(SAMPLE_FMT, raw, j + SAMPLE_SIZE)
            if not _consecutive(cur[0], nxt[0]) or not accept(cur[0]):
                break
            found[cur[0]] = cur
            j += SAMPLE_SIZE
        i = j + 1
    return found


def _unwrap(keys):
    """Devolve uma funcao que torna o sample de 16 bits continuo (sem a volta aos 65535)."""
    if keys and max(keys) - min(keys) > 32768:
        return lambda k: k + 65536 if k < 32768 else k
    return lambda k: k


def parse_samples(raw):
    """Recupera as amostras mesmo com bytes perdidos pelo caminho.

    1.a passagem: so aceita blocos com MIN_RUN amostras seguidas, para ter a
    certeza de que sao amostras e nao lixo. Isso da a gama de numeros validos.
    2.a passagem: dentro dessa gama aceita tambem pedacos curtos (2 amostras),
    que ficam entre perdas muito proximas.
    Devolve tuplos (sample, valores ja convertidos para as unidades reais).
    """
    found = _scan(raw, MIN_RUN, lambda s: True)
    if not found:
        return []
    uw = _unwrap(list(found))
    # Bytes perdidos podem desalinhar a leitura e fabricar numeros 'sample'
    # absurdos. O buffer tem no maximo BUFFER_SIZE amostras seguidas, por isso
    # fica-se so com as que estao perto da mediana.
    keys = sorted(uw(k) for k in found)
    med = keys[len(keys) // 2]
    found = {k: v for k, v in found.items() if abs(uw(k) - med) <= BUFFER_SIZE}
    lo = min(uw(k) for k in found)
    hi = max(uw(k) for k in found)
    found.update(_scan(raw, 2, lambda s: lo <= uw(s) <= hi + 1))

    out = []
    for k in sorted(found, key=uw):
        v = found[k]
        out.append((uw(k),) + tuple(x / sc for x, sc in zip(v[1:], SCALES)))
    return out


async def dump(client, stop_car=True):
    """Pede a telemetria (parando antes o carro) e devolve os bytes recebidos."""
    global capturing, last_rx

    if stop_car:
        print("\n\nA parar o carro e a pedir a telemetria...")
        await client.write_gatt_char(UART_UUID, b'2', response=False)
        await asyncio.sleep(0.3)

    capture.clear()
    capturing = True
    last_rx = time.monotonic()
    start = last_rx
    await client.write_gatt_char(UART_UUID, b't', response=False)

    while True:
        await asyncio.sleep(0.1)
        now = time.monotonic()
        # As linhas de estado voltam quando o envio acaba. Salta os primeiros
        # 64 bytes, onde pode estar o resto de uma linha que ja vinha a caminho.
        if len(capture) > 64 and STATUS_LINE.search(capture, 64):
            break
        if now - last_rx > IDLE_TIMEOUT or now - start > MAX_TIMEOUT:
            break
        print(f"\r  recebidos {len(capture):6d} bytes (~{len(capture) // SAMPLE_SIZE} amostras)", end="", flush=True)

    capturing = False
    dur = max(last_rx - start, 1e-3)
    print(f"\r  recebidos {len(capture):6d} bytes em {dur:.1f} s "
          f"({len(capture) / dur:.0f} bytes/s).            ")
    return bytes(capture)


def save_csv(samples, path):
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['t_s'] + FIELDS)
        s0 = samples[0][0]
        for s in samples:
            w.writerow([f"{(s[0] - s0) * DT:.3f}"] + list(s))


def plot_pd(ax, t, pos, w_car):
    """Entrada e saida do PD de posicao, cada uma com o seu eixo."""
    ax.plot(t, pos, color='tab:green', label='position')
    ax.axhline(0, color='gray', lw=0.8)
    ax.set_ylabel('position', color='tab:green')
    ax.set_xlabel('tempo (s)')
    axb = ax.twinx()
    axb.plot(t, w_car, color='tab:purple', alpha=0.8, label='w_car_ref')
    axb.set_ylabel('w_car_ref (rad/s)', color='tab:purple')
    lines = ax.get_lines()[:1] + axb.get_lines()
    ax.legend(lines, [l.get_label() for l in lines], loc='upper right')
    ax.grid(True, alpha=0.3)


def plot_sensores(samples, png_path):
    import matplotlib.pyplot as plt

    s0 = samples[0][0]
    t = [(s[0] - s0) * DT for s in samples]
    col = list(zip(*samples))
    ir = col[1:6]
    pos, w_car = col[6], col[7]
    soma = [sum(v) for v in zip(*ir)]

    fig, ax = plt.subplots(3, 1, sharex=True, figsize=(11, 8))
    fig.suptitle(f"Sensores IR ({len(samples)} amostras, {t[-1]:.2f} s)")

    # Indice como no normalizedADC (peso -32, -16, 0, 16, 32)
    nomes = ['ir0 (peso -32)', 'ir1 (peso -16)', 'ir2 (meio)', 'ir3 (peso +16)', 'ir4 (peso +32)']
    for v, nome in zip(ir, nomes):
        ax[0].plot(t, v, label=nome)
    ax[0].axhline(0.5, color='gray', ls=':', lw=0.8)
    ax[0].set_ylabel('leitura normalizada')
    ax[0].set_ylim(-0.05, 1.05)
    ax[0].legend(loc='upper right', fontsize=8, ncol=5)
    ax[0].grid(True, alpha=0.3)

    ax[1].plot(t, soma, color='black', label='soma dos 5')
    ax[1].axhline(0.15, color='red', ls='--', lw=1, label='limiar linha perdida (0.15)')
    ax[1].set_ylabel('soma')
    ax[1].legend(loc='upper right')
    ax[1].grid(True, alpha=0.3)

    plot_pd(ax[2], t, pos, w_car)

    fig.tight_layout()
    fig.savefig(png_path, dpi=120)
    plt.show()


def plot(samples, png_path):
    if MODE == 'position':
        plot_sensores(samples, png_path)
        return

    import matplotlib.pyplot as plt

    s0 = samples[0][0]
    t = [(s[0] - s0) * DT for s in samples]
    col = list(zip(*samples))
    tgt_r, tgt_l, w_r, w_l, vbat, pos, w_car = col[1:]

    fig, ax = plt.subplots(3, 1, sharex=True, figsize=(11, 8))
    fig.suptitle(f"Telemetria AGV ({len(samples)} amostras, {t[-1]:.2f} s, "
                 f"bateria {vbat[0]:.2f} -> {vbat[-1]:.2f} V)")

    ax[0].plot(t, tgt_r, '--', label='alvo')
    ax[0].plot(t, w_r, label='medida')
    ax[0].set_ylabel('roda dir (rad/s)')

    ax[1].plot(t, tgt_l, '--', label='alvo')
    ax[1].plot(t, w_l, label='medida')
    ax[1].set_ylabel('roda esq (rad/s)')

    plot_pd(ax[2], t, pos, w_car)

    for a in ax[:2]:
        a.grid(True, alpha=0.3)
        a.legend(loc='upper right')

    fig.tight_layout()
    fig.savefig(png_path, dpi=120)
    plt.show()


def vote_samples(raws):
    """Junta as passagens por votacao.

    O JDY-23 perde bytes espalhados. Uma amostra pode faltar numa passagem ou
    chegar corrompida (o numero 'sample' bate certo mas os valores nao).
    Cada passagem e lida em separado e, para cada amostra, fica o valor que
    aparece igual em pelo menos 2 passagens. Se so chegou numa passagem, fica
    essa. Se chegou em varias mas sem 2 iguais, e deitada fora.
    Devolve (amostras, numero de amostras rejeitadas).
    """
    copies = {}
    for raw in raws:
        for s in parse_samples(raw):
            copies.setdefault(s[0], []).append(s)

    out = []
    rejected = 0
    for k in sorted(copies):
        best = None
        best_n = 0
        for c in copies[k]:
            n = copies[k].count(c)
            if n > best_n:
                best = c
                best_n = n
        if best_n >= 2 or len(copies[k]) == 1:
            out.append(best)
        else:
            rejected += 1
    return out, rejected


async def dump_passes(client):
    """Pede o buffer MAX_PASSES vezes e devolve uma lista com os bytes de cada passagem."""
    raws = [await dump(client, stop_car=True)]
    for n in range(2, MAX_PASSES + 1):
        print(f"  passagem {n}/{MAX_PASSES}...")
        await asyncio.sleep(0.5)
        raws.append(await dump(client, stop_car=False))
    return raws


async def run():
    print(f"A procurar o JDY-23 ({MAC_ADDRESS})...")
    device = await BleakScanner.find_device_by_address(MAC_ADDRESS, timeout=10.0)
    if not device:
        print("Modulo nao encontrado.")
        return None

    raw = None
    async with BleakClient(device) as client:
        await client.start_notify(UART_UUID, notification_handler)
        print("Ligado.  1 arrancar | 2 parar | +/- velocidade | t telemetria | q sair\n")

        old = None
        if os.name != 'nt':
            old = termios.tcgetattr(sys.stdin)
            tty.setcbreak(sys.stdin.fileno())
        try:
            while True:
                key = get_key()
                if key == 'q':
                    break
                if key in ('1', '2', '+', '-'):
                    await client.write_gatt_char(UART_UUID, key.encode(), response=False)
                if key == 't':
                    raw = await dump_passes(client)
                    break
                await asyncio.sleep(0.05)
        finally:
            if old is not None:
                termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
            await client.stop_notify(UART_UUID)
    return raw


def process(raws):
    samples, rejected = vote_samples(raws)
    if not samples:
        print("Nao encontrei amostras validas nos dados recebidos.")
        return

    first, last = samples[0][0], samples[-1][0]
    expected = last - first + 1
    lost = expected - len(samples)
    print(f"Amostras validas: {len(samples)} de {expected} ({first} a {last}), "
          f"{expected * DT:.2f} s, {len(raws)} passagens.")
    if rejected > 0:
        print(f"Rejeitadas {rejected} amostras por as passagens nao concordarem.")
    if lost > 0:
        print(f"Aviso: faltam {lost} amostras ({100 * lost / expected:.1f}%). "
              f"Experimenta mais passagens com -n.")

    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    csv_path = f"telem_{stamp}.csv"
    png_path = f"telem_{stamp}.png"
    save_csv(samples, csv_path)
    print(f"Guardado: {csv_path} e {png_path}")
    plot(samples, png_path)


def parse_args():
    import argparse
    ap = argparse.ArgumentParser(description="Telemetria do AGV por BLE (JDY-23).")
    modo = ap.add_mutually_exclusive_group(required=True)
    modo.add_argument('-m', '--motors', action='store_const', dest='mode', const='motors',
                      help="rodas (alvo e medida), bateria, position e w_car_ref")
    modo.add_argument('-p', '--position', action='store_const', dest='mode', const='position',
                      help="5 sensores IR normalizados, position e w_car_ref")
    ap.add_argument('-n', '--passes', type=int, default=MAX_PASSES,
                    help=f"quantas vezes pede o buffer (por defeito {MAX_PASSES})")
    ap.add_argument('bin', nargs='*',
                    help="ficheiros .bin antigos (um por passagem) para voltar a processar (sem ligar ao carro)")
    args = ap.parse_args()
    if args.passes < 1:
        ap.error("-n tem de ser pelo menos 1")
    return args


if __name__ == "__main__":
    args = parse_args()
    set_mode(args.mode)
    MAX_PASSES = args.passes

    # Com .bin, volta a processar uma captura antiga
    if args.bin:
        raws = []
        for path in args.bin:
            with open(path, 'rb') as f:
                raws.append(f.read())
        process(raws)
        sys.exit(0)

    print(f"Modo: {MODE} | passagens: {MAX_PASSES}")

    try:
        data = asyncio.run(run())
    except KeyboardInterrupt:
        data = None
        print("\nA sair...")
    if data:
        stamp = datetime.now().strftime('telem_%Y%m%d_%H%M%S')
        for i, raw in enumerate(data, start=1):
            with open(f"{stamp}_p{i}.bin", 'wb') as f:
                f.write(raw)
        print(f"Bytes recebidos guardados em {stamp}_p1.bin a _p{len(data)}.bin")
        process(data)
