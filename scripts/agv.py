# Menu do carro por Bluetooth, com gravação da telemetria e desenho do percurso (Linux)
# Instalar uma vez: pip install bleak matplotlib

import asyncio
import csv
import math
import select
import struct
import sys
import termios
import time
import tty

import matplotlib.pyplot as plt
from bleak import BleakScanner, BleakClient

MAC_ADDRESS = "20:D1:01:79:78:0B"
UART_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"

R_RIGHT = 0.01720    # raio da roda direita (m)
R_LEFT = 0.01680     # raio da roda esquerda (m)
B = 0.110            # distância entre as rodas (m)
DT = 0.005           # tempo entre amostras (s)

SAMPLE_SIZE = 16     # bytes de cada amostra, número (uint16) + 7 valores (int16)
MAX_SAMPLE = 65536   # o número da amostra volta a 0 depois de 65535
MAX_GAP = 50         # máximo de amostras perdidas seguidas
SEND_TIME = 10       # o carro demora cerca de 8 s a enviar tudo
COLUMNS = ["sample", "w_target_right", "w_target_left", "w_right", "w_left", "v_bat", "position", "w_car_ref"]

robot_state = {"status": "STOPPED", "speed": 0.0, "battery": 0}
rx_buffer = bytearray()
receiving = False    # True enquanto chega a telemetria


def render_menu():
    print("\033[2J\033[H", end="")
    print("==================MENU=====================")
    print(f"          STATUS     : {robot_state['status']}")
    print("          PRESS \"1\" TO START")
    print("          PRESS \"2\" TO STOP")
    print(f"          BASE SPEED : {robot_state['speed']:.2f}  (+ / -)")
    print(f"          BATTERY    : {robot_state['battery']}%")
    print("          PRESS \"t\" TO GET TELEMETRY")
    print("          PRESS \"q\" TO QUIT")
    print("===========================================", flush=True)


# Corre sempre que chegam bytes do carro
def notification_handler(sender, data):
    rx_buffer.extend(data)
    if receiving:
        return

    # Linha de estado: "ligado,velocidade,bateria\n"
    while b"\n" in rx_buffer:
        end = rx_buffer.index(b"\n")
        parts = rx_buffer[:end].decode(errors="ignore").split(",")
        del rx_buffer[:end + 1]
        try:
            running, speed, battery = int(parts[0]), float(parts[1]), int(parts[2])
        except (ValueError, IndexError):
            continue    # linha incompleta
        robot_state["status"] = "STOPPED"
        if running == 1:
            robot_state["status"] = "RUNNING"
        robot_state["speed"] = speed
        robot_state["battery"] = battery
        render_menu()


# Separa os bytes em amostras. Uma amostra só conta se o número dela vier pouco depois
# do da última e se a seguinte tiver o número a seguir. Se não, perderam-se bytes, e
# avança um byte de cada vez até voltar a acertar.
def parse_samples(raw):
    samples = []
    i = 0
    while i + 2 * SAMPLE_SIZE <= len(raw):
        s = struct.unpack_from("<H7h", raw, i)
        next_number = struct.unpack_from("<H", raw, i + SAMPLE_SIZE)[0]
        valid = next_number == (s[0] + 1) % MAX_SAMPLE
        if samples and (s[0] - samples[-1][0]) % MAX_SAMPLE > MAX_GAP:
            valid = False
        if valid:
            samples.append([s[0], s[1] / 100, s[2] / 100, s[3] / 100, s[4] / 100, s[5] / 1000, s[6] / 100, s[7] / 100])
            i += SAMPLE_SIZE
        else:
            i += 1
    return samples


# Soma os pequenos passos do carro para obter o percurso
def odometry(samples):
    x, y, angle = 0.0, 0.0, 0.0
    xs, ys = [x], [y]
    for s, s_next in zip(samples, samples[1:]):
        dt = (s_next[0] - s[0]) % MAX_SAMPLE * DT        # se faltarem amostras, o passo é maior
        w_right = (s[3] + s_next[3]) / 2                # média entre as duas amostras
        w_left = (s[4] + s_next[4]) / 2
        v = (R_RIGHT * w_right + R_LEFT * w_left) / 2    # velocidade do carro
        w = (R_RIGHT * w_right - R_LEFT * w_left) / B    # rotação do carro
        x += v * math.cos(angle + w * dt / 2) * dt
        y += v * math.sin(angle + w * dt / 2) * dt
        angle += w * dt
        xs.append(x)
        ys.append(y)
    return xs, ys


def save_csv(samples):
    name = time.strftime("telem_%Y%m%d_%H%M%S.csv")
    with open(name, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(samples)
    print(f"{len(samples)} samples saved in {name}")


def plot(samples):
    t = [(s[0] - samples[0][0]) % MAX_SAMPLE * DT for s in samples]
    xs, ys = odometry(samples)
    fig, (path, wheel, line) = plt.subplots(1, 3, figsize=(16, 5))

    path.plot(xs, ys)
    path.plot(xs[0], ys[0], "go", label="início")
    path.plot(xs[-1], ys[-1], "rs", label="fim")
    path.set_title("Percurso (m)")
    path.axis("equal")
    path.legend()

    wheel.plot(t, [s[1] for s in samples], label="pedida")
    wheel.plot(t, [s[3] for s in samples], label="medida")
    wheel.set_title("Velocidade da roda direita (rad/s)")
    wheel.set_xlabel("Tempo (s)")
    wheel.legend()

    line.plot(t, [-s[6] for s in samples])
    line.set_title("Erro de posição (mm)")
    line.set_xlabel("Tempo (s)")

    plt.tight_layout()
    plt.show()


async def send(client, command):
    await client.write_gatt_char(UART_UUID, command.encode(), response=False)


async def get_telemetry(client):
    global receiving
    await send(client, "2")    # para o carro
    await asyncio.sleep(0.5)
    receiving = True
    rx_buffer.clear()
    await send(client, "t")    # pede a telemetria
    print("Receiving telemetry...")
    await asyncio.sleep(SEND_TIME)
    samples = parse_samples(rx_buffer)
    rx_buffer.clear()
    receiving = False

    if len(samples) < 2:
        print("No data. Start the car first.")
        await asyncio.sleep(2)
        return
    save_csv(samples)
    plot(samples)


# Devolve a tecla carregada, ou None se não houver nenhuma
def read_key():
    if select.select([sys.stdin], [], [], 0)[0]:
        return sys.stdin.read(1)
    return None


async def main():
    print(f"Scanning for JDY-23 ({MAC_ADDRESS})...")
    device = await BleakScanner.find_device_by_address(MAC_ADDRESS, timeout=10.0)
    if not device:
        print("Device not found.")
        return

    async with BleakClient(device) as client:
        await client.start_notify(UART_UUID, notification_handler)
        old_settings = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin)    # lê as teclas sem precisar de Enter
        try:
            while True:
                key = read_key()
                if key == "q":
                    break
                if key in ("1", "2", "+", "-"):
                    await send(client, key)
                if key == "t":
                    await get_telemetry(client)
                await asyncio.sleep(0.05)
        finally:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)


asyncio.run(main())
