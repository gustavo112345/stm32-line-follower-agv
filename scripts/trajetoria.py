"""
Trajetoria do AGV: recebe as velocidades das rodas do micro, faz as contas e desenha.

Uso: python3 trajetoria.py
     Enter = arrancar o carro, Enter outra vez = parar e desenhar
"""

import asyncio
import math
import re
import struct

import matplotlib.pyplot as plt
from bleak import BleakClient

MAC_ADDRESS = "20:D1:01:79:78:0B"                    # JDY-23
UART_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"

R_DIR = 0.01712
R_ESQ = 0.01688      # raio da roda (m)
B = 0.109      # distancia entre rodas (m)
DT = 0.005     # 5 ms entre amostras

# Amostra de 16 bytes (igual a struct telem do firmware):
# sample, w_target_right, w_target_left, w_right, w_left, v_bat, position, w_car_ref
FMT = '<H4hH2h'
SIZE = 16

    
# 1. Receber os bytes do micro
async def receive():
    data = bytearray()
    async with BleakClient(MAC_ADDRESS) as client:
        await client.start_notify(UART_UUID, lambda _, d: data.extend(d))
        await asyncio.to_thread(input, "Ligado. Enter para arrancar...")
        await client.write_gatt_char(UART_UUID, b'1')
        await asyncio.to_thread(input, "Enter para parar e receber...")
        await client.write_gatt_char(UART_UUID, b'2')
        await asyncio.sleep(0.3)
        data.clear()                                  # deita fora o que chegou antes
        await client.write_gatt_char(UART_UUID, b't')
        # O envio acabou quando voltam as linhas de estado do micro ("1,0.50,87\n")
        while not re.search(rb'[01],-?\d+\.\d+,\d+\n', data[64:]):
            await asyncio.sleep(0.5)
    return bytes(data)


# 2. Bytes -> velocidades das rodas
def unpack(raw):
    # Uma amostra so e aceite se a seguinte estiver 16 bytes a frente, com o
    # numero 'sample' a seguir. Se nao estiver, perdeu-se algum byte: avanca
    # 1 byte e volta a procurar, em vez de parar.
    samples = []
    prev = None
    i = 0
    while i + 2 * SIZE <= len(raw):
        v = struct.unpack_from(FMT, raw, i)
        nxt = struct.unpack_from('<H', raw, i + SIZE)[0]
        ok = nxt == (v[0] + 1) & 0xFFFF
        if ok and prev is not None:
            steps = (v[0] - prev) & 0xFFFF
            ok = 1 <= steps <= 200                    # deita fora numeros absurdos
        if ok:
            samples.append((v[0], v[3] / 100, v[4] / 100))   # sample, w_right, w_left (rad/s)
            prev = v[0]
            i += SIZE
        else:
            i += 1
    return samples


# 3. Velocidades -> posicao (odometria)
def odometry(samples):
    x, y, th = 0.0, 0.0, math.pi / 2                  # comeca em (0,0), virado para cima
    xs, ys = [x], [y]
    for (s0, r, l), (s1, _, _) in zip(samples, samples[1:]):
        dt = ((s1 - s0) & 0xFFFF) * DT                # se faltarem amostras, o passo e maior
        v = (R_DIR * r + R_ESQ * l) / 2               # velocidade para a frente
        w = (R_DIR * r - R_ESQ * l) / B               # velocidade de rotacao
        th_mid = th + w * dt / 2                      # angulo a meio do passo
        x += v * math.cos(th_mid) * dt
        y += v * math.sin(th_mid) * dt
        th += w * dt
        xs.append(x)
        ys.append(y)
    return xs, ys, th


# 4. Desenhar
raw = asyncio.run(receive())
samples = unpack(raw)
xs, ys, th = odometry(samples)
print(f"rodou {math.degrees(th - math.pi / 2):.0f} graus")

total = ((samples[-1][0] - samples[0][0]) & 0xFFFF) + 1
fecho = math.hypot(xs[-1] - xs[0], ys[-1] - ys[0])
print(f"{len(samples)} de {total} amostras, erro de fecho {fecho * 100:.1f} cm")

plt.plot(xs, ys)
plt.plot(xs[0], ys[0], 'go', label='inicio')
plt.plot(xs[-1], ys[-1], 'rs', label='fim')
plt.axis('equal')
plt.xlabel('x (m)')
plt.ylabel('y (m)')
plt.title('Trajetoria por odometria')
plt.legend()
plt.show()
