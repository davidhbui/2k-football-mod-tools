"""SF71 (user: "add 1990s-like ads to the ad boards"): our own painting of ten 1990s-style sponsor panels for the
ad boards on the stands' rim, written over Metro texture 18 (1024^2 DXT1, the 2 x 5 ad atlas of materials 39 /
22).  soldier_game.ad_uv maps each board facet (3.5 x 1.2 m) onto one panel, u (col + 0.02 .. 0.98) / 2,
v (row + 0.04 .. 0.96) / 5, so each panel is painted over its whole 512 x 204.8 cell with the content inside
that window.  Every sponsor is invented (no real brands or logos); the first three match the scoreboard's ads.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

S = 3                                   # paint at 3x, then down
CW, CH = 512 * S, 205 * S               # one cell
WIN = (int(0.02 * 512 * S), int(0.04 * 204.8 * S), int(0.98 * 512 * S), int(0.96 * 204.8 * S))
SERIF_B = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
SERIF_BI = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf'
SANS_B = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
SANS_BO = '/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf'
COND_B = '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'
INTER_BI = '/usr/share/fonts/opentype/inter/Inter-BlackItalic.otf'
INTER_B = '/usr/share/fonts/opentype/inter/Inter-Black.otf'
WHITE, RED, NAVY = (246, 244, 236), (200, 30, 36), (22, 34, 78)


def F(path, px):
    return ImageFont.truetype(path, max(8, int(px)))


def fit(d, text, path, h, w):
    f = F(path, h)
    while d.textlength(text, font=f) > w and h > 8:
        h *= 0.95; f = F(path, h)
    return f


def box():
    x0, y0, x1, y1 = WIN
    return x0, y0, x1, y1, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0


def grad(w, h, c0, c1, horizontal=True):
    t = np.linspace(0, 1, w if horizontal else h)
    g = (np.array(c0)[None] * (1 - t[:, None]) + np.array(c1)[None] * t[:, None])
    a = np.repeat(g[None], h, 0) if horizontal else np.repeat(g[:, None], w, 1)
    return Image.fromarray(a.astype(np.uint8))


def ad_lager(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    d.rectangle([0, 0, CW, CH], fill=RED)
    d.rectangle([x0 + 10 * S, y0 + 10 * S, x1 - 10 * S, y1 - 10 * S], outline=WHITE, width=4 * S)
    d.rectangle([x0 + 20 * S, y0 + 20 * S, x1 - 20 * S, y1 - 20 * S], outline=WHITE, width=1 * S)
    f = fit(d, 'LAKESHORE', SERIF_B, h * 0.42, w * 0.8)
    d.text((cx, cy - h * 0.1), 'LAKESHORE', font=f, fill=WHITE, anchor='mm')
    rw, ry = w * 0.32, cy + h * 0.24
    d.polygon([(cx - rw, ry - 15 * S), (cx + rw, ry - 15 * S), (cx + rw - 12 * S, ry), (cx + rw, ry + 15 * S),
               (cx - rw, ry + 15 * S), (cx - rw + 12 * S, ry)], fill=WHITE)
    d.text((cx, ry), 'LAGER  BEER', font=fit(d, 'LAGER  BEER', SERIF_B, 22 * S, rw * 1.6), fill=RED, anchor='mm')


def ad_cola(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    d.rectangle([0, 0, CW, CH], fill=RED)
    d.rectangle([x0 + 8 * S, y0 + 8 * S, x1 - 8 * S, y1 - 8 * S], fill=WHITE)
    blue = (28, 62, 150)
    for k, ww in ((0, 26 * S), (36 * S, 10 * S)):
        d.polygon([(x0 + 8 * S, y1 - 40 * S - k), (x0 + w * 0.36, y0 + 14 * S - k * 0.3),
                   (x0 + w * 0.36, y0 + 14 * S + ww - k * 0.3), (x0 + 8 * S, y1 - 40 * S - k + ww)], fill=blue)
    d.rectangle([x0 + 8 * S, y1 - 30 * S, x1 - 8 * S, y1 - 24 * S], fill=blue)
    d.text((x0 + w * 0.64, cy - h * 0.08), 'Prairie', font=fit(d, 'Prairie', INTER_BI, h * 0.55, w * 0.55), fill=RED, anchor='mm')
    d.text((x0 + w * 0.76, cy + h * 0.27), 'COLA', font=F(INTER_B, h * 0.2), fill=blue, anchor='mm')


def ad_motor(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    d.rectangle([0, 0, CW, CH], fill=(30, 30, 32))
    d.rectangle([x0, y0 + h * 0.18, x1, y1 - h * 0.18], fill=RED)
    d.rectangle([x0, y0 + h * 0.18, x1, y0 + h * 0.18 + 4 * S], fill=(250, 200, 40))
    d.rectangle([x0, y1 - h * 0.18 - 4 * S, x1, y1 - h * 0.18], fill=(250, 200, 40))
    d.text((x0 + w * 0.29, cy), 'Midway', font=fit(d, 'Midway', SERIF_BI, h * 0.5, w * 0.42), fill=WHITE, anchor='mm')
    d.text((x0 + w * 0.76, cy - h * 0.07), 'MOTOR OIL', font=fit(d, 'MOTOR OIL', SANS_B, h * 0.17, w * 0.34), fill=WHITE, anchor='mm')
    d.text((x0 + w * 0.76, cy + h * 0.13), '10W-30  ·  SINCE 1924', font=fit(d, '10W-30  ·  SINCE 1924', COND_B, h * 0.1, w * 0.34), fill=(250, 200, 40), anchor='mm')


def ad_pager(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    im.paste(grad(CW, CH, (20, 150, 160), (110, 40, 150)), (0, 0))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(4)
    for _ in range(60):                                   # 90s confetti: squiggles, triangles, dots
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if x0 + w * 0.08 < x < x0 + w * 0.97 and y0 + h * 0.12 < y < y1 - h * 0.12:
            continue                                      # keep the confetti off the lettering
        c = [(250, 220, 60), (255, 120, 190), (240, 240, 240)][int(rng.integers(3))]
        k = int(rng.integers(3))
        if k == 0:
            pts = [(x + i * 6 * S, y + (5 * S if i % 2 else -5 * S)) for i in range(5)]
            d.line(pts, fill=c, width=3 * S)
        elif k == 1:
            d.polygon([(x, y), (x + 14 * S, y + 4 * S), (x + 4 * S, y + 14 * S)], fill=c)
        else:
            d.ellipse([x, y, x + 7 * S, y + 7 * S], fill=c)
    d.text((x0 + w * 0.42, cy - h * 0.1), 'SkyPage', font=fit(d, 'SkyPage', INTER_BI, h * 0.5, w * 0.62), fill=WHITE, anchor='mm')
    d.text((x0 + w * 0.42, cy + h * 0.27), 'PAGERS  ·  CELLULAR', font=fit(d, 'PAGERS  ·  CELLULAR', SANS_B, h * 0.13, w * 0.6), fill=(250, 220, 60), anchor='mm')
    px0, py0 = x0 + w * 0.8, cy - h * 0.3                # a pager
    d.rounded_rectangle([px0, py0, px0 + w * 0.13, py0 + h * 0.6], 8 * S, fill=(30, 30, 36))
    d.rectangle([px0 + 8 * S, py0 + 10 * S, px0 + w * 0.13 - 8 * S, py0 + h * 0.25], fill=(150, 200, 120))
    d.text((px0 + w * 0.065, py0 + h * 0.15), '0199', font=fit(d, '0199', COND_B, h * 0.09, w * 0.1), fill=(30, 50, 30), anchor='mm')


def ad_battery(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    d.rectangle([0, 0, CW, CH], fill=(12, 12, 14))
    for i in range(6):                                    # orange speed stripes
        d.polygon([(x0 + w * (0.02 + i * 0.03), y1), (x0 + w * (0.10 + i * 0.03), y0), (x0 + w * (0.115 + i * 0.03), y0),
                   (x0 + w * (0.035 + i * 0.03), y1)], fill=(255, 120 + i * 18, 20))
    d.text((x0 + w * 0.52, cy - h * 0.06), 'HYPER-CELL', font=fit(d, 'HYPER-CELL', INTER_BI, h * 0.42, w * 0.56), fill=(255, 230, 40), anchor='mm')
    d.text((x0 + w * 0.52, cy + h * 0.27), 'ALKALINE BATTERIES', font=fit(d, 'ALKALINE BATTERIES', SANS_B, h * 0.12, w * 0.5), fill=WHITE, anchor='mm')
    bx, by = x0 + w * 0.84, cy - h * 0.16                # battery icon
    d.rounded_rectangle([bx, by, bx + w * 0.12, by + h * 0.32], 6 * S, fill=(255, 140, 20))
    d.rectangle([bx + w * 0.06, by, bx + w * 0.12, by + h * 0.32], fill=(40, 40, 44))
    d.rectangle([bx + w * 0.12, by + h * 0.1, bx + w * 0.13, by + h * 0.22], fill=(190, 190, 190))


def ad_drink(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    im.paste(grad(CW, CH, (150, 220, 40), (20, 170, 150)), (0, 0))
    d = ImageDraw.Draw(im)
    for r, c in ((h * 0.55, (255, 255, 255)), (h * 0.45, (250, 230, 40))):    # splash burst
        pts = []
        for i in range(24):
            a = i * np.pi / 12
            rr = r * (1.0 if i % 2 == 0 else 0.7)
            pts.append((x0 + w * 0.15 + rr * np.cos(a), cy + rr * 0.8 * np.sin(a)))
        d.polygon(pts, fill=c)
    d.text((x0 + w * 0.15, cy), 'NEW!', font=F(INTER_BI, h * 0.2), fill=(220, 30, 90), anchor='mm')
    d.text((x0 + w * 0.62, cy - h * 0.08), 'TURBO-BLAST', font=fit(d, 'TURBO-BLAST', INTER_BI, h * 0.38, w * 0.6), fill=(30, 20, 80), anchor='mm')
    d.text((x0 + w * 0.62, cy + h * 0.25), 'THIRST QUENCHER', font=fit(d, 'THIRST QUENCHER', SANS_BO, h * 0.13, w * 0.5), fill=WHITE, anchor='mm')


def ad_pizza(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    d.rectangle([0, 0, CW, CH], fill=WHITE)
    sq = 14 * S                                           # checkered border
    for yy in range(0, CH, sq):
        for xx in range(0, CW, sq):
            if (xx // sq + yy // sq) % 2 == 0 and (yy < y0 + 2 * sq or yy > y1 - 3 * sq or xx < x0 + 2 * sq or xx > x1 - 3 * sq):
                d.rectangle([xx, yy, xx + sq, yy + sq], fill=RED)
    d.rectangle([x0 + 2 * sq, y0 + 2 * sq, x1 - 2 * sq, y1 - 2 * sq], fill=(250, 246, 232))
    g = (30, 120, 50)
    d.text((cx, cy - h * 0.1), 'WINDY CITY PIZZA', font=fit(d, 'WINDY CITY PIZZA', SERIF_B, h * 0.3, w * 0.74), fill=g, anchor='mm')
    d.text((cx, cy + h * 0.2), 'DEEP DISH  ·  WE DELIVER!', font=fit(d, 'DEEP DISH  ·  WE DELIVER!', SANS_BO, h * 0.13, w * 0.62), fill=RED, anchor='mm')


def ad_bank(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    d.rectangle([0, 0, CW, CH], fill=NAVY)
    gold = (214, 178, 90)
    d.rectangle([x0 + 8 * S, y0 + 8 * S, x1 - 8 * S, y1 - 8 * S], outline=gold, width=2 * S)
    ex, ey = x0 + w * 0.12, cy                            # columned emblem
    d.polygon([(ex - h * 0.22, ey - h * 0.12), (ex, ey - h * 0.3), (ex + h * 0.22, ey - h * 0.12)], fill=gold)
    for i in range(4):
        xx = ex - h * 0.18 + i * h * 0.12
        d.rectangle([xx, ey - h * 0.09, xx + h * 0.06, ey + h * 0.2], fill=gold)
    d.rectangle([ex - h * 0.24, ey + h * 0.22, ex + h * 0.24, ey + h * 0.27], fill=gold)
    d.text((x0 + w * 0.57, cy - h * 0.1), 'NORTHSHORE SAVINGS', font=fit(d, 'NORTHSHORE SAVINGS', SERIF_B, h * 0.26, w * 0.7), fill=WHITE, anchor='mm')
    d.text((x0 + w * 0.57, cy + h * 0.2), 'A FRIEND OF THE FAMILY SINCE 1921', font=fit(d, 'A FRIEND OF THE FAMILY SINCE 1921', COND_B, h * 0.11, w * 0.62), fill=gold, anchor='mm')


def ad_video(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    d.rectangle([0, 0, CW, CH], fill=(70, 30, 120))
    for yy in (y0 + 6 * S, y1 - 22 * S):                  # film-strip edges
        d.rectangle([x0, yy, x1, yy + 16 * S], fill=(20, 20, 24))
        for xx in np.arange(x0 + 8 * S, x1 - 8 * S, 22 * S):
            d.rectangle([xx, yy + 4 * S, xx + 10 * S, yy + 12 * S], fill=(230, 230, 230))
    d.text((x0 + w * 0.42, cy - h * 0.05), 'REEL TIME VIDEO', font=fit(d, 'REEL TIME VIDEO', INTER_BI, h * 0.3, w * 0.66), fill=(255, 220, 40), anchor='mm')
    d.text((x0 + w * 0.42, cy + h * 0.2), 'RENT 2 MOVIES, GET 1 FREE', font=fit(d, 'RENT 2 MOVIES, GET 1 FREE', SANS_B, h * 0.1, w * 0.6), fill=WHITE, anchor='mm')
    tx, ty = x0 + w * 0.86, cy                            # a VHS tape
    d.rectangle([tx - w * 0.09, ty - h * 0.2, tx + w * 0.09, ty + h * 0.2], fill=(25, 25, 28))
    for k in (-1, 1):
        d.ellipse([tx + k * w * 0.045 - h * 0.08, ty - h * 0.08, tx + k * w * 0.045 + h * 0.08, ty + h * 0.08], fill=(200, 200, 200))
    d.rectangle([tx - w * 0.07, ty - h * 0.18, tx + w * 0.07, ty - h * 0.1], fill=(255, 220, 40))


def ad_shoes(im, d):
    x0, y0, x1, y1, cx, cy, w, h = box()
    d.rectangle([0, 0, CW, CH], fill=(16, 16, 18))
    pts = [(x0, y1 - h * 0.25), (x0 + w * 0.25, y0 + h * 0.3), (x0 + w * 0.32, y0 + h * 0.5), (x0 + w * 0.55, y0 + h * 0.12),
           (x0 + w * 0.6, y0 + h * 0.2), (x0 + w * 0.33, y0 + h * 0.72), (x0 + w * 0.26, y0 + h * 0.52), (x0, y1 - h * 0.05)]
    d.polygon(pts, fill=(240, 40, 150))                   # zig-zag bolt
    d.polygon([(x1 - w * 0.2, y0), (x1, y0), (x1, y0 + h * 0.5)], fill=(20, 200, 210))
    d.polygon([(x1 - w * 0.1, y1), (x1, y1), (x1, y1 - h * 0.35)], fill=(250, 220, 40))
    d.text((x0 + w * 0.6, cy - h * 0.04), 'VELOCITY', font=fit(d, 'VELOCITY', INTER_BI, h * 0.42, w * 0.55), fill=WHITE, anchor='mm')
    d.text((x0 + w * 0.6, cy + h * 0.27), 'ATHLETIC FOOTWEAR', font=fit(d, 'ATHLETIC FOOTWEAR', SANS_B, h * 0.11, w * 0.45), fill=(20, 200, 210), anchor='mm')


ADS = [ad_lager, ad_cola, ad_motor, ad_pager, ad_battery, ad_drink, ad_pizza, ad_bank, ad_video, ad_shoes]


def panel(fn):
    im = Image.new('RGB', (CW, CH), (0, 0, 0))
    fn(im, ImageDraw.Draw(im))
    return im.filter(ImageFilter.GaussianBlur(S * 0.35))


def paint():
    """1024^2 RGBA atlas: panel k at col k % 2, row k // 2 (the order soldier_game.ad_uv uses)."""
    out = Image.new('RGB', (1024, 1024), (40, 40, 40))
    for k, fn in enumerate(ADS):
        col, row = k % 2, k // 2
        y0 = int(round(row * 204.8)); y1 = int(round((row + 1) * 204.8))
        out.paste(panel(fn).resize((512, y1 - y0), Image.LANCZOS), (col * 512, y0))
    return out.convert('RGBA')


if __name__ == '__main__':
    paint().save('/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/ads90s.png')
