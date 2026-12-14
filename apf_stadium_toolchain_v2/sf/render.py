"""Quick painter's-algorithm renderer for checking the model against photos."""
import sys, math
import numpy as np
from PIL import Image, ImageDraw
import soldier_model as sm


def look(eye, target, fov, W, H):
    eye, target = np.array(eye, float), np.array(target, float)
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    fl = (H / 2) / math.tan(math.radians(fov) / 2)
    return eye, f, r, u, fl


def render(model, eye, target, fov=40, W=1200, H=700, out='r.png', skip=()):
    eye, f, r, u, fl = look(eye, target, fov, W, H)
    img = Image.new('RGB', (W, H), (169, 193, 214))
    d = ImageDraw.Draw(img)
    # ground
    tris_all = []
    L = np.array([-0.45, 0.8, -0.35]); L /= np.linalg.norm(L)
    for name, (v, i) in model.arrays().items():
        if name in skip:
            continue
        col = np.array([int(sm.COLORS.get(name, '#888888')[k:k + 2], 16) for k in (1, 3, 5)], float)
        if name in ('sb_face', 'vb_face'):
            col = np.array([30, 40, 70.])
        t = v[i.reshape(-1, 3)]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        nl = np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        n = n / nl
        shade = 0.55 + 0.45 * np.abs(n @ L)
        rel = t - eye
        z = rel @ f
        x = rel @ r
        y = rel @ u
        ok = (z > 1).all(axis=1)
        sx = W / 2 + fl * x / np.maximum(z, 1e-3)
        sy = H / 2 - fl * y / np.maximum(z, 1e-3)
        depth = z.mean(axis=1)
        for k in np.nonzero(ok)[0]:
            c = tuple(int(min(255, cc * shade[k])) for cc in col)
            tris_all.append((depth[k], [(sx[k, j], sy[k, j]) for j in range(3)], c))
    tris_all.sort(key=lambda t: -t[0])
    for _, pts, c in tris_all:
        d.polygon(pts, fill=c)
    img.save(out)
    return out


CAMS = {
    'south': ((0, 250, -330), (0, 0, 15), 40),
    'west': ((300, 190, 30), (0, 0, -10), 40),
    'sw': ((170, 120, -200), (-10, 0, 0), 40),
    'stands': ((62, 14, -58), (-60, 26, 6), 55),
    'top': ((0, 520, -0.1), (0, 0, 0), 40),
}

if __name__ == '__main__':
    m = sm.build()
    for k in (sys.argv[1:] or CAMS):
        e, t, fov = CAMS[k]
        print(render(m, e, t, fov, out=f'/tmp/claude-0/sf/r_{k}.png'))
