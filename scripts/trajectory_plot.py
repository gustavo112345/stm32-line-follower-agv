"""
Trajetoria do AGV por odometria, a partir de um CSV da telemetria dos motores.

Nao precisa de mudar nada no firmware: usa as velocidades MEDIDAS das rodas
(w_right, w_left) que ja vao na telemetria -m.

Uso:
    python3 trajectory_plot.py telem_AAAAMMDD_HHMMSS.csv
    python3 trajectory_plot.py telem_X.csv -b 0.092          afinar o wheelbase
    python3 trajectory_plot.py telem_X.csv -r 0.0175         afinar o raio da roda
    python3 trajectory_plot.py casa.csv facul.csv            sobrepor varias voltas

O CSV tem de ser do modo motors (telemetry_plot.py -m).

Contas (a cada amostra, dt = 5 ms):
    v     = R * (w_right + w_left) / 2
    omega = R * (w_right - w_left) / B
    theta += omega * dt
    x     += v * cos(theta) * dt
    y     += v * sin(theta) * dt

Atencao: a odometria mede as rodas, nao o carro. Onde ha derrapagem
o desenho afasta-se da pista real.
"""

import argparse
import csv
import math
import os
import sys

WHEEL_RADIUS_M = 0.017   # igual ao WHEEL_RADIUS_M do kinematics.c
WHEELBASE_M = 0.105      # efetivo, calibrado numa volta (o medido com regua e 0.09)
DT = 0.005               # 5 ms entre amostras


def load_csv(path):
    """Le sample, w_right e w_left de um CSV do modo motors."""
    with open(path, newline='') as f:
        reader = csv.DictReader(f)
        missing = {'sample', 'w_right', 'w_left'} - set(reader.fieldnames or [])
        if missing:
            sys.exit(f"{path}: faltam as colunas {sorted(missing)}. "
                     f"O CSV tem de ser do modo motors (-m).")
        rows = [(int(r['sample']), float(r['w_right']), float(r['w_left'])) for r in reader]
    if len(rows) < 2:
        sys.exit(f"{path}: amostras a menos.")
    return rows


def integrate(rows, R, B):
    """Devolve listas x, y (m), theta (rad), v (m/s) e o tempo (s) de cada ponto.

    Se faltar alguma amostra, o dt e o salto real no numero 'sample'
    (as velocidades da amostra anterior valem ate a seguinte).
    """
    x, y, th = 0.0, 0.0, math.pi / 2   # comeca virado para cima
    xs, ys, ths, vs, ts = [x], [y], [th], [], [0.0]
    lost = 0
    for (s0, wr, wl), (s1, _, _) in zip(rows, rows[1:]):
        steps = s1 - s0
        if steps <= 0:
            continue
        lost += steps - 1
        dt = steps * DT
        v = R * (wr + wl) / 2.0
        w = R * (wr - wl) / B
        # Integra a meio do intervalo (mais exato nas curvas do que Euler simples)
        th_mid = th + w * dt / 2.0
        x += v * math.cos(th_mid) * dt
        y += v * math.sin(th_mid) * dt
        th += w * dt
        xs.append(x); ys.append(y); ths.append(th); vs.append(v)
        ts.append(ts[-1] + dt)
    vs.append(vs[-1])  # mesmo tamanho que xs
    return xs, ys, ths, vs, ts, lost


def main():
    ap = argparse.ArgumentParser(description="Trajetoria do AGV por odometria (CSV do modo -m).")
    ap.add_argument('csv', nargs='+', help="um ou mais CSVs do modo motors")
    ap.add_argument('-r', '--radius', type=float, default=WHEEL_RADIUS_M,
                    help=f"raio da roda em m (por defeito {WHEEL_RADIUS_M})")
    ap.add_argument('-b', '--wheelbase', type=float, default=WHEELBASE_M,
                    help=f"distancia entre rodas em m (por defeito {WHEELBASE_M})")
    args = ap.parse_args()

    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    import numpy as np

    fig, ax = plt.subplots(figsize=(9, 8))
    single = len(args.csv) == 1
    lc = None

    for path in args.csv:
        rows = load_csv(path)
        xs, ys, ths, vs, ts, lost = integrate(rows, args.radius, args.wheelbase)
        name = os.path.basename(path)

        dist = sum(math.hypot(x1 - x0, y1 - y0)
                   for x0, y0, x1, y1 in zip(xs, ys, xs[1:], ys[1:]))
        close = math.hypot(xs[-1] - xs[0], ys[-1] - ys[0])
        print(f"{name}: {ts[-1]:.2f} s, {dist:.2f} m percorridos, "
              f"v media {dist / ts[-1]:.2f} m/s, v max {max(vs):.2f} m/s")
        print(f"   rodou {math.degrees(ths[-1] - ths[0]):.0f} graus no total, "
              f"distancia entre inicio e fim {close * 100:.1f} cm")
        if lost:
            print(f"   aviso: faltam {lost} amostras (usadas as velocidades da anterior)")

        if single:
            # Uma volta: cor = velocidade
            pts = np.array([xs, ys]).T.reshape(-1, 1, 2)
            segs = np.concatenate([pts[:-1], pts[1:]], axis=1)
            lc = LineCollection(segs, cmap='viridis', linewidths=2.5)
            lc.set_array(np.array(vs[:-1]))
            ax.add_collection(lc)
        else:
            ax.plot(xs, ys, lw=2, label=name)

        ax.plot(xs[0], ys[0], 'o', color='green', ms=9, zorder=5)
        ax.plot(xs[-1], ys[-1], 's', color='red', ms=8, zorder=5)

    if lc is not None:
        fig.colorbar(lc, ax=ax, label='velocidade (m/s)')
    else:
        ax.legend(loc='best')

    ax.plot([], [], 'o', color='green', label='inicio')
    ax.plot([], [], 's', color='red', label='fim')
    if single:
        ax.legend(loc='best')

    ax.set_aspect('equal')
    ax.autoscale()
    ax.set_xlabel('x (m)')
    ax.set_ylabel('y (m)')
    ax.set_title(f"Trajetoria por odometria (R = {args.radius * 1000:.1f} mm, "
                 f"B = {args.wheelbase * 1000:.1f} mm)")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()

    png = os.path.splitext(args.csv[0])[0] + '_trajetoria.png'
    fig.savefig(png, dpi=120)
    print(f"Guardado: {png}")
    plt.show()


if __name__ == '__main__':
    main()
