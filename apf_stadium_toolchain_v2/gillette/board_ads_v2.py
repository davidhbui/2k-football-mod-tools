"""BA2 (user 2026-10-26): video-board ad columns rebuilt from real logo artwork instead of photo crops.
Same six columns (north 1-4, south left/right), same sizes and two-panel layout as the GS12/GS15 photo
rectifications, backgrounds matched to the photos.  Drawn at 2x, area-downsampled.  Writes *_v2.png beside the
originals in gillette-art (the photo versions stay).   python3 board_ads_v2.py [proof.png]"""
import sys, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
ART = Path.home() / 'Downloads' / '2k8Textures' / 'gillette-art'
if not ART.exists():
    ART = Path.home() / 'mnt' / 'Downloads' / '2k8Textures' / 'gillette-art'
LG = ART / 'logos'
SS = 2


def load_logo(name, crop=None):
    im = Image.open(LG / name).convert('RGBA')
    if crop: im = im.crop(crop)
    a = np.asarray(im).astype(float)
    rgb, al = a[..., :3], a[..., 3] / 255
    if al.min() > 0.99:                                     # white background -> alpha from distance to white
        al = np.clip((255 - rgb.min(-1)) / 255 * 1.6, 0, 1)
        rgb = np.clip((rgb - (1 - al[..., None]) * 255) / np.maximum(al[..., None], 1e-3), 0, 255)
    out = np.dstack([rgb, al * 255]).astype(np.uint8)
    im = Image.fromarray(out, 'RGBA')
    return im.crop(im.getbbox())


def recolor(im, rgb, keep=None):
    """all ink -> rgb, except pixels where keep(r,g,b) is true."""
    a = np.asarray(im).astype(float); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = np.ones(r.shape, bool) if keep is None else ~keep(r, g, b)
    a[..., :3] = np.where(m[..., None], np.array(rgb, float), a[..., :3])
    return Image.fromarray(a.astype(np.uint8), 'RGBA')


red = lambda r, g, b: (r > 150) & (g < 110) & (b < 120)
orange = lambda r, g, b: (r > 180) & (g > 60) & (g < 150) & (b < 90)


def place(canvas, im, box, margin=0.12):
    x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0
    s = min(w * (1 - 2 * margin) / im.width, h * (1 - 2 * margin) / im.height)
    im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    canvas.alpha_composite(im, (int(x0 + (w - im.width) / 2), int(y0 + (h - im.height) / 2)))


def column(size, top_bg, bot_bg, top, bot, split=0.5):
    W, H = size[0] * SS, size[1] * SS; s = int(H * split)
    c = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(c)
    d.rectangle((0, 0, W, s), fill=top_bg); d.rectangle((0, s, W, H), fill=bot_bg)
    d.rectangle((0, s - SS * 3, W, s + SS * 3), fill=(18, 18, 22))      # LED panel seam (photos)
    top(c, (0, 0, W, s - SS * 3)); bot(c, (0, s + SS * 3, W, H))
    return c.resize(size, Image.LANCZOS).convert('RGB')


WHITE = (255, 255, 255)


def win(c, box):
    lg = load_logo('win_waste.png'); x = int(lg.width * 0.36)         # circle | words
    circ, words = lg.crop((0, 0, x, lg.height)), recolor(lg.crop((x, 0, lg.width, lg.height)), WHITE)
    lg2 = Image.new('RGBA', lg.size); lg2.alpha_composite(circ, (0, 0)); lg2.alpha_composite(words, (x, 0))
    place(c, lg2, box, 0.08)


def ariens(c, box):
    lg = load_logo('ariens.png', (60, 262, 690, 414))                  # horizontal lockup
    lg = recolor(lg, WHITE, keep=orange)
    x0, y0, x1, y1 = box; h = y1 - y0
    place(c, lg, (x0, y0, x1, y0 + int(h * 0.38)), 0.08)
    from PIL import ImageFilter
    mw = Image.open(LG / 'ariens_mower.png').convert('RGBA'); mw = mw.crop(mw.getbbox())       # user's product shot (alpha)
    sh = Image.new('RGBA', mw.size, (40, 14, 0, 0)); sh.putalpha(mw.getchannel('A').point(lambda v: int(v * 0.55)))
    pad = 24; mi = Image.new('RGBA', (mw.width + 2 * pad, mw.height + 2 * pad))
    mi.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)) if False else sh, (pad + 6, pad + 8)); mi = mi.filter(ImageFilter.GaussianBlur(8))
    mi.alpha_composite(mw, (pad, pad))                                  # soft dark shadow so orange reads on orange
    place(c, mi, (x0, y0 + int(h * 0.38), x1, y1), 0.06)


