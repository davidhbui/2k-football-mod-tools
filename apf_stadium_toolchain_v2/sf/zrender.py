"""Depth-buffer renderer (numpy), for checks the painter's renderer gets wrong."""
import math, sys
import numpy as np
from PIL import Image
import soldier_model as sm

def zrender(model, eye, target, fov=50, W=900, H=560, out='z.png'):
    eye, target = np.array(eye, float), np.array(target, float)
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    fl = (H / 2) / math.tan(math.radians(fov) / 2)
    img = np.zeros((H, W, 3), np.uint8); img[:] = (169, 193, 214)
    zb = np.full((H, W), np.inf)
    L = np.array([-0.45, 0.8, -0.35]); L /= np.linalg.norm(L)
    for name, (v, i) in model.arrays().items():
        col = np.array([int(sm.COLORS.get(name, '#888888')[k:k + 2], 16) for k in (1, 3, 5)], float)
        t = v[i.reshape(-1, 3)].astype(float)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        sh = 0.55 + 0.45 * np.abs(n @ L)
        rel = t - eye; z = rel @ f; x = rel @ r; y = rel @ u
        ok = (z > 0.5).all(1)
        sx = W / 2 + fl * x / np.maximum(z, 1e-3); sy = H / 2 - fl * y / np.maximum(z, 1e-3)
        for k in np.nonzero(ok)[0]:
            xs, ys, zs = sx[k], sy[k], z[k]
            x0, x1 = max(int(xs.min()), 0), min(int(xs.max()) + 1, W - 1)
            y0, y1 = max(int(ys.min()), 0), min(int(ys.max()) + 1, H - 1)
            if x0 > x1 or y0 > y1: continue
            X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(d) < 1e-9: continue
            a = ((ys[1] - ys[2]) * (X - xs[2]) + (xs[2] - xs[1]) * (Y - ys[2])) / d
            b = ((ys[2] - ys[0]) * (X - xs[2]) + (xs[0] - xs[2]) * (Y - ys[2])) / d
            c = 1 - a - b
            ins = (a >= 0) & (b >= 0) & (c >= 0)
            if not ins.any(): continue
            zz = 1 / (a / zs[0] + b / zs[1] + c / zs[2])
            sub = zb[y0:y1 + 1, x0:x1 + 1]
            w = ins & (zz < sub)
            sub[w] = zz[w]
            img[y0:y1 + 1, x0:x1 + 1][w] = np.minimum(255, col * sh[k]).astype(np.uint8)
    Image.fromarray(img).save(out); return out

if __name__ == '__main__':
    m = sm.build()
    print(zrender(m, (-20, 22, -30), (-75, 12, 10), 55, out='/tmp/claude-0/sf/z_slope.png'))
    print(zrender(m, (-45, 8, -20), (-75, 14, 0), 60, out='/tmp/claude-0/sf/z_slope_close.png'))
