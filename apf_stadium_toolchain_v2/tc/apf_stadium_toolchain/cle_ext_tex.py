"""Paint the Cleveland surroundings textures (all tileable) for Landmark's exterior texture slots."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RNG = np.random.default_rng(1993)


def _noise(h, w, scale, rng, amp):
    n = rng.normal(0, 1, (h // scale + 2, w // scale + 2))
    im = Image.fromarray(((n - n.min()) / (np.ptp(n) + 1e-9) * 255).astype(np.uint8)).resize((w + 2 * scale, h + 2 * scale), Image.BICUBIC)
    a = np.asarray(im, float)[scale:scale + h, scale:scale + w] / 255 - 0.5
    return a * amp


def land(size=128):
    """2x2 city blocks with streets; block (0,0) is plain roof gravel (the roof UV patch 0.14..0.36)."""
    rng = np.random.default_rng(1)
    a = np.zeros((size, size, 3), float)
    a[:] = (92, 92, 90)                                  # asphalt
    half = size // 2
    st = 6                                               # street half width (px)
    blocks = [(0, 0, 'roof'), (half, 0, 'parking'), (0, half, 'mixed'), (half, half, 'green')]
    for bx, by, kind in blocks:
        x0, y0, x1, y1 = bx + st, by + st, bx + half - st, by + half - st
        if kind == 'roof':
            a[y0:y1, x0:x1] = (128, 124, 116)
        elif kind == 'parking':
            a[y0:y1, x0:x1] = (110, 108, 104)
            for yy in range(y0 + 3, y1 - 2, 7):
                a[yy, x0 + 2:x1 - 2] = (170, 168, 160)
            for k in range(60):
                cx, cy = rng.integers(x0 + 2, x1 - 3), rng.integers(y0 + 2, y1 - 3)
                a[cy:cy + 2, cx:cx + 3] = rng.choice([(150, 40, 40), (40, 60, 120), (200, 200, 200), (40, 40, 40), (160, 150, 120)])
        elif kind == 'mixed':
            a[y0:y1, x0:x1] = (120, 112, 100)
            for k in range(7):
                w, h = rng.integers(8, 22), rng.integers(8, 22)
                cx, cy = rng.integers(x0, x1 - w), rng.integers(y0, y1 - h)
                a[cy:cy + h, cx:cx + w] = rng.choice([(140, 132, 120), (100, 96, 92), (150, 110, 90), (125, 125, 128)])
        else:
            a[y0:y1, x0:x1] = (82, 108, 66)
            for k in range(25):
                cx, cy, r = rng.integers(x0, x1), rng.integers(y0, y1), rng.integers(2, 5)
                yy, xx = np.ogrid[:size, :size]
                m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
                m[:y0] = m[y1:] = False; m[:, :x0] = m[:, x1:] = False
                a[m] = (56, 84, 48)
    # lane markings (dashed) along the street centres (wrap at the tile edge)
    for c in (0, half):
        a[c, ::6] = a[c, 1::6] = (180, 175, 140)
        a[::6, c] = a[1::6, c] = (180, 175, 140)
    a += _noise(size, size, 4, rng, 14)[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGBA')


def water(size=128):
    yy, xx = np.mgrid[:size, :size] / size * 2 * math.pi
    w = (np.sin(3 * xx + 2 * yy) * 0.5 + np.sin(5 * xx - 3 * yy + 1) * 0.3 + np.sin(9 * xx + 7 * yy + 2) * 0.2
         + np.sin(14 * xx - 11 * yy) * 0.15)
    base = np.array([62, 92, 108], float)
    a = base + w[..., None] * np.array([9, 11, 12])
    rng = np.random.default_rng(2)
    glint = rng.random((size, size)) > 0.9985
    a[glint] = (150, 170, 180)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGBA')


# facade tiles: 4 bays x 4 floors, 32 px each; returns (image, window boxes)
def _windows(boxes_fn):
    out = []
    for r in range(4):
        for c in range(4):
            out.append(boxes_fn(c * 32, r * 32))
    return out


def stone():
    a = np.zeros((128, 128, 3), float); a[:] = (206, 200, 188)
    rng = np.random.default_rng(3)
    a += _noise(128, 128, 8, rng, 10)[..., None]
    wins = _windows(lambda x, y: (x + 9, y + 6, x + 23, y + 25))
    for x0, y0, x1, y1 in wins:
        a[y0:y1, x0:x1] = (58, 64, 74)
        a[y0 + 9, x0:x1] = (120, 122, 124)               # transom
        a[y1:y1 + 2, x0 - 1:x1 + 1] = (176, 170, 160)    # sill
    for c in range(4):                                  # vertical piers read strongest from afar
        a[:, c * 32:c * 32 + 3] = (222, 216, 204)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGBA'), wins


def glass():
    a = np.zeros((128, 128, 3), float)
    g = np.linspace(1.0, 0.72, 128)[:, None]
    a[:] = (150, 160, 170)
    a *= g[..., None]
    rng = np.random.default_rng(4)
    wins = _windows(lambda x, y: (x + 2, y + 2, x + 30, y + 26))
    for x0, y0, x1, y1 in wins:
        a[y0:y1, x0:x1] *= rng.uniform(0.85, 1.12)
    for k in range(4):
        a[:, k * 32:k * 32 + 2] = (200, 204, 208)        # mullions
        a[k * 32 + 26:k * 32 + 32, :] = (120, 124, 128)  # spandrel band
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGBA'), wins


def office():
    a = np.zeros((128, 128, 3), float); a[:] = (190, 186, 180)
    rng = np.random.default_rng(5)
    a += _noise(128, 128, 6, rng, 12)[..., None]
    wins = _windows(lambda x, y: (x + 5, y + 8, x + 27, y + 22))
    for x0, y0, x1, y1 in wins:
        a[y0:y1, x0:x1] = np.array((70, 76, 86)) * rng.uniform(0.85, 1.15)
        a[y0:y1, (x0 + x1) // 2] = (150, 150, 150)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert('RGBA'), wins


def mask(wins, lit_frac=0.45, seed=7):
    rng = np.random.default_rng(seed)
    a = np.zeros((128, 128), np.uint8)
    for x0, y0, x1, y1 in wins:
        if rng.random() < lit_frac:
            a[y0:y1, x0:x1] = int(rng.uniform(170, 230))
    return Image.fromarray(a)


def skyline_card(W=512, H=128, night=False):
    """Left half: Cleveland low/mid-rise filler; right half: the Flats and ore docks (bridges, Huletts, cranes)."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    rng = np.random.default_rng(11)
    body = (118, 122, 132, 255)
    lit = (255, 220, 140, 255)
    # --- city (0..255): rows of buildings, taller toward the middle
    x = 0
    while x < W // 2:
        w = int(rng.integers(10, 26)); h = int(rng.integers(30, 92) * (0.75 + 0.35 * math.sin(math.pi * x / (W / 2))))
        f = rng.uniform(0.85, 1.12); col = tuple(int(c * f) for c in body[:3]) + (255,)
        d.rectangle([x, H - h, min(x + w, W // 2 - 1), H - 1], fill=col)
        if rng.random() < 0.3:
            d.rectangle([x + w // 4, H - h - 6, x + 3 * w // 4, H - h], fill=col)
        for yy in range(H - h + 4, H - 4, 5):
            for xx in range(x + 2, min(x + w, W // 2) - 2, 4):
                c = lit if (night and rng.random() < 0.35) else tuple(int(v * 0.7) for v in col[:3]) + (255,)
                d.point((xx, yy), fill=c)
        x += w + int(rng.integers(0, 4))
    # --- industry (256..511)
    o = W // 2
    steel = (96, 92, 88, 255)
    d.rectangle([o, H - 18, W - 1, H - 1], fill=(104, 100, 96, 255))            # docks / warehouses base
    # Main Avenue truss bridge
    bx0, bx1, deck = o + 6, o + 150, H - 44
    d.rectangle([bx0, deck, bx1, deck + 3], fill=steel)
    for k in range(0, bx1 - bx0, 12):
        d.line([(bx0 + k, deck), (bx0 + k + 6, deck - 14), (bx0 + k + 12, deck)], fill=steel, width=1)
    d.line([(bx0, deck - 14), (bx1, deck - 14)], fill=steel, width=2)
    for px in range(bx0 + 10, bx1, 36):
        d.rectangle([px, deck, px + 3, H - 18], fill=steel)
    # Hulett ore unloaders
    for k in range(4):
        hx = o + 165 + k * 18
        d.rectangle([hx, H - 52, hx + 3, H - 18], fill=steel); d.rectangle([hx + 9, H - 52, hx + 12, H - 18], fill=steel)
        d.rectangle([hx - 4, H - 58, hx + 16, H - 52], fill=steel)
        d.line([(hx + 6, H - 58), (hx + 6, H - 30)], fill=steel, width=3)
    # smokestacks and silos
    for sx, sh in ((o + 245, 70), (o + 238, 58)):
        d.rectangle([sx, H - sh, sx + 4, H - 18], fill=(110, 96, 90, 255))
    for k in range(5):
        d.rectangle([o + 200 + k * 7, H - 40, o + 205 + k * 7, H - 18], fill=(150, 146, 136, 255))
    if night:
        for k in range(40):
            d.point((int(rng.integers(o, W)), int(rng.integers(H - 40, H - 4))), fill=lit)
    a = np.asarray(im).copy()
    return Image.fromarray(a)


def match(img, ref, keep_hue=True):
    """Scale img so its mean luminance (opaque texels) matches the original slot image ref."""
    a = np.asarray(img.convert('RGBA'), float); r = np.asarray(ref.convert('RGBA'), float)
    lum = lambda x: (x[..., :3] @ np.array([0.299, 0.587, 0.114]))
    ma, mr = a[..., 3] > 8, r[..., 3] > 8
    k = lum(r)[mr].mean() / max(lum(a)[ma].mean(), 1)
    out = a.copy()
    out[..., :3] = np.clip(a[..., :3] * k, 0, 255)
    return Image.fromarray(out.astype(np.uint8)), k
