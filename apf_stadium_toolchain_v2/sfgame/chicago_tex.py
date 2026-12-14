"""SF57: textures for the Chicago surroundings (our own painting), day / snow / night versions.

atlas(v)        256 x 256  facade atlas: 4 x 2 tiles of 64 x 128, one per style (STYLES order); the top 10 px of
                each tile is the roof colour, the rest the facade (windows, or columns for 'marble').
ground(v)       (north, south): two 512 x 256 maps = the two halves of chicago_exterior.paint_ground().
band(v)         1024 x 128 RGBA: distant skyline / lake horizon all round (u = bearing / 360 from north, clockwise;
                transparent sky above).
v = 'dry' | 'snow' | 'night'.
"""
import math, sys
import numpy as np
from PIL import Image
sys.path.insert(0, '/home/claude/sf')
import chicago_exterior as cx

STYLES = ['black', 'white', 'stone', 'granite', 'glass', 'brick', 'dark', 'marble']
TILE_W, TILE_H, ROOF_H = 64, 128, 10
FACADE = {'black': ((34, 36, 40), (58, 64, 72)), 'white': ((214, 210, 200), (120, 128, 138)),
          'stone': ((184, 172, 150), (92, 96, 104)), 'granite': ((160, 140, 132), (84, 86, 96)),
          'glass': ((92, 124, 136), (62, 92, 108)), 'brick': ((140, 92, 72), (66, 60, 62)),
          'dark': ((58, 64, 70), (40, 46, 54)), 'marble': ((226, 222, 210), (170, 166, 156))}
ROOF = {'black': (52, 54, 58), 'white': (190, 188, 182), 'stone': (128, 124, 116), 'granite': (120, 112, 108),
        'glass': (96, 100, 104), 'brick': (110, 96, 88), 'dark': (70, 72, 76), 'marble': (150, 150, 146)}


