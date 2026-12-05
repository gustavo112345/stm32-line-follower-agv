"""
Telemetria do AGV: liga ao JDY-23, deixa controlar o carro e, quando carregas
em 't', para o carro, pede o buffer gravado no STM32 e mostra os graficos.

Teclas:  1 = arrancar   2 = parar   + / - = velocidade   t = enviar telemetria   q = sair

Os bytes recebidos ficam num .bin. Para os voltar a processar sem o carro:
    python telemetry_plot.py telem_AAAAMMDD_HHMMSS.bin

Formato de cada amostra (32 bytes, little-endian), igual a struct telem:
    uint32 sample
    float  w_target_right, w_target_left, w_right, w_left, volt_right, volt_left, v_bat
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

SAMPLE_FMT = '<I7f'
SAMPLE_SIZE = struct.calcsize(SAMPLE_FMT)      # 32
DT = 0.005                                      # 5 ms entre amostras
FIELDS = ['sample', 'w_target_right', 'w_target_left', 'w_right', 'w_left',
          'volt_right', 'volt_left', 'v_bat']

MIN_RUN = 4            # amostras seguidas para aceitar um bloco
IDLE_TIMEOUT = 2.0      # s sem chegar nada -> acabou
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


def _scan(raw, min_run, accept):
    """Procura sequencias de pelo menos min_run amostras seguidas."""
    found = {}
    i = 0
    n = len(raw)
    while i + min_run * SAMPLE_SIZE <= n:
        first = struct.unpack_from('<I', raw, i)[0]
        if not accept(first) or any(
                struct.unpack_from('<I', raw, i + k * SAMPLE_SIZE)[0] != first + k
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
            if nxt[0] != cur[0] + 1 or not accept(cur[0]):
                break
            found[cur[0]] = cur
            j += SAMPLE_SIZE
        i = j + 1
    return found


def parse_samples(raw):
    """Recupera as amostras mesmo com bytes perdidos pelo caminho.

    1.a passagem: so aceita blocos com MIN_RUN amostras seguidas, para ter a
    certeza de que sao amostras e nao lixo. Isso da a gama de numeros validos.
    2.a passagem: dentro dessa gama aceita tambem pedacos curtos (2 amostras),
    que ficam entre perdas muito proximas.
    """
    found = _scan(raw, MIN_RUN, lambda s: True)
    if not found:
        return []
    lo, hi = min(found), max(found)
    found.update(_scan(raw, 2, lambda s: lo <= s <= hi + 1))
    return [found[k] for k in sorted(found)]


async def dump(client):
    """Para o carro, pede a telemetria e devolve os bytes recebidos."""
    global capturing, last_rx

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


def plot(samples, png_path):
    import matplotlib.pyplot as plt

    s0 = samples[0][0]
    t = [(s[0] - s0) * DT for s in samples]
    col = list(zip(*samples))
    tgt_r, tgt_l, w_r, w_l, u_r, u_l, vbat = col[1:]

    fig, ax = plt.subplots(3, 1, sharex=True, figsize=(11, 8))
    fig.suptitle(f"Telemetria AGV ({len(samples)} amostras, {t[-1]:.2f} s)")

    ax[0].plot(t, tgt_r, '--', label='alvo')
    ax[0].plot(t, w_r, label='medida')
    ax[0].set_ylabel('roda dir (rad/s)')

    ax[1].plot(t, tgt_l, '--', label='alvo')
    ax[1].plot(t, w_l, label='medida')
    ax[1].set_ylabel('roda esq (rad/s)')

    ax[2].plot(t, u_r, label='tensao dir')
    ax[2].plot(t, u_l, label='tensao esq')
    ax[2].plot(t, vbat, ':', color='gray', label='v_bat')
    ax[2].plot(t, [-v for v in vbat], ':', color='gray')
    ax[2].set_ylabel('tensao (V)')
    ax[2].set_xlabel('tempo (s)')

    for a in ax:
        a.grid(True, alpha=0.3)
        a.legend(loc='upper right')

    fig.tight_layout()
    fig.savefig(png_path, dpi=120)
    plt.show()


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
                    raw = await dump(client)
                    break
                await asyncio.sleep(0.05)
        finally:
            if old is not None:
                termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
            await client.stop_notify(UART_UUID)
    return raw


def process(raw):
    samples = parse_samples(raw)
    if not samples:
        print("Nao encontrei amostras validas nos dados recebidos.")
        return

    first, last = samples[0][0], samples[-1][0]
    expected = last - first + 1
    lost = expected - len(samples)
    print(f"Amostras validas: {len(samples)} de {expected} ({first} a {last}), "
          f"{expected * DT:.2f} s.")
    lost_bytes = expected * SAMPLE_SIZE - len(raw)
    if lost_bytes > 0:
        print(f"Bytes recebidos: {len(raw)} de ~{expected * SAMPLE_SIZE} "
              f"(perderam-se ~{lost_bytes} bytes, {100 * lost_bytes / (expected * SAMPLE_SIZE):.1f}%).")
    if lost > 0:
        print(f"Aviso: faltam {lost} amostras ({100 * lost / expected:.1f}%). "
              f"O BLE perdeu bytes: aumenta o SEND_PAUSE_MS no telemetry.c.")

    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    csv_path = f"telem_{stamp}.csv"
    png_path = f"telem_{stamp}.png"
    save_csv(samples, csv_path)
    print(f"Guardado: {csv_path} e {png_path}")
    plot(samples, png_path)


if __name__ == "__main__":
    # python telemetry_plot.py ficheiro.bin  -> volta a processar uma captura antiga
    if len(sys.argv) > 1:
        with open(sys.argv[1], 'rb') as f:
            process(f.read())
        sys.exit(0)

    try:
        data = asyncio.run(run())
    except KeyboardInterrupt:
        data = None
        print("\nA sair...")
    if data:
        bin_path = datetime.now().strftime('telem_%Y%m%d_%H%M%S.bin')
        with open(bin_path, 'wb') as f:
            f.write(data)
        print(f"Bytes recebidos guardados em {bin_path}")
        process(data)
