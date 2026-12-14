"""SF48: procedural floodlight texture for the light-tower heads (our own painting, no game art).

512 x 256 (Metro tex 29's slot), 4 lamps across x 2 rows: one lamp per 128 px cell = one per 0.25 u and
0.5 v.  Each lamp: round metal can rim, a bright warm glass face with a soft highlight and reflector rings,
a short dark mounting yoke under it; outside the lamps alpha 0 (alpha-tested), so the crossbars and sky show
between them.  Grey-white; the material tint makes it warm and bright."""
import numpy as np
from PIL import Image


def paint(colour=None):
    W, H, C = 512, 256, 128
    y, x = np.mgrid[0:H, 0:W].astype(float)
    cx = (x % C) - C / 2 + 0.5; cy = (y % C) - C / 2 - 4 + 0.5       # lamp centre a little above the cell centre
    r = np.hypot(cx, cy)
    R, RG = 50.0, 41.0                                               # can radius, glass radius
    val = np.zeros((H, W)); a = np.zeros((H, W))
    rim = (r <= R) & (r > RG)
    shade = 0.62 + 0.25 * (-(cx + cy) / (r + 1e-6)) * ((r - RG) / (R - RG))   # rounded rim, lit from the upper left
    val = np.where(rim, 170 * shade, val); a = np.where(rim, 255, a)
    glass = r <= RG
    g = 235 + 20 * np.clip(1 - r / RG, 0, 1) - 10 * (np.sin(r / RG * np.pi * 3.0) ** 2)
    hl = np.exp(-((cx + 14) ** 2 + (cy + 14) ** 2) / (2 * 9.0 ** 2)) * 25
    val = np.where(glass, np.clip(g + hl, 0, 255), val); a = np.where(glass, 255, a)
    yoke = (np.abs(cx) < 6) & (cy > R - 4) & (cy < C / 2 + 4)        # stub down to the crossbar
    val = np.where(yoke & ~(r <= R), 70, val); a = np.where(yoke & ~(r <= R), 255, a)
    if colour is None:
        rgb = np.repeat(val[..., None], 3, 2)
    else:
        c = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], float)
        rgb = val[..., None] / 255.0 * c[None, None, :]
    return Image.fromarray(np.clip(np.concatenate([rgb, a[..., None]], 2), 0, 255).astype(np.uint8), 'RGBA')


if __name__ == '__main__':
    import sys
    im = paint()
    bg = Image.new('RGBA', im.size, (90, 120, 170, 255)); bg.alpha_composite(im)
    bg.convert('RGB').save(sys.argv[1] if len(sys.argv) > 1 else 'lamps.png')
