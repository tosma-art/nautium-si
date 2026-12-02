"""Generira topografske plastnice (SVG) za ozadje temnih sekcij.

Polje višin je vsota nekaj gladkih Gaussovih vzpetin; matplotlib iz njega
izračuna plastnice, mi pa jih zapišemo kot SVG poti brez polnila.
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

W, H = 1600, 900
rng = np.random.default_rng(7)

# 1. Polje višin: nekaj vzpetin in vdolbin, rahlo valovanje za "naravni" videz
x = np.linspace(0, W, 400)
y = np.linspace(0, H, 225)
X, Y = np.meshgrid(x, y)
Z = np.zeros_like(X)
for _ in range(7):
    cx, cy = rng.uniform(0, W), rng.uniform(0, H)
    s = rng.uniform(180, 420)
    a = rng.uniform(-1, 1.4)
    Z += a * np.exp(-(((X - cx) ** 2) + ((Y - cy) ** 2)) / (2 * s * s))
Z += 0.08 * np.sin(X / 140) * np.cos(Y / 110)

# 2. Plastnice z matplotlib
fig, ax = plt.subplots()
cs = ax.contour(X, Y, Z, levels=22)

# 3. Zapis v SVG: vsaka plastnica ena pot, zaokroženo na 1 px za majhno datoteko
paths = []
for seg_list in cs.allsegs:
    for seg in seg_list:
        if len(seg) < 12:
            continue
        pts = seg[::2]
        d = "M" + " L".join(f"{px:.0f},{py:.0f}" for px, py in pts)
        paths.append(f'<path d="{d}"/>')

svg = (
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice">'
    f'<g fill="none" stroke="#13a6bf" stroke-width="1" stroke-linejoin="round">{"".join(paths)}</g></svg>'
)
open(sys.argv[1], "w").write(svg)
print(len(paths), "poti,", len(svg) // 1024, "KB")
