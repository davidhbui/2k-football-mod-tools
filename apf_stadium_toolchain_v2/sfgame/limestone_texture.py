"""SF63 (user photos of the colonnades): our own limestone paintings for Soldier Field's colonnades and pavilions.

ashlar()   512 x 512, tiles every 4 m (world UVs, 128 px/m): coursed limestone blocks, 0.5 m courses, staggered
           joints, soft mottling and weathering -> Metro texture 24 (material 41's, copied onto material 19).
fluted()   512 x 512: Doric shaft, 10 flutes across u (u runs 0..2 round a column = 20 flutes), v = 2 m of
           height, one faint drum joint per repeat -> Metro texture 7 (material 16).
frieze()   256 x 256: one frieze module = a triglyph (split over the left / right edges so it centres on u = 0)
           and a metope with a wreath roundel, as on the colonnade frieze -> Metro texture 10 (material 17).
All tile seamlessly in u (and v where they repeat).
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BASE = np.array([206, 199, 182], float)      # limestone (Bedford-ish), before the game tint


def _noise(h, w, seed, scales=((64, 0.5), (16, 0.3), (4, 0.2))):
    """tileable value noise in [-1, 1]."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w))
    for s, a in scales:
        gh, gw = max(1, h // s), max(1, w // s)
        g = rng.normal(0, 1, (gh, gw))
        im = Image.fromarray(((g - g.min()) / (np.ptp(g) + 1e-9) * 255).astype(np.uint8))
        big = np.asarray(im.resize((w + 2 * (w // gw), h + 2 * (h // gh)), Image.BICUBIC), float)
        g2 = np.tile(g, (3, 3))
        im2 = Image.fromarray(((g2 - g2.min()) / (np.ptp(g2) + 1e-9) * 255).astype(np.uint8))
        big = np.asarray(im2.resize((w * 3, h * 3), Image.BICUBIC), float)[h:2 * h, w:2 * w]
        out += a * (big / 127.5 - 1.0)
    return out


def ashlar(seed=5):
    W = H = 512
    rng = np.random.default_rng(seed)
    img = np.zeros((H, W, 3)); img[:] = BASE
    n = _noise(H, W, seed)
    img += n[..., None] * 9
    course = 64                                   # 0.5 m
    for r in range(H // course):
        y0 = r * course
        # block lengths 1.0-1.5 m (128-192 px) that add up to the full 4 m so the row tiles
        lens = []
        while sum(lens) < W - 192:
            lens.append(int(rng.choice([128, 144, 160, 176, 192])))
        lens.append(W - sum(lens))
        off = int(rng.integers(0, W))
        x = off
        for L in lens:
            tone = rng.normal(0, 5)
            xs = (np.arange(x, x + L) % W)
            img[y0:y0 + course][:, xs] += tone
            # joint (head joint) at block start
            img[y0:y0 + course][:, [x % W, (x + 1) % W]] -= 38
            img[y0:y0 + course][:, [(x + 2) % W]] += 8           # lit arris
            x += L
        img[y0:y0 + 2] -= 40                                       # bed joint
        img[y0 + 2:y0 + 3] += 10
    # soft vertical weathering streaks (wrap in u and v)
    st = np.zeros((H, W))
    for _ in range(40):
        x = int(rng.integers(0, W)); y = int(rng.integers(0, H)); L = int(rng.integers(80, 320))
        ys = np.arange(y, y + L) % H
        st[ys, x] += np.linspace(1, 0, L) * rng.uniform(0.5, 1.0)
    st = np.tile(st, (3, 3))
    st = np.asarray(Image.fromarray((np.clip(st, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), float)[H:2 * H, W:2 * W] / 255
    img -= (st / max(st.max(), 1e-6))[..., None] * 10
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')


def fluted(seed=9):
    W = H = 512
    fl = W / 10.0                                 # px per flute
    x = (np.arange(W) + 0.5) % fl / fl            # 0..1 across a flute
    # concave flute between sharp arrises: light arris, shaded hollow, the left wall darker (light from the right)
    prof = 1.0 - 0.55 * np.sin(np.pi * x) ** 0.7
    prof += 0.10 * (x - 0.5)                     # one side of the hollow a bit lighter
    arris = np.exp(-((np.minimum(x, 1 - x)) / 0.035) ** 2) * 0.18
    shade = prof + arris
    img = BASE[None, None, :] * (0.64 + 0.36 * shade)[None, :, None] * np.ones((H, 1, 1))
    img += _noise(H, W, seed)[..., None] * 7
    img[250:252] -= 26                            # drum joint
    img[252:253] += 6
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')


def frieze(seed=13):
    S = 4                                         # paint at 4x, then down
    W, H = 410 * S, 256 * S                       # module aspect ~1.6 (frieze band height : module width)
    im = Image.new('RGB', (W, H), tuple(int(c) for c in BASE)); d = ImageDraw.Draw(im)
    dark = tuple(int(c) for c in BASE * 0.62); mid = tuple(int(c) for c in BASE * 0.80)
    light = tuple(int(min(255, c * 1.07)) for c in BASE)
    tw = int(W * 0.30)                            # triglyph width, centred on x = 0 (split over the edges)
    def triglyph(x0):
        top = int(H * 0.07)
        d.rectangle([x0, 0, x0 + tw, H], fill=tuple(int(min(255, c * 1.02)) for c in BASE))
        g = tw * 0.15                              # groove width; 3 bars + 2 grooves + 2 half grooves
        for gx in (x0 + tw * 0.30, x0 + tw * 0.62):
            d.rectangle([gx, top, gx + g, H], fill=dark)
            d.rectangle([gx + g * 0.62, top, gx + g, H], fill=mid)        # lit side of the groove
        d.rectangle([x0, top, x0 + g * 0.5, H], fill=dark)
        d.rectangle([x0 + tw - g * 0.5, top, x0 + tw, H], fill=mid)
        d.rectangle([x0, 0, x0 + tw, top], fill=light)                    # capital band
        d.rectangle([x0, top, x0 + tw, top + int(H * 0.012)], fill=dark)
    triglyph(-tw // 2); triglyph(W - tw // 2)
    # metope: wreath roundel
    cx, cy = W / 2, H * 0.53; R = H * 0.33
    d.ellipse([cx - R * 1.05, cy - R * 1.05, cx + R * 1.05, cy + R * 1.05], fill=mid)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=light)
    d.ellipse([cx - R * 0.66, cy - R * 0.66, cx + R * 0.66, cy + R * 0.66], fill=mid)
    d.ellipse([cx - R * 0.6, cy - R * 0.6, cx + R * 0.6, cy + R * 0.6], fill=tuple(int(c) for c in BASE))
    rng = np.random.default_rng(seed)
    for a in np.linspace(0, 2 * np.pi, 36, endpoint=False):     # leaves round the wreath
        r1 = R * 0.83
        px, py = cx + r1 * np.cos(a), cy + r1 * np.sin(a)
        ang = a + np.pi / 2
        lx, ly = np.cos(ang) * R * 0.14, np.sin(ang) * R * 0.14
        nx, ny = np.cos(a) * R * 0.06, np.sin(a) * R * 0.06
        d.polygon([(px - lx, py - ly), (px + nx, py + ny), (px + lx, py + ly), (px - nx, py - ny)], fill=dark)
    d.ellipse([cx - R * 0.16, cy - R * 0.16, cx + R * 0.16, cy + R * 0.16], fill=mid)     # rosette
    d.rectangle([0, H - int(H * 0.05), W, H], fill=mid)                             # taenia shadow line at the bottom
    d.rectangle([0, 0, W, int(H * 0.025)], fill=dark)                                # shadow under the cornice
    im = im.filter(ImageFilter.GaussianBlur(S * 0.6))
    a = np.asarray(im, float) + _noise(H, W, seed, ((256, 0.5), (64, 0.3), (16, 0.2)))[..., None] * 8
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((256, 256), Image.LANCZOS).convert('RGBA')


if __name__ == '__main__':
    out = '/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/'
    a, f, z = ashlar(), fluted(), frieze()
    sheet = Image.new('RGB', (512 * 2 + 512, 512), (255, 255, 255))
    sheet.paste(a.convert('RGB'), (0, 0)); sheet.paste(f.convert('RGB'), (512, 0))
    sheet.paste(z.convert('RGB').resize((410 * 1, 256)), (1024, 0))
    tile = Image.new('RGB', (410 * 2, 256)); zz = z.convert('RGB').resize((410, 256))
    tile.paste(zz, (0, 0)); tile.paste(zz, (410, 0))
    sheet.paste(tile.resize((512, 160)), (1024, 300))
    sheet.save(out + 'limestone_tex.png'); print('ok')
