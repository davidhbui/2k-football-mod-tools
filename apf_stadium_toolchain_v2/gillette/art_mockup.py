#!/usr/bin/env python3
"""Side-by-side: the user's photos vs the model with the cut art warped onto its planned surfaces (GS5 preview).

Flat-shaded model render (render_views) + perspective-warped art PNGs (banners, signs).  Not the game renderer.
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
from art_map import project          # noqa: E402

ART = Path('/sessions/affectionate-busy-carson/mnt/2k8Textures/gillette-art')
UP = Path('/sessions/affectionate-busy-carson/mnt/uploads')
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
P = GM.P


def coeffs(dst, src):
    """PIL PERSPECTIVE coefficients mapping output (dst) points to input (src) points."""
    A, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    return np.linalg.solve(np.array(A, float), np.array(b, float)).tolist()


def paste_warp(canvas, art, corners3, eye, at, fov):
    """corners3: world (top-left, top-right, bottom-right, bottom-left) as seen from the field."""
    W, H = canvas.size
    pts, z = project(corners3, eye, at, W, H, fov)
    if (z <= 0.5).any():
        return
    src = [(0, 0), (art.width, 0), (art.width, art.height), (0, art.height)]
    warped = art.transform((W, H), Image.PERSPECTIVE, coeffs([tuple(p) for p in pts], src), Image.BICUBIC)
    canvas.alpha_composite(warped)


def rect(cx, cy, z, w, h, facing):
    """Vertical rectangle in a z-plane; facing 'south' (seen from the field looking north) or 'north'."""
    l, r = (cx + w / 2, cx - w / 2) if facing == 'south' else (cx - w / 2, cx + w / 2)
    return [(l, cy + h / 2, z), (r, cy + h / 2, z), (r, cy - h / 2, z), (l, cy - h / 2, z)]


def mock(eye, at, fov, W, H):
    t, c = R.model_tris()
    ft, fc = R.field_tris()
    im = R.render(np.concatenate([ft, t]), np.concatenate([fc, R.shade(t, c)]), eye, at, W, H, fov).convert('RGBA')
    zs = -(P['wall_z'] + P['sb_off']); by0, by1 = P['beam_y']
    y1n = P['nb_y0'] + P['nb_h']; zt = P['wall_z'] + P['nb_off'] - 0.1
    look_south = at[2] < eye[2]
    if look_south:
        for b in GM.BANNERS:
            x, y, z = b['centre']
            paste_warp(im, Image.open(ART / f"banner_{b['index']}.png").convert('RGBA'),
                       rect(x, y, z + 0.02, b['w'], b['h'], 'north'), eye, at, fov)
        paste_warp(im, Image.open(ART / 'sign_stadium_white.png').convert('RGBA'),
                   rect(0, (by0 + by1) / 2, zs - 0.55, 12.5, 12.5 / 8.36, 'north'), eye, at, fov)
        paste_warp(im, Image.open(ART / 'sign_gillette.png').convert('RGBA'),
                   rect(0, by1 + 1.45, zs - 1.2, 10.0, 10.0 / 3.5, 'north'), eye, at, fov)
    else:
        paste_warp(im, Image.open(ART / 'sign_gillette.png').convert('RGBA'),
                   rect(8.6, y1n + 1.7, zt, 11.5, 11.5 / 3.5, 'south'), eye, at, fov)
        paste_warp(im, Image.open(ART / 'sign_stadium.png').convert('RGBA'),
                   rect(-10.6, y1n + 1.5, zt, 11.5, 11.5 / 4.65, 'south'), eye, at, fov)
    return im.convert('RGB')


def main():
    GM.build()
    pairs = [('d99a46c2-817f-43ff-989c-7f0e52750065-1792215871749_image.png', 'South sign + banners (your photo)',
              (-3, 21, -42), (0, 30.0, -80), 34),
             ('7a5a02d7-8ce7-404e-82ea-411a39419475-1792206171686_image.png', 'South end (your photo)',
              (8, 3, -25), (0, 24, -80), 58),
             ('36a2d7e4-6b10-4dd6-9aa4-d880e8611c4d-1792206111804_image.png', 'North end (your photo)',
              (0, 10, -25), (0, 30, 91), 56),
             ('2a004d07-28ac-4db5-adaa-0375b0e45841-1792206837508_image.png', 'North board (your photo)',
              (20, 30, 5), (0, 32, 91), 58)]
    Wc = 900
    rows = []
    f = ImageFont.truetype(FONT, 20)
    for fn, title, eye, at, fov in pairs:
        ph = Image.open(UP / fn).convert('RGB')
        Hc = int(Wc * ph.height / ph.width)
        ph = ph.resize((Wc, Hc), Image.LANCZOS)
        mk = mock(eye, at, fov, Wc, Hc)
        row = Image.new('RGB', (Wc * 2 + 30, Hc + 34), 'white')
        d = ImageDraw.Draw(row)
        d.text((6, 6), title, fill=(0, 0, 0), font=f); d.text((Wc + 36, 6), 'Model + your art (planned GS5 placement)', fill=(0, 0, 0), font=f)
        row.paste(ph, (0, 34)); row.paste(mk, (Wc + 30, 34))
        rows.append(row)
    out = Image.new('RGB', (rows[0].width, sum(r.height for r in rows) + 20 * len(rows)), 'white')
    y = 0
    for r in rows:
        out.paste(r, (0, y)); y += r.height + 20
    out.save(HERE / 'checks' / 'GS5_art_vs_photos.png')
    out.save(ART / 'COMPARE - art vs real stadium.png')


if __name__ == '__main__':
    main()
