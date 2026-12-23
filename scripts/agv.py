# 1 = arrancar   2 = parar   t = desenhar a pista   q = sair

import asyncio
import math
import re
import struct
import sys
import termios
import tty

import matplotlib.pyplot as plt
from bleak import BleakClient

MAC = "20:D1:01:79:78:0B"                          # JDY-23
UART = "0000ffe1-0000-1000-8000-00805f9b34fb"

R_DIR = 0.01712     # raio da roda direita (m)
R_ESQ = 0.01688     # raio da roda esquerda (m)
B = 0.109           # distancia entre rodas (m)
DT = 0.005          # 5 ms entre amostras

# Amostra de 16 bytes, igual a struct telem do firmware:
# sample, w_target_right, w_target_left, w_right, w_left, v_bat, position, w_car_ref
FMT = '<H4hH2h'
SIZE = 16

# Linha de estado que o carro manda a cada 100 ms: "ligado,v_ref,bateria\n"
STATUS = re.compile(rb'([01]),(-?\d+\.\d+),(\d+)\n')

dados = bytearray()     # tudo o que chega do carro
a_receber = False       # True enquanto chegam os dados da pista


def ao_receber(_, d):
    dados.extend(d)


async def mostrar_estado():
    # A cada meio segundo mostra a ultima linha de estado que chegou
    while True:
        await asyncio.sleep(0.5)
        if a_receber:
            continue
        linhas = STATUS.findall(dados)
        del dados[:dados.rfind(b'\n') + 1]     # deita fora as linhas ja lidas
        if linhas:
            ligado, v_ref, bat = linhas[-1]
            estado = "DESLIGADO"
            if ligado == b'1':
                estado = "LIGADO"
            print(f"\r{estado:9s} | v_ref {float(v_ref):.2f} m/s | bateria {int(bat)}%   ", end="", flush=True)


def ler_amostras(raw):
    # Uma amostra so e aceite se a seguinte estiver 16 bytes a frente, com o
    # numero 'sample' a seguir. Se nao estiver, perdeu-se algum byte:
    # avanca 1 byte e volta a procurar.
    amostras = []
    i = 0
    while i + 2 * SIZE <= len(raw):
        v = struct.unpack_from(FMT, raw, i)
        seguinte = struct.unpack_from('<H', raw, i + SIZE)[0]
        # Velocidades acima de 100 rad/s sao impossiveis: e lixo
        if seguinte == (v[0] + 1) & 0xFFFF and abs(v[3]) < 10000 and abs(v[4]) < 10000:
            amostras.append((v[0], v[3] / 100, v[4] / 100))   # sample, w_right, w_left (rad/s)
            i += SIZE
        else:
            i += 1
    return amostras


def odometria(amostras):
    x, y, th = 0.0, 0.0, math.pi / 2                # comeca em (0,0), virado para cima
    xs, ys = [x], [y]
    for (s0, r, l), (s1, _, _) in zip(amostras, amostras[1:]):
        passos = (s1 - s0) & 0xFFFF
        if passos > 200:                            # numero de amostra absurdo: e lixo, salta
            continue
        dt = passos * DT                            # se faltarem amostras, o passo e maior
        v = (R_DIR * r + R_ESQ * l) / 2             # velocidade para a frente
        w = (R_DIR * r - R_ESQ * l) / B             # velocidade de rotacao
        x += v * math.cos(th + w * dt / 2) * dt
        y += v * math.sin(th + w * dt / 2) * dt
        th += w * dt
        xs.append(x)
        ys.append(y)
    return xs, ys


async def desenhar_pista(carro):
    global a_receber
    a_receber = True
    await carro.write_gatt_char(UART, b'2', response=False)     # para o carro
    await asyncio.sleep(0.3)
    dados.clear()
    await carro.write_gatt_char(UART, b't', response=False)     # pede os dados
    print("\nA receber os dados...")

    # O envio acabou quando voltam as linhas de estado
    while not STATUS.search(dados, 64):
        await asyncio.sleep(0.5)
    raw = bytes(dados)
    a_receber = False

    amostras = ler_amostras(raw)
    if len(amostras) < 2:
        print("Nao chegaram dados.")
        return
    print(f"{len(amostras)} amostras recebidas")

    xs, ys = odometria(amostras)
    plt.plot(xs, ys)
    plt.plot(xs[0], ys[0], 'go', label='inicio')
    plt.plot(xs[-1], ys[-1], 'rs', label='fim')
    plt.axis('equal')
    plt.xlabel('x (m)')
    plt.ylabel('y (m)')
    plt.title('Pista')
    plt.legend()
    plt.show()


async def main():
    print("A ligar ao carro...")
    async with BleakClient(MAC) as carro:
        await carro.start_notify(UART, ao_receber)
        asyncio.create_task(mostrar_estado())

        # Le uma tecla de cada vez, sem precisar de Enter
        antigo = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin)
        try:
            while True:
                cmd = await asyncio.to_thread(sys.stdin.read, 1)
                if cmd == 'q':
                    break
                if cmd == '1' or cmd == '2':
                    await carro.write_gatt_char(UART, cmd.encode(), response=False)
                if cmd == 't':
                    await desenhar_pista(carro)
        finally:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, antigo)


asyncio.run(main())