def tile_uv(style, kind):
    """(u0, v0, u1, v1) of a style's facade or roof region in the atlas."""
    k = STYLES.index(style if style in STYLES else 'dark')
    x0, y0 = (k % 4) * TILE_W, (k // 4) * TILE_H
    if kind == 'roof':
        return ((x0 + 3) / 256, (y0 + 2) / 256, (x0 + TILE_W - 3) / 256, (y0 + ROOF_H - 2) / 256)
    return ((x0 + 1) / 256, (y0 + ROOF_H + 1) / 256, (x0 + TILE_W - 1) / 256, (y0 + TILE_H - 1) / 256)


def atlas(v='dry', seed=7):
    rng = np.random.default_rng(seed)
    a = np.zeros((256, 256, 4), float); a[..., 3] = 255
    for k, st in enumerate(STYLES):
        x0, y0 = (k % 4) * TILE_W, (k // 4) * TILE_H
        wall, win = (np.array(c, float) for c in FACADE[st])
        t = np.zeros((TILE_H, TILE_W, 3)); t[:] = wall
        if st == 'marble':                                   # museum: columns and a cornice
            for cxp in range(4, TILE_W, 8):
                t[ROOF_H + 14:TILE_H - 8, cxp:cxp + 3] = wall * 1.06
                t[ROOF_H + 14:TILE_H - 8, cxp + 3:cxp + 5] = wall * 0.78
            t[ROOF_H:ROOF_H + 12] = wall * 0.92; t[TILE_H - 8:] = wall * 0.88
        else:
            cols = 8 if st not in ('glass', 'black') else 10
            for r in range(ROOF_H + 3, TILE_H - 2, 4):
                for c in range(cols):
                    cx0 = 2 + c * (TILE_W - 4) // cols
                    w = max(2, (TILE_W - 4) // cols - 2)
                    shade = rng.uniform(0.8, 1.15)
                    t[r:r + 2, cx0:cx0 + w] = win * shade
                    if v == 'night' and rng.random() < 0.35:
                        t[r:r + 2, cx0:cx0 + w] = np.array((255, 214, 140)) * rng.uniform(0.75, 1.0)
        roof = np.array(ROOF[st], float)
        if v == 'snow':
            roof = np.array((236, 238, 242), float)
        t[:ROOF_H] = roof
        if v == 'night':
            lit = (t[ROOF_H:] > 200).all(-1) if False else None
            base = t.copy()
            t = base * 0.22
            # keep lit windows bright
            mask = (base[..., 0] > 200) & (base[..., 2] < 170)
            t[mask] = base[mask]
        a[y0:y0 + TILE_H, x0:x0 + TILE_W, :3] = t
    a[..., :3] += rng.normal(0, 2.5, a[..., :3].shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')


def ground(v='dry', size=1024):
    g = cx.paint_ground(size).astype(float)
    c = cx.classify_grid(size)
    if v == 'snow':
        snowy = np.isin(c, (0, 2, 3, 6, 7, 8))
        g[snowy] = g[snowy] * 0.25 + np.array((232, 234, 238)) * 0.75
        g[c == 5] = (110, 110, 112)
        g[c == 1] *= 0.85
    elif v == 'night':
        rng = np.random.default_rng(11)
        g *= 0.16
        roads = (c == 5) | (c == 3)
        lights = roads & (rng.random(c.shape) < 0.05)
        g[lights] = (255, 190, 110)
        urban = c == 0
        win = urban & (rng.random(c.shape) < 0.012)
        g[win] = (240, 200, 140)
        g[c == 1] = (10, 18, 28)
    im = np.clip(g, 0, 255).astype(np.uint8)
    h = size // 2
    north = Image.fromarray(im[:h]).resize((512, 256), Image.LANCZOS)
    south = Image.fromarray(im[h:]).resize((512, 256), Image.LANCZOS)
    return north.convert('RGBA'), south.convert('RGBA')


def band(v='dry', W=1024, H=128, seed=3):
    """u = bearing/360 (0 = north, clockwise).  North: distant North Side high-rises; NE..SSE: Lake Michigan to the
    horizon; S and W: low city.  Everything hazy; transparent sky above."""
    rng = np.random.default_rng(seed)
    a = np.zeros((H, W, 4), float)
    haze = np.array((150, 162, 176), float)
    lake = np.array((92, 120, 140), float)
    horizon = int(H * 0.86)                    # ground level in the band (the band dips 2 m below the ground)
    x = 0
    while x < W:
        brg = x / W * 360.0
        if 40 <= brg <= 165:                   # lake to the horizon
            hgt = 0
            w = 1
            a[horizon - 6:, x, :3] = lake; a[horizon - 6:, x, 3] = 255
            x += w
            continue
        north = brg >= 300 or brg < 40
        w = int(rng.integers(3, 9))
        if north:
            hgt = int(rng.uniform(0.15, 0.55) * horizon) if rng.random() < 0.8 else int(rng.uniform(0.05, 0.15) * horizon)
        else:
            hgt = int(rng.uniform(0.03, 0.16) * horizon) if rng.random() < 0.85 else int(rng.uniform(0.15, 0.28) * horizon)
        col = haze * rng.uniform(0.86, 1.04)
        top = horizon - hgt
        a[top:, x:x + w, :3] = col; a[top:, x:x + w, 3] = 255
        a[horizon:, x:x + w, :3] = haze * 0.8
        x += w
    # thin ground strip all round below the horizon (meets the ground ring)
    a[horizon:, :, 3] = 255
    lake_cols = np.array([40 <= (i / W * 360.0) <= 165 for i in range(W)])
    a[horizon:, lake_cols, :3] = lake
    a[horizon:, ~lake_cols, :3] = haze * 0.75
    if v == 'snow':
        sel = a[..., 3] > 0
        a[sel, :3] = a[sel, :3] * 0.6 + np.array((220, 224, 230)) * 0.4
    elif v == 'night':
        sel = a[..., 3] > 0
        base = a.copy()
        a[sel, :3] = np.array((22, 26, 36))
        a[horizon:, lake_cols, :3] = (8, 14, 22)
        lit = sel & (rng.random(sel.shape) < 0.06) & ~np.repeat(lake_cols[None], H, 0)
        lit[horizon:] = False
        a[lit, :3] = (250, 210, 150)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')


if __name__ == '__main__':
    out = '/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/'
    rows = []
    for v in ('dry', 'snow', 'night'):
        at = atlas(v); n, s = ground(v); b = band(v)
        bg = lambda im: Image.alpha_composite(Image.new('RGBA', im.size, (200, 216, 232, 255)), im).convert('RGB')
        row = Image.new('RGB', (256 + 512 + 512 + 8, 256), (255, 255, 255))
        row.paste(bg(at), (0, 0)); row.paste(n.convert('RGB'), (260, 0)); row.paste(s.convert('RGB'), (776, 0))
        rows.append(row); rows.append(bg(b).resize((1280, 80)))
    H = sum(r.size[1] for r in rows); sheet = Image.new('RGB', (1288, H), (255, 255, 255)); y = 0
    for r in rows:
        sheet.paste(r, (0, y)); y += r.size[1]
    sheet.save(out + 'chicago_tex.png'); print('ok')
