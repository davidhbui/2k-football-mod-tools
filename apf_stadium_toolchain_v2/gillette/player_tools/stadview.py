"""Render the Gillette model (each part a flat colour) from an eye point; also writes an id map so a pixel can be
traced to a part.  python3 stadview.py out.png ex ey ez ax ay az fov [px py ...]"""
import sys, numpy as np
sys.path[:0] = ['.', '../tc/apf_stadium_toolchain/tools']
import gillette_model as G, render_views as R
from PIL import Image
a = [float(v) for v in sys.argv[2:9]]; eye, at, fov = a[0:3], a[3:6], a[6]
parts = G.build()
names = sorted(parts)
T = []; C = []; ID = []
rng = np.random.default_rng(3)
pal = {k: rng.integers(60, 240, 3) for k in names}
REAL = {'concrete': (150, 148, 140), 'dark': (25, 25, 30), 'seat_navy': (40, 60, 140), 'seat_red': (160, 40, 40), 'steel': (120, 120, 125),
        'glass': (90, 110, 120), 'ribbon': (30, 45, 100), 'white': (220, 220, 215), 'led': (40, 80, 160), 'slope': (110, 110, 105)}
import os
if os.environ.get('REAL'):
    pal = {k: np.array(REAL.get(k, (130, 130, 130))) for k in names}
for k in names:
    prt = parts[k]
    if not prt.T: continue
    P = np.asarray(prt.P, float); t = np.asarray(prt.T)
    T.append(P[t]); C.append(np.tile(pal[k], (len(t), 1))); ID += [(k, j) for j in range(len(t))]
T = np.concatenate(T); C = np.concatenate(C).astype(float)
im = np.asarray(R.render(T, R.shade(T, C), eye, at, 1280, 720, fov)).copy()
Image.fromarray(im).save(sys.argv[1])
# id pass: colour = index
idx = np.arange(len(T)); IC = np.stack([(idx >> 16) & 255, (idx >> 8) & 255, idx & 255], 1).astype(float)
idm = np.asarray(R.render(T, IC, eye, at, 1280, 720, fov)).astype(int)
pts = [int(v) for v in sys.argv[9:]]
for i in range(0, len(pts), 2):
    c = idm[pts[i + 1], pts[i]]; j = (c[0] << 16) | (c[1] << 8) | c[2]
    print((pts[i], pts[i + 1]), ID[j] if j < len(ID) else 'bg', T[j].mean(0).round(1) if j < len(T) else '')
