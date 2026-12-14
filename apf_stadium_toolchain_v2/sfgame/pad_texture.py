"""SF46: procedural padded field-wall texture (our own painting, no game art).

512 x 512, two pads across (one pad = 256 px = PAD_W 1.6 m), full wall height down (0 = top edge, 1 = foot).
Grey, so the material tint makes it teal (the same way the seat texture works); paint(colour=...) gives a
coloured copy for the viewer.  Each pad: dark seam at both sides, rounded side edges, a rounded padded top,
soft vertical folds and a few creases from the top corners (a height field lit from the upper left), contact
shadow at the foot."""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

N = 512
PAD = 256


def _pad(seed):
    rng = np.random.default_rng(seed)
    H, W = N, PAD
    y, x = np.mgrid[0:H, 0:W].astype(float)
    # height field: long vertical folds + slack low on the pad + creases from the top corners
    def field(sig):
        f = gaussian_filter(rng.standard_normal((H, W)), sig)
        return f / f.std()
    h = field((60, 11)) * 2.2 + field((26, 6)) * 0.9 * (1.2 - y / H) + field((110, 28)) * 5.0 + field((40, 40)) * 2.0
    for cx, sgn in ((14, 1), (W - 14, -1)):
        for k in range(3):
            ang = rng.uniform(0.35, 0.9) * sgn; ln = rng.uniform(60, 150); wd = rng.uniform(2.5, 5)
            d = np.abs((x - cx) * np.cos(ang) - (y - 10) * np.sin(ang))
            along = (x - cx) * np.sin(ang) + (y - 10) * np.cos(ang)
            h += 4.0 * np.exp(-(d / wd) ** 2) * np.clip(1 - along / ln, 0, 1) * (along > 0)
    # shape: rounded side edges and top, bulge
    e = np.minimum(x - 3, W - 4 - x)
    side = np.clip(e / 30.0, 0, 1)
    top = np.clip((y - 2) / 46.0, 0, 1)
    shape = 40 * np.sin(np.pi / 2 * side) * np.sin(np.pi / 2 * top)
    h = h * side * np.clip(y / 20.0, 0, 1) + shape
    gy, gx = np.gradient(h)
    light = np.array([0.55, 0.75])                         # normal ~ (-gx, -gy, 1): lit from the upper left
    shade = 0.84 + 0.16 * (gx * light[0] + gy * light[1])
    val = 182 * np.clip(shade, 0.35, 1.25)
    val *= 1 - 0.40 * np.clip((y - (H - 34)) / 34.0, 0, 1) ** 1.5      # contact shadow at the foot
    val += np.where(y < 5, 22, 0) * side                                 # light catching the top seam
    val += gaussian_filter(rng.standard_normal((H, W)), 0.7) * 3.0       # vinyl grain
    seam = (x < 3) | (x > W - 4)
    val = np.where(seam, 22, val)
    val = np.where((x < 5) | (x > W - 6), np.minimum(val, 70), val)      # dark shadow line beside the seam
    return np.clip(val, 0, 255)


def paint(colour=None):
    g = np.hstack([_pad(11), _pad(23)])
    if colour is None:
        rgb = np.repeat(g[..., None], 3, 2)
    else:
        c = np.array([int(colour[i:i + 2], 16) for i in (1, 3, 5)], float)
        rgb = g[..., None] / 182.0 * c[None, None, :]
    a = np.full(g.shape + (1,), 255.0)
    return Image.fromarray(np.clip(np.concatenate([rgb, a], 2), 0, 255).astype(np.uint8), 'RGBA')


if __name__ == '__main__':
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else 'pad.png'
    paint('#2e7f74').convert('RGB').save(out)
    im = paint(); print('grey mean', np.asarray(im)[..., 0].mean())
