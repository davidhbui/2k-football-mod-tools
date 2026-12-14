#!/usr/bin/env python3
"""Where each art template lands, and how the game videos sit in their screens (GS4d geometry).

Model surfaces are classified by part + position; the signs (not modelled yet) are drawn at their planned GS5
rectangles.  Everything else is greyed out.  Writes checks/GS4d_art_map.png and GS4d_video_fit.png.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gillette_model as GM          # noqa: E402
import render_views as R             # noqa: E402

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
COL = {'wall_pad': (230, 120, 30), 'ribbon': (250, 210, 40), 'north_board_left': (60, 170, 80),
       'north_board_right': (40, 120, 200), 'south_board_left': (60, 170, 80), 'south_board_right': (40, 120, 200),
       'north_ad_strip': (200, 60, 200), 'banner': (220, 40, 50), 'sign_gillette': (255, 255, 255),
       'sign_stadium': (190, 230, 255), 'glass_building': (255, 150, 200), 'VIDEO': (60, 220, 230)}

P = GM.P


def quad(c, w, h, axis='z'):
    cx, cy, cz = c
    if axis == 'z':
        a = np.array([(cx - w / 2, cy - h / 2, cz), (cx + w / 2, cy - h / 2, cz), (cx + w / 2, cy + h / 2, cz), (cx - w / 2, cy + h / 2, cz)])
    else:
        a = np.array([(cx, cy - h / 2, cz - w / 2), (cx, cy - h / 2, cz + w / 2), (cx, cy + h / 2, cz + w / 2), (cx, cy + h / 2, cz - w / 2)])
    return np.array([[a[0], a[1], a[2]], [a[0], a[2], a[3]]])


def scene():
    parts = GM.build()
    S = GM.SCREENS
    y0n, y1n = P['nb_y0'], P['nb_y0'] + P['nb_h']
    zs = -(P['wall_z'] + P['sb_off']); sy0, sy1 = P['sb_y0'], P['sb_y0'] + P['sb_h']
    T, C, L = [], [], []                          # triangles, colours, labels (None = background)
    for k, prt in parts.items():
        Pp, _, _, TT = prt.arrays()
        if not len(TT):
            continue
        tri = Pp[TT]
        cen = tri.mean(1)
        lab = np.array([None] * len(tri), object)
        if k == 'wall':
            lab[:] = 'wall_pad'
        if k == 'ribbon':
            for i, (x, y, z) in enumerate(cen):
                if z > 80 and y0n - 0.1 <= y <= y1n + 0.1:
                    lab[i] = 'north_board_left' if x > 0 else 'north_board_right'
                elif z > 85 and P['ad_y'][0] - 0.1 <= y <= P['ad_y'][1] + 0.1 and abs(x) <= P['ad_hw'] + 0.1:
                    lab[i] = 'north_ad_strip'
                elif abs(z - zs) < 0.2 and sy0 - 0.1 <= y <= sy1 + 0.1:
                    lab[i] = 'south_board_left' if x < 0 else 'south_board_right'
                elif abs(z - (zs - 1.0)) < 0.2 and y > sy1:
                    lab[i] = 'banner'
                else:
                    lab[i] = 'ribbon'
        base = np.tile(R.hexc(GM.COLORS[k]), (len(tri), 1))
        base = base * 0.35 + 150 * 0.65                     # grey everything...
        for i, l in enumerate(lab):
            if l:
                base[i] = COL[l]                            # ...except template surfaces
        T.append(tri); C.append(base); L += list(lab)
    extra = []
    # planned sign rectangles (GS5): south beam + north board top, glass building exterior
    by0, by1 = P['beam_y']
    extra += [('sign_stadium', quad((0, (by0 + by1) / 2, zs - 0.65), 12.5, 1.5)),
              ('sign_gillette', quad((0, by1 + 1.6, zs - 1.2), 10.0, 2.85))]
    zt = P['wall_z'] + P['nb_off'] - 0.1
    extra += [('sign_gillette', quad((11.5, y1n + 2.0, zt), 13.0, 3.7)),
              ('sign_stadium', quad((-13.5, y1n + 1.7, zt), 15.0, 3.2))]
    gb1 = P['wall_z'] + P['nb_off'] + P['nb_depth'] + 14.0
    extra += [('glass_building', quad((16.0, y1n - 6.0, gb1 + 0.15), 16.0, 4.0))]
    x, y, z = S['north_centre']; extra += [('VIDEO', quad((x, y, z - 0.05), 237 * 0.135, 133 * 0.135))]
    x, y, z = S['south']; extra += [('VIDEO', quad((x, y, z + 0.05), 103.4 * 0.238, 115.8 * 0.1036))]
    for l, q in extra:
        T.append(q); C.append(np.tile(COL[l], (2, 1))); L += [l, l]
    T = np.concatenate(T); C = np.concatenate(C)
    for i, b in enumerate(GM.BANNERS):                      # banner numbers for labels
        pass
    return T, C, np.array(L, object)


def project(pts, eye, at, W, H, fovx=70.0):
    eye = np.asarray(eye, float); at = np.asarray(at, float)
    f = at - eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 1.0, 0]); r /= np.linalg.norm(r); up = np.cross(r, f)
    Q = np.asarray(pts, float) - eye; z = Q @ f
    s = 1 / np.tan(np.radians(fovx) / 2)
    x = (Q @ r) / z * s; y = (Q @ up) / z * s
    return np.stack([(x + 1) * 0.5 * W, H / 2 - y * 0.5 * W], -1), z


def view(T, C, L, eye, at, title, labels=True, W=1000, H=560, fovx=70.0, extra_labels=(), only=None):
    ft, fc = R.field_tris()
    im = R.render(np.concatenate([ft, T]), np.concatenate([fc, R.shade(T, C)]), eye, at, W, H, fovx)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 15)
    d.rectangle([0, 0, W, 24], fill=(255, 255, 255)); d.text((8, 4), title, fill=(0, 0, 0), font=f)
    if labels:
        done = set()
        names = [l for l in dict.fromkeys(L) if l and l not in ('wall_pad', 'ribbon')]
        for nm in names + list(extra_labels):
            if nm == 'banner' or (only is not None and nm not in only):
                continue
            idx = np.nonzero(L == nm)[0]
            if not len(idx):
                continue
            groups = [idx]
            if nm in ('sign_gillette', 'sign_stadium'):
                groups = [idx[:2], idx[2:4]] if len(idx) >= 4 else [idx]
            if nm in ('wall_pad', 'ribbon'):
                groups = [idx[len(idx) // 3: len(idx) // 3 + 1]]
            for g in groups:
                c = T[g].reshape(-1, 3).mean(0)
                (px, py), z = project([c], eye, at, W, H, fovx)[0][0], project([c], eye, at, W, H, fovx)[1][0]
                if z <= 0.5 or not (0 <= px < W and 25 <= py < H):
                    continue
                key = (nm, int(px) // 60, int(py) // 30)
                if key in done:
                    continue
                done.add(key)
                txt = nm if nm != 'VIDEO' else 'game video'
                tw = d.textlength(txt, font=f)
                d.rectangle([px - tw / 2 - 4, py - 10, px + tw / 2 + 4, py + 10], fill=(0, 0, 0))
                d.text((px - tw / 2, py - 9), txt, fill=COL[nm], font=f)
    return im


def banner_labels(im, eye, at, W, H, fovx=70.0):
    d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 14)
    for b in GM.BANNERS:
        (px, py), z = [a[0] for a in project([b['centre']], eye, at, W, H, fovx)]
        if z > 0.5:
            d.text((px - 4, py - 8), str(b['index']), fill=(255, 255, 255), font=f)


def main():
    T, C, L = scene()
    W, H = 1000, 560
    NB = ('north_board_left', 'north_board_right', 'north_ad_strip', 'sign_gillette', 'sign_stadium', 'VIDEO')
    SB = ('south_board_left', 'south_board_right', 'sign_gillette', 'sign_stadium', 'VIDEO')
    V = [('North end from midfield', (0, 3, -10), (0, 24, 91), 70, NB),
         ('South end from midfield (banners numbered 1-6 = 2001 ... 2018)', (0, 3, 10), (0, 22, -80), 70, SB),
         ('North board, close (as seen from the north 30)', (0, 12, 45), (0, 30, 91), 62, NB),
         ('South end, close (banners 1-6 = 2001 ... 2018, left to right)', (0, 14, -30), (0, 26, -80), 62, SB),
         ('Sideline: ribbon boards (yellow) and wall pads (orange)', (-20, 6, -20), (60, 14, 20), 75, ()),
         ('Outside, behind the north end: glass_building sign (optional)', (16, 30, 190), (16, 30, 100), 60, ('glass_building',))]
    ims = []
    for title, e, a, fv, only in V:
        im = view(T, C, L, e, a, title, W=W, H=H, fovx=fv, only=only)
        if title.startswith('South'):
            banner_labels(im, e, a, W, H, fv)
        ims.append(im)
    sh = Image.new('RGB', (W * 2, H * 3 + 70), 'white')
    d = ImageDraw.Draw(sh); f = ImageFont.truetype(FONT, 18)
    d.text((10, 10), 'Where each art template goes (GS4d geometry). Grey = stadium, colours = template surfaces, '
           'cyan = game video.', fill=(0, 0, 0), font=f)
    x = 10
    for nm, c in COL.items():
        if nm in ('south_board_left', 'south_board_right'):
            continue
        lab = {'north_board_left': '*_board_left', 'north_board_right': '*_board_right', 'banner': 'banner_1..6',
               'VIDEO': 'game video'}.get(nm, nm)
        tw = d.textlength(lab, font=ImageFont.truetype(FONT, 15))
        d.rectangle([x, 40, x + 14, 54], fill=c, outline=(0, 0, 0)); d.text((x + 18, 38), lab, fill=(0, 0, 0), font=ImageFont.truetype(FONT, 15))
        x += tw + 34
    for i, im in enumerate(ims):
        sh.paste(im, ((i % 2) * W, 70 + (i // 2) * H))
    sh.save(HERE / 'checks' / 'GS4d_art_map.png')
    video_fit()


def video_fit():
    """Straight-on scale drawings of both boards: black screen, panels, video rectangle, dimensions."""
    f = ImageFont.truetype(FONT, 16); fs = ImageFont.truetype(FONT, 13)
    out = Image.new('RGB', (2000, 820), 'white'); d = ImageDraw.Draw(out)
    d.text((10, 10), 'How the game video fits each screen (scale drawings, straight on; from the GS4 screenshots: north 0.135 m '
           'per size unit, south 0.238 m across / 0.104 m up)', fill=(0, 0, 0), font=f)

    def board(ox, oy, s, total_w, h, screen_w, vid_w, vid_h, vid_dy, title, left, right):
        d.text((ox, oy - 26), title, fill=(0, 0, 0), font=f)
        W_, H_ = total_w * s, h * s
        d.rectangle([ox, oy, ox + W_, oy + H_], fill=(26, 36, 64), outline=(0, 0, 0))
        sx0 = ox + (total_w - screen_w) / 2 * s
        d.rectangle([sx0, oy, sx0 + screen_w * s, oy + H_], fill=(14, 16, 20))
        vx0 = ox + (total_w - vid_w) / 2 * s; vy0 = oy + ((h - vid_h) / 2 - vid_dy) * s
        d.rectangle([vx0, vy0, vx0 + vid_w * s, vy0 + vid_h * s], fill=(60, 200, 230), outline=(0, 90, 110))
        d.text((vx0 + 8, vy0 + 6), f'video {vid_w:.1f} x {vid_h:.2f} m', fill=(0, 40, 50), font=f)
        d.text((ox + 6, oy + 6), left, fill=(150, 220, 160), font=fs)
        tw = d.textlength(right, font=fs); d.text((ox + W_ - tw - 6, oy + 6), right, fill=(140, 190, 240), font=fs)
        mx, my = (screen_w - vid_w) / 2, (h - vid_h) / 2
        d.text((ox, oy + H_ + 8), f'board {total_w:.1f} x {h:.2f} m, black screen {screen_w:.1f} m wide. Margins round the video: '
               f'{mx:.2f} m each side, {my:.2f} m top and bottom.', fill=(0, 0, 0), font=fs)

    nb_len = P['nb_len']
    board(20, 80, 15.0, nb_len, P['nb_h'], P['nb_screen_w'], 237 * 0.135, 133 * 0.135, 0.0,
          'NORTH board (curved, drawn flat; the centre 33 m is straight)', 'north_board_left (40 m)', 'north_board_right (40 m)')
    board(20, 470, 15.0, P['sb_w'], P['sb_h'], P['sb_screen_w'], 103.4 * 0.238, 115.8 * 0.1036, 0.0,
          'SOUTH board', 'south_board_left (12 m)', 'south_board_right (12 m)')
    d.text((900, 500), 'Club scoreboards (west sideline): the north one shows the video inside the moved\n'
           "Federal Financial scoreboard's own video opening, scaled with the board (x0.2385), so it\n"
           "keeps that board's original fit. The south one shows the score digits only.", fill=(0, 0, 0), font=fs)
    d.text((900, 580), 'The video is a fixed 16:9-ish picture; making it wider stretches it. The panels either\n'
           'side carry your board art (or stay navy).', fill=(0, 0, 0), font=fs)
    out.save(HERE / 'checks' / 'GS4d_video_fit.png')


if __name__ == '__main__':
    main()
