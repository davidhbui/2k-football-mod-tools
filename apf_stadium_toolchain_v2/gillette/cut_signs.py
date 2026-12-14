#!/usr/bin/env python3
"""Cut the user's Gillette Stadium lockup (navy on white) into the sign art (GS5).

  sign_gillette.png        "Gillette", navy with a white outline (the real south and north signs)
  sign_stadium.png         "STADIUM", navy with a white outline (north board top)
  sign_stadium_white.png   "STADIUM", white letters (the south beam face, photo 4)
  glass_building.png       the whole lockup (lighthouse badge + words), 2048 x 512, transparent

Alpha comes from darkness against the white background (anti-aliased edges kept); colour is set flat, so no white
fringe.  The white outline is a dilation of the alpha.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
SRC = HERE / 'data' / 'art_src' / 'gillette_lockup_user.png'
WORDS = {'gillette': (614, 249, 1576, 484), 'stadium': (713, 520, 1471, 653)}
PAD = 0.06                     # transparent margin round each word (fraction of its height)


def alpha_of(rgb):
    a = np.asarray(rgb.convert('RGB')).astype(float)
    lum = a.mean(2)
    navy = np.median(a[lum < 60], axis=0)
    t = (255.0 - lum) / (255.0 - navy.mean())
    return np.clip(t, 0, 1), navy


def word(box, fill, outline_frac, height):
    src = Image.open(SRC).convert('RGB')
    im = Image.new('RGB', (src.width + 200, src.height + 200), (255, 255, 255)); im.paste(src, (100, 100))
    x0, y0, x1, y1 = (v + 100 for v in box)          # white margin: crops may run past the source edge
    h = y1 - y0; p = int(round(h * PAD)) + int(round(h * outline_frac)) + 2
    crop = im.crop((x0 - p, y0 - p, x1 + p, y1 + p))
    al, navy = alpha_of(crop)
    W, H = crop.size
    s = height / H
    size = (int(round(W * s)), height)
    A = Image.fromarray((al * 255).astype(np.uint8)).resize(size, Image.LANCZOS)
    col = navy if fill == 'navy' else np.array([255.0, 255.0, 255.0])
    out = Image.new('RGBA', size, (0, 0, 0, 0))
    if outline_frac:
        r = max(1, int(round(h * outline_frac * s)))
        O = A
        for _ in range(r):                                   # round-ish dilation, r px
            O = O.filter(ImageFilter.MaxFilter(3))
        O = O.filter(ImageFilter.GaussianBlur(0.6))
        out.paste(Image.new('RGBA', size, (255, 255, 255, 255)), (0, 0), O)
    layer = Image.new('RGBA', size, tuple(int(c) for c in col) + (255,))
    out.alpha_composite(Image.composite(layer, Image.new('RGBA', size, (0, 0, 0, 0)), A))
    return out


def lockup(width=2048, height=512):
    im = Image.open(SRC).convert('RGB')
    a = np.asarray(im).astype(int)
    # background = white connected to the border (keeps the white inside the lighthouse badge)
    from collections import deque
    Hh, Ww = a.shape[:2]
    white = a.min(2) > 235
    bg = np.zeros_like(white)
    dq = deque([(0, 0), (0, Ww - 1), (Hh - 1, 0), (Hh - 1, Ww - 1)])
    for y, x in dq:
        bg[y, x] = True
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < Hh and 0 <= xx < Ww and not bg[yy, xx] and white[yy, xx]:
                bg[yy, xx] = True; dq.append((yy, xx))
    al, navy = alpha_of(im)
    alpha = np.where(bg, 0.0, 1.0)
    # soften: on the outer edge use the darkness alpha
    edge = np.asarray(Image.fromarray((~bg).astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3))) == 0
    alpha = np.where(edge & ~bg, al, alpha)
    rgba = np.dstack([a, (alpha * 255).astype(int)]).astype(np.uint8)
    full = Image.fromarray(rgba, 'RGBA').crop((25 - 8, 170 - 8, 1576 + 8, 700 + 8))
    s = min((width - 64) / full.width, (height - 32) / full.height)
    full = full.resize((int(full.width * s), int(full.height * s)), Image.LANCZOS)
    out = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    out.alpha_composite(full, ((width - full.width) // 2, (height - full.height) // 2))
    return out


def spaced(img, gap_frac=0.55, colour=(228, 232, 232)):
    """GS5 (user photo 12): the south beam's STADIUM is the same italic letters, widely spaced and pale grey-white.
    Split the word into letters (connected components of the alpha) and re-lay them with gap = gap_frac x the mean
    letter width."""
    from scipy import ndimage
    A = np.asarray(img)[..., 3].astype(float) / 255
    lab, n = ndimage.label(A > 0.5)
    boxes = sorted([(sl, k + 1) for k, sl in enumerate(ndimage.find_objects(lab)) if sl is not None],
                   key=lambda t: t[0][1].start)
    H = img.height
    letters = []
    for sl, k in boxes:
        x0, x1 = sl[1].start, sl[1].stop
        if x1 - x0 < 5 or (sl[0].stop - sl[0].start) < H * 0.3:
            continue
        m = (lab[:, x0:x1] == k).astype(float)                            # this letter only (no neighbour overlap)
        others = (lab[:, x0:x1] > 0) & (lab[:, x0:x1] != k)
        soft = np.clip(A[:, x0:x1] * ndimage.binary_dilation(m, iterations=3) * ~ndimage.binary_dilation(others, iterations=1), 0, 1)
        letters.append(soft)
    gap = int(round(np.mean([L.shape[1] for L in letters]) * gap_frac))
    pad = int(H * 0.06)
    W = sum(L.shape[1] for L in letters) + gap * (len(letters) - 1) + 2 * pad
    out = np.zeros((H, W)); x = pad
    for L in letters:
        out[:, x:x + L.shape[1]] = np.maximum(out[:, x:x + L.shape[1]], L); x += L.shape[1] + gap
    rgba = np.dstack([np.full((H, W), c) for c in colour] + [out * 255]).astype(np.uint8)
    return Image.fromarray(rgba, 'RGBA')


BANNER_NAVY_FROM = np.array([18.0, 56.0, 99.0])     # the art's navy
BANNER_NAVY_TO = np.array([22.0, 36.0, 74.0])       # GS5 (user): a bit darker, closer to the real banners (photo 12)


def banners(dst: Path, src=HERE / 'data' / 'art_src' / 'banners_strip_user.png'):
    """Cut the user's six-banner strip (navy outer edges) and darken the navy, keeping logos/lettering untouched."""
    im = Image.open(src).convert('RGB')
    xs = [(2, 240), (252, 491), (503, 742), (754, 993), (1005, 1244), (1256, 1497)]
    for i, (x0, x1) in enumerate(xs, 1):
        a = np.asarray(im.crop((x0, 9, x1, 490))).astype(float)
        d = np.linalg.norm(a - BANNER_NAVY_FROM, axis=2)
        w = np.clip(1.0 - d / 70.0, 0, 1)[..., None]          # full shift on navy, fading out on anti-aliased edges
        a = a + w * (BANNER_NAVY_TO - BANNER_NAVY_FROM)
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((400, 808), Image.LANCZOS).save(dst / f'banner_{i}.png')


def main(dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    word(WORDS['gillette'], 'navy', 0.05, 512).save(dst / 'sign_gillette.png')
    word(WORDS['stadium'], 'navy', 0.07, 400).save(dst / 'sign_stadium.png')
    spaced(word(WORDS['stadium'], 'white', 0.0, 400)).save(dst / 'sign_stadium_white.png')
    banners(dst)
    lockup().save(dst / 'glass_building.png')
    for n in ('sign_gillette', 'sign_stadium', 'sign_stadium_white', 'glass_building'):
        print(n, Image.open(dst / f'{n}.png').size)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
