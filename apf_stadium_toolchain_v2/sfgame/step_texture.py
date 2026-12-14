"""SF47: procedural seating-step texture for the sloped seating base (our own painting, no game art).

The slope is one plane through the tread mid-points; its UVs are u = metres / 30 along the rows and
v = row fraction * ROWS / 4, so one texture repeat = 4 rows and within a row t = frac(4 v) runs from the
row's riser (t 0, front edge of the tread) to the back of the tread (t 1).  The seat back stands at t 0.82.
Per row: riser face (t 0-0.18, a little darker), bright nose edge, tread, soft shade towards the back under
the seats, dark crease where the tread meets the next riser; concrete grain over it all."""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


def paint(W=256, H=256, colour=None, seed=5):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:H, 0:W].astype(float)
    t = (y / H * 4.0) % 1.0
    v = np.ones((H, W))
    v = np.where(t < 0.17, 0.80, v)                                   # riser face
    v = np.where((t >= 0.17) & (t < 0.205), 1.10, v)                  # nose edge catching the light
    tread = (t >= 0.205)
    # SF77 (user: black outlines round the seats): what shows through the seat cut-outs is the back of the tread,
    # so it stays light concrete -- the soft shade under the seats and the crease are much weaker (were 0.90 / 0.52)
    v = np.where(tread, 1.0 - 0.03 * np.clip((t - 0.45) / 0.5, 0, 1), v)   # shade under the seats
    v = np.where(t >= 0.955, 0.86, v)                                 # crease at the next riser
    v = np.where((t >= 0.935) & (t < 0.955), 0.92, v)
    g = gaussian_filter(rng.standard_normal((H, W)), 1.2); g /= g.std()
    g2 = gaussian_filter(rng.standard_normal((H, W)), (2, 14)); g2 /= g2.std()
    val = 196 * v * (1 + 0.012 * g + 0.025 * g2)      # SF80: cleaner (fine grain 0.035 -> 0.012, streaks 0.03 -> 0.025)
    if colour is None:
        rgb = np.repeat(val[..., None], 3, 2)
    else:
        c = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], float)
        rgb = val[..., None] / 196.0 * c[None, None, :]
    a = np.full((H, W, 1), 255.0)
    return Image.fromarray(np.clip(np.concatenate([rgb, a], 2), 0, 255).astype(np.uint8), 'RGBA')


if __name__ == '__main__':
    import sys
    paint(colour='#c9c3b5').convert('RGB').save(sys.argv[1] if len(sys.argv) > 1 else 'steps.png')
