#!/usr/bin/env python3
"""Photoshop templates for the user's Gillette stadium art (GS5).

Each template is the art's real on-screen shape at about 2x the resolution the game gets, so the user works in
true proportions and the packer (GS5) does the downsampling and slot packing.  For every item:
    <name>.png          blank canvas (solid grey, or transparent where the slot has alpha)
    <name>_GUIDES.png   transparent overlay: safe area, centre lines, tiling seams, labels (put on top, hide/delete)

Slot plan (free Federal Financial textures; slot = texture index in the stadium SCNE):
    banner_1..6        tex 80  1024x1024 DXT1   3 x 2 grid, 341x512 per banner, shown 2.75 x 5.56 m (user art 1:2.02)
    sign_gillette      tex 35   512x512  DXT5   2 strips of 512x256 (GS4d: replaces wordmark_sign)
    sign_stadium       tex 38   512x512  DXT5   3 strips of 512x170
    north_ad_strip     tex 93   512x512  DXT5   5 strips of 512x100 (no alpha used)
    glass_building     tex 34   512x512  DXT5   optional
    north_board_L/R    tex 19  1024x1024 DXT1   stacked 1024x512 each (GS4c panel is 39.9 x 18.3 m, 2.18:1)
    south_board_L/R    tex 22   512x512  DXT1   side by side 256x512 each (panel 12 x 12.65 m)
    ribbon             tex 52   512x256  DXT1   4 strips 512x64  -> 2048x64 effective, tiles horizontally
    wall_pad           tex 87   512x512  DXT1   4 strips 512x128 -> 2048x128 effective, tiles horizontally
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'

SB = ['XXXVI (2001 season)', 'XXXVIII (2003)', 'XXXIX (2004)', 'XLIX (2014)', 'LI (2016)', 'LIII (2018)']

ITEMS = [
    # name, w, h, alpha, tile, where, slot, native
    ('banner', 400, 808, False, False,
     'Six Super Bowl banners hanging under the south end building sign. Make banner_1.png ... banner_6.png '
     '(oldest first): ' + ', '.join(f'{i + 1} = {s}' for i, s in enumerate(SB)) + '.',
     'tex 80, 1024x1024, no transparency', '~250 x 510 per banner'),
    ('sign_gillette', 1791, 512, True, False,
     'The "Gillette" word on its own, letters only. Used on top of the south sign beam (above STADIUM) and on top of '
     'the north board left of the lighthouse (photos 1/4/5).', 'tex 35, 512x512 with transparency', '~830 x 320'),
    ('sign_stadium', 1862, 400, True, False,
     'The "STADIUM" word on its own, letters only. Used on the south sign beam face and on top of the north board '
     'right of the lighthouse.', 'tex 38, 512x512 with transparency', '~1050 x 170'),
    ('north_ad_strip', 4096, 190, False, False,
     'Sponsor strip hung under the centre of the north board (52 x 2.6 m, photos 1/3/5).',
     'tex 93, 512x512, no transparency', '~2560 x 100'),
    ('glass_building', 2048, 512, True, False,
     'Sign on the outside of the glass building behind the north board (seen from outside and through the '
     'gateway). Transparent background. Optional.', 'tex 34, 512x512 with transparency', '1024 x 256'),
    ('north_board_left', 2048, 940, False, False,
     'North video board, the panel LEFT of the video as seen from the field (scores / stats / ads). '
     'Panel is 40 x 18.3 m.', 'tex 19, 1024x1024 (top half), no transparency', '1024 x 470'),
    ('north_board_right', 2048, 940, False, False,
     'North video board, the panel RIGHT of the video as seen from the field.', 'tex 19 (bottom half)', '1024 x 470'),
    ('south_board_left', 1024, 1080, False, False,
     'South board, the panel LEFT of the video as seen from the field. Panel is 12 x 12.65 m.',
     'tex 22, 512x512 (left half), no transparency', '~360 x 380'),
    ('south_board_right', 1024, 1080, False, False,
     'South board, the panel RIGHT of the video as seen from the field.', 'tex 22 (right half)', '~360 x 380'),
    ('ribbon', 4096, 128, False, True,
     'LED ribbon boards on the club fronts, upper-deck fronts and corners (1 m tall). Repeats all the way '
     'round: the left and right edges must join seamlessly.', 'tex 52, 512x256, no transparency', '2048 x 64'),
    ('wall_pad', 4096, 256, False, True,
     'Padded wall round the field (about 2 m tall). Repeats round the field: left and right edges must '
     'join seamlessly.', 'tex 87, 512x512, no transparency', '2048 x 128'),
]


def font(sz):
    return ImageFont.truetype(FONT, sz)


def guides(w, h, alpha, tile, label, native):
    g = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    cyan, mag, yel = (0, 220, 255, 255), (255, 0, 200, 255), (255, 220, 0, 255)
    m = max(4, round(min(w, h) * 0.06))
    d.rectangle([0, 0, w - 1, h - 1], outline=mag, width=2)                     # canvas edge = texture edge
    d.rectangle([m, m, w - 1 - m, h - 1 - m], outline=cyan, width=2)           # keep text inside
    d.line([w // 2, 0, w // 2, h], fill=(0, 220, 255, 120), width=1)
    d.line([0, h // 2, w, h // 2], fill=(0, 220, 255, 120), width=1)
    if tile:
        for x in (0, w - 1):
            d.line([x, 0, x, h], fill=yel, width=4)
        for k in range(1, 4):                                                   # where the game splits strips
            x = w * k // 4
            d.line([x, 0, x, h], fill=(255, 220, 0, 90), width=1)
    fs = max(10, min(28, h // 9, w // 24))
    parts = [label, f'{w}x{h}', f'(game gets {native})']
    if alpha:
        parts.append('TRANSPARENT background')
    if tile:
        parts.append('TILES: left edge meets right edge')
    room = w - 2 * m - 8
    f = font(fs)
    lines, cur = [], ''
    for p_ in parts:                                   # wrap to the canvas width
        t = (cur + '  ' + p_).strip()
        if cur and d.textlength(t, font=f) > room:
            lines.append(cur); cur = p_
        else:
            cur = t
    lines.append(cur)
    if tile and h < 200:                               # thin strips: one line, it fits across
        lines = ['  '.join(parts)]
    for i, ln in enumerate(lines):
        d.text((m + 4, m + 4 + i * (fs + 4)), ln, fill=yel, font=f)
    leg = ['cyan = safe area', 'magenta = texture edge']
    fl = font(max(9, fs - 4))
    if d.textlength('   '.join(leg), font=fl) <= room:
        leg = ['   '.join(leg)]
    for i, ln in enumerate(reversed(leg)):
        d.text((m + 4, h - m - (i + 1) * (fs + 2) - 4), ln, fill=cyan, font=fl)
    return g


def canvas(w, h, alpha):
    return Image.new('RGBA', (w, h), (0, 0, 0, 0)) if alpha else Image.new('RGB', (w, h), (128, 128, 128))


def overview(out: Path):
    W = 1800
    rows = []
    for name, w, h, alpha, tile, where, slot, native in ITEMS:
        s = min(560 / w, 300 / h)
        rows.append((name, w, h, alpha, tile, where, slot, native, s))
    H = 90 + sum(max(int(r[2] * r[8]), 120) + 40 for r in rows)
    img = Image.new('RGB', (W, H), (245, 245, 245))
    d = ImageDraw.Draw(img)
    d.text((30, 25), 'Gillette art templates (GS5) -- save finished art in 2k8Textures/gillette-art/ with these names',
           fill=(0, 0, 0), font=font(26))
    y = 90
    for name, w, h, alpha, tile, where, slot, native, s in rows:
        tw, th = int(w * s), int(h * s)
        if alpha:
            for yy in range(0, th, 16):
                for xx in range(0, tw, 16):
                    c = 255 if (xx // 16 + yy // 16) % 2 else 215
                    d.rectangle([30 + xx, y + yy, min(30 + xx + 15, 30 + tw), min(y + yy + 15, y + th)], fill=(c, c, c))
        else:
            d.rectangle([30, y, 30 + tw, y + th], fill=(128, 128, 128))
        d.rectangle([30, y, 30 + tw, y + th], outline=(200, 0, 160), width=2)
        x0 = 620
        d.text((x0, y), f'{name}.png   {w} x {h}' + ('   transparent' if alpha else '') + ('   tiles' if tile else ''),
               fill=(0, 0, 0), font=font(22))
        words, line, ly = where.split(), '', y + 34
        for wd in words:
            if len(line) + len(wd) > 95:
                d.text((x0, ly), line, fill=(40, 40, 40), font=font(16)); ly += 22; line = ''
            line += wd + ' '
        d.text((x0, ly), line, fill=(40, 40, 40), font=font(16)); ly += 22
        d.text((x0, ly), f'slot: {slot}; game resolution {native}', fill=(110, 110, 110), font=font(15))
        y += max(th, 120) + 40
    img.save(out / '00 OVERVIEW - what goes where.png')


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for name, w, h, alpha, tile, where, slot, native in ITEMS:
        canvas(w, h, alpha).save(out / f'{name}.png')
        guides(w, h, alpha, tile, name, native).save(out / f'{name}_GUIDES.png')
    overview(out)
    (out / 'templates.json').write_text(json.dumps(
        [dict(zip(('name', 'width', 'height', 'transparent', 'tiles', 'where', 'slot', 'game_resolution'), it))
         for it in ITEMS], indent=1))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