def dunkin(c, box):
    x0, y0, x1, y1 = box; W, h = x1 - x0, y1 - y0
    d = ImageDraw.Draw(c); d.rectangle(box, fill=(255, 255, 255))
    d.rectangle((x0, y0, x1, y0 + int(h * 0.06)), fill=(239, 106, 0)); d.rectangle((x0, y1 - int(h * 0.06), x1, y1), fill=(239, 106, 0))
    b = Image.open(LG / 'dunkin_rewards.png').convert('RGBA')
    cup = b.crop((10, 70, 560, 655))
    place(c, cup, (x0, y0 + int(h * 0.08), x0 + int(W * 0.44), y1 - int(h * 0.08)), 0.03)
    parts = [load_logo('dunkin_rewards.png', (990, 150, 1380, 300)),            # DUNKIN' REWARDS
             load_logo('dunkin_rewards.png', (770, 345, 1150, 420)),            # EARN ON
             load_logo('dunkin_rewards.png', (1150, 345, 1595, 420))]           # EVERY RUN
    rx0 = x0 + int(W * 0.45); rw = x1 - rx0; ys = [0.10, 0.50, 0.70]; hs = [0.36, 0.18, 0.18]
    for im, yy, hh in zip(parts, ys, hs):
        place(c, im, (rx0, y0 + int(h * yy), x1, y0 + int(h * (yy + hh))), 0.04)


def moderna(c, box):
    lg = load_logo('moderna.png'); a = np.asarray(lg).astype(float); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    isred = r > b
    a[..., :3] = np.where(isred[..., None], np.array([218, 41, 54.]), np.array([96, 184, 232.]))
    place(c, Image.fromarray(a.astype(np.uint8), 'RGBA'), box, 0.08)


def logo_white(name, crop=None, keep=None, margin=0.12):
    return lambda c, box: place(c, recolor(load_logo(name, crop), WHITE, keep), box, margin)


def logo_as_is(name, margin=0.12):
    return lambda c, box: place(c, load_logo(name), box, margin)


def suffolk(c, box):
    src = Image.open(LG / 'suffolk.png').convert('RGBA'); y = 528                # box ends at y 528 (1807 x 690 art)
    box_im = src.crop((0, 0, src.width, y))
    tag = recolor(load_logo('suffolk.png', (0, y, src.width, src.height)), WHITE)
    out = Image.new('RGBA', (src.width, y + 40 + tag.height)); out.alpha_composite(box_im, (0, 0))
    out.alpha_composite(tag, ((src.width - tag.width) // 2, y + 40))
    d = ImageDraw.Draw(out); d.rectangle((0, 0, src.width - 1, y - 1), outline=(205, 205, 210, 255), width=10)   # edge vs navy panel
    place(c, out, box, 0.07)


COLUMNS = {
    'board_ad_1': ((512, 600), (34, 34, 38), (56, 81, 111), moderna, win),
    'board_ad_2': ((512, 600), (12, 40, 92), (226, 40, 92), suffolk, logo_white('bankofamerica.png', margin=0.13)),
    'board_ad_3': ((512, 600), (240, 104, 40), (255, 255, 255), ariens, dunkin),
    'board_ad_4': ((512, 600), (0, 96, 150), (24, 32, 80), logo_white('bostonscientific.png', margin=0.1), logo_white('budlight.png', margin=0.14)),
    'south_board_ad_left': ((440, 612), (226, 30, 62), (14, 16, 18), logo_white('empower.png', margin=0.1), logo_white('verizon.png', margin=0.12)),
    'south_board_ad_right': ((428, 616), (18, 150, 230), (18, 72, 172), logo_white('globalization.png', margin=0.08), logo_white('michelobultra.png', keep=red, margin=0.12)),
}


def build(proof=None):
    olds, news = [], []
    for k, (size, tb, bb, top, bot) in COLUMNS.items():
        im = column(size, tb + (255,), bb + (255,), top, bot); im.save(ART / f'{k}_v2.png'); news.append(im)
        olds.append(Image.open(ART / f'{k}.png').convert('RGB'))
    if proof:
        H = 520; row = lambda L: [i.resize((int(i.width * H / i.height), H), Image.LANCZOS) for i in L]
        o, n = row(olds), row(news); W = sum(i.width + 10 for i in o)
        c = Image.new('RGB', (W, 2 * H + 30), (15, 15, 15)); x = 0
        for a, b in zip(o, n): c.paste(a, (x, 0)); c.paste(b, (x, H + 30)); x += a.width + 10
        c.save(proof)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else None)
