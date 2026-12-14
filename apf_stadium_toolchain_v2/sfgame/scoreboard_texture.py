"""SF67 (user photo of the 1990s north-end board: "update the scoreboard to be like this, keep the dynamic Home and
Away stuff, remove Soldier Field and add banners and ads").  Our own painting of the whole board face in the layout
of that board: a red band across the top with an ad at each end, a black centre column with the clock at the top,
the black message matrix on the left, HOME | analogue clock | GUEST on the right, and a red ad band along the
bottom.  The ads are invented sponsors (no real brands or logos).

The face (28.2 x 14.2 m) is painted once in board space (u from the viewer's left, v from the top, metres) and cut
into 7 regions that go into Metro textures 19 (material 23, 512^2) and 21 (material 24, 256^2); the model puts one
quad per region on the board.  LAYOUT also gives the live digits' cells (u, v centre, scale k of Metro's quad)
so the dim dot cells painted behind them line up with the game's digits.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FW, FH = 28.2, 14.2                 # board face, m
PPM = 40                            # paint resolution, px per m
SANS_B = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
SERIF_B = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
SERIF_BI = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf'
INTER_BI = '/usr/share/fonts/opentype/inter/Inter-BlackItalic.otf'
INTER_B = '/usr/share/fonts/opentype/inter/Inter-Black.otf'

TOP_H, BOT_V = 4.3, 11.0            # red top band height; bottom band starts here
CU0, CU1 = 11.0, 17.2               # black centre column

# region name -> (board rect u0, v0, u1, v1 in m), (texture, px box x0, y0, x1, y1)
REGIONS = {
    'ad_left':   ((0.0, 0.0, CU0, TOP_H),    (19, (0, 0, 384, 144))),
    'ad_right':  ((CU1, 0.0, FW, TOP_H),     (19, (0, 144, 384, 288))),
    'scores':    ((CU1, TOP_H, FW, BOT_V),   (19, (0, 288, 384, 512))),
    'centre':    ((CU0, 0.0, CU1, BOT_V),    (19, (384, 0, 512, 512))),
    'matrix':    ((0.0, TOP_H, CU0, BOT_V),  (21, (0, 128, 256, 256))),
    'bottom_l':  ((0.0, BOT_V, FW / 2, FH),  (21, (0, 0, 256, 64))),
    'bottom_r':  ((FW / 2, BOT_V, FW, FH),   (21, (0, 64, 256, 128))),
}
TEX_SIZE = {19: 512, 21: 256}
GROUP = {19: 'sb_clock', 21: 'sb_homeaway'}

# Metro's digit quads (m): scores 2.4 x 2.4, small 1.35 x 1.35, clock 1.8 x 2.4
QUAD = {25: (2.4, 2.4), 26: (2.4, 2.4), 27: (2.4, 2.4), 28: (2.4, 2.4), 29: (1.35, 1.35), 30: (1.35, 1.35),
        31: (1.35, 1.35), 32: (1.35, 1.35), 33: (1.35, 1.35), 34: (1.35, 1.35), 35: (1.8, 2.4), 36: (1.8, 2.4),
        37: (1.8, 2.4), 21: (1.8, 2.4)}


def _layout():
    L = {}
    # clock row at the top of the centre column: QTR, then MM:SS (Metro's spacings scaled)
    kq, kc, vc = 0.9, 0.5, 1.55
    total = 1.35 * kq + 0.35 + (1.88 + 2.93 + 1.87) * kc + 1.8 * kc
    u = (CU0 + CU1) / 2 - total / 2
    L[34] = (u + 1.35 * kq / 2, vc, kq)
    u0 = u + 1.35 * kq + 0.35 + 1.8 * kc / 2
    for mat, du in ((35, 0.0), (36, 1.88), (37, 1.88 + 2.93), (21, 1.88 + 2.93 + 1.87)):
        L[mat] = (u0 + du * kc, vc, kc)
    # DOWN / TO GO / BALL ON rows below it
    uc = (CU0 + CU1) / 2
    ks = 1.0
    L[29] = (uc, 3.2 + 1.75, ks)
    L[30], L[31] = (uc - 0.69, 5.8 + 1.75, ks), (uc + 0.69, 5.8 + 1.75, ks)
    L[32], L[33] = (uc - 0.695, 8.4 + 1.75, ks), (uc + 0.695, 8.4 + 1.75, ks)
    # HOME | analogue clock | GUEST
    kh, vs = 0.74, 7.45
    for (t, o), uh in (((25, 26), CU1 + 2.2), ((27, 28), FW - 2.2)):
        L[t] = (uh - 2.55 * kh / 2, vs, kh)
        L[o] = (uh + 2.55 * kh / 2, vs, kh)
    return L


LAYOUT = _layout()
LABELS = [('QTR', LAYOUT[34][0], 2.55, 0.42), ('TIME', (LAYOUT[35][0] + LAYOUT[21][0]) / 2, 2.55, 0.42),
          ('DOWN', (CU0 + CU1) / 2, 3.75, 0.72), ('TO GO', (CU0 + CU1) / 2, 6.35, 0.72),
          ('BALL ON', (CU0 + CU1) / 2, 8.95, 0.72),
          ('HOME', CU1 + 2.2, 5.5, 0.9), ('GUEST', FW - 2.2, 5.5, 0.9)]
AMBER = (246, 178, 40)
RED = (196, 28, 34)
WHITE = (246, 244, 236)


def _P(u, v):
    return u * PPM, v * PPM


def _font(path, h_m):
    return ImageFont.truetype(path, max(6, int(h_m * PPM)))


def _fit(d, text, path, h_m, w_m):
    f = _font(path, h_m)
    while d.textlength(text, font=f) > w_m * PPM and h_m > 0.1:
        h_m *= 0.95
        f = _font(path, h_m)
    return f


def _dots(d, u0, v0, u1, v1, pitch, col, r_frac=0.36):
    r = pitch * PPM * r_frac
    for v in np.arange(v0 + pitch / 2, v1, pitch):
        for u in np.arange(u0 + pitch / 2, u1, pitch):
            x, y = _P(u, v)
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def _pinstripe(d, u0, v0, u1, v1, inset=0.18, w=0.07, col=WHITE):
    x0, y0 = _P(u0 + inset, v0 + inset)
    x1, y1 = _P(u1 - inset, v1 - inset)
    d.rectangle([x0, y0, x1, y1], outline=col, width=max(1, int(w * PPM)))


def _ad_lager(im, d, u0, v0, u1, v1):
    """left ad: red field, white double frame, 'LAKESHORE' in white serif, a ribbon with 'LAGER BEER'."""
    d.rectangle([*_P(u0, v0), *_P(u1, v1)], fill=RED)
    _pinstripe(d, u0, v0, u1, v1, 0.22, 0.10)
    _pinstripe(d, u0, v0, u1, v1, 0.42, 0.05)
    uc = (u0 + u1) / 2
    # small crest: a white star in a circle above the name
    cx, cy = _P(uc, v0 + 0.95)
    r = 0.36 * PPM
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=WHITE, width=int(0.06 * PPM))
    pts = []
    for i in range(10):
        a = -np.pi / 2 + i * np.pi / 5
        rr = r * (0.72 if i % 2 == 0 else 0.3)
        pts.append((cx + rr * np.cos(a), cy + rr * np.sin(a)))
    d.polygon(pts, fill=WHITE)
    for a, b in ((uc - 3.6, uc - 0.6), (uc + 0.6, uc + 3.6)):     # rules either side of the crest
        d.rectangle([*_P(a, v0 + 0.92), *_P(b, v0 + 0.98)], fill=WHITE)
    f = _fit(d, 'LAKESHORE', SERIF_B, 1.45, (u1 - u0) - 1.4)
    d.text(_P(uc, v0 + 2.15), 'LAKESHORE', font=f, fill=WHITE, anchor='mm')
    # ribbon
    ry0, ry1 = v0 + 3.0, v0 + 3.75
    w2 = 3.3
    d.polygon([_P(uc - w2, ry0), _P(uc + w2, ry0), _P(uc + w2 - 0.25, (ry0 + ry1) / 2), _P(uc + w2, ry1),
               _P(uc - w2, ry1), _P(uc - w2 + 0.25, (ry0 + ry1) / 2)], fill=WHITE)
    f2 = _fit(d, 'LAGER  BEER', SERIF_B, 0.5, 2 * w2 - 1.0)
    d.text(_P(uc, (ry0 + ry1) / 2 + 0.02), 'LAGER  BEER', font=f2, fill=RED, anchor='mm')


def _ad_cola(im, d, u0, v0, u1, v1):
    """right ad: white panel in a red frame, blue diagonal stripes on the left, 'Prairie' red italic, 'COLA' blue."""
    d.rectangle([*_P(u0, v0), *_P(u1, v1)], fill=RED)
    a0, b0, a1, b1 = u0 + 0.3, v0 + 0.3, u1 - 0.3, v1 - 0.3
    d.rectangle([*_P(a0, b0), *_P(a1, b1)], fill=WHITE)
    blue = (28, 62, 150)
    for k, w in ((0.0, 0.55), (0.75, 0.22)):        # stripes rising to the right
        d.polygon([_P(a0, b1 - 0.9 - k), _P(a0 + 4.2, b0 + 0.15 - k * 0.3), _P(a0 + 4.2, b0 + 0.15 + w - k * 0.3),
                   _P(a0, b1 - 0.9 - k + w)], fill=blue)
    d.rectangle([*_P(a0, b1 - 0.62), *_P(a1, b1 - 0.5)], fill=blue)
    f = _fit(d, 'Prairie', INTER_BI, 1.9, 6.0)
    d.text(_P(a0 + 6.3, b0 + 1.45), 'Prairie', font=f, fill=RED, anchor='mm')
    f2 = _fit(d, 'COLA', INTER_B, 0.85, 3.0)
    d.text(_P(a0 + 7.6, b0 + 2.85), 'COLA', font=f2, fill=blue, anchor='mm')


def _bottom(d):
    u0, v0, u1, v1 = 0.0, BOT_V, FW, FH
    d.rectangle([*_P(u0, v0), *_P(u1, v1)], fill=RED)
    _pinstripe(d, u0, v0, u1, v1, 0.22, 0.09)
    uc = FW / 2 - 0.8
    f = _fit(d, 'Midway', SERIF_BI, 1.85, 9.5)
    d.text(_P(uc - 0.4, (v0 + v1) / 2 + 0.05), 'Midway', font=f, fill=WHITE, anchor='rm')
    f2 = _fit(d, 'MOTOR OIL', SANS_B, 1.15, 7.5)
    d.text(_P(uc + 0.2, (v0 + v1) / 2 + 0.1), 'MOTOR OIL', font=f2, fill=WHITE, anchor='lm')
    # emblem box at the right: white square with a red oil drop
    ex0, ey0 = FW / 2 + 7.6, v0 + 0.65
    ex1, ey1 = ex0 + 1.9, v1 - 0.65
    d.rectangle([*_P(ex0, ey0), *_P(ex1, ey1)], fill=WHITE)
    cx, cy = (ex0 + ex1) / 2, (ey0 + ey1) / 2 + 0.18
    rr = 0.5
    d.ellipse([*_P(cx - rr, cy - rr), *_P(cx + rr, cy + rr)], fill=RED)
    d.polygon([_P(cx - rr * 0.92, cy - 0.15), _P(cx, cy - 1.0), _P(cx + rr * 0.92, cy - 0.15)], fill=RED)
    # small flourish at the left end
    d.text(_P(2.2, (v0 + v1) / 2), 'SINCE 1924', font=_font(SANS_B, 0.5), fill=WHITE, anchor='mm')


def _cell(d, u, v, k, w, h):
    """dim dot cell behind one live digit (5 x 7 dots), the size of the game's quad."""
    w, h = w * k, h * k
    d.rectangle([*_P(u - w / 2, v - h / 2), *_P(u + w / 2, v + h / 2)], fill=(14, 13, 11))
    nx, ny = 5, 7
    px, py = w * 0.86 / nx, h * 0.9 / ny
    r = min(px, py) * 0.34 * PPM
    for j in range(ny):
        for i in range(nx):
            x, y = _P(u - w * 0.43 + (i + 0.5) * px, v - h * 0.45 + (j + 0.5) * py)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(44, 40, 30))


def _analog_clock(d, u, v, R=0.9, hh=1, mm=38):
    x, y = _P(u, v); r = R * PPM
    d.ellipse([x - r * 1.08, y - r * 1.08, x + r * 1.08, y + r * 1.08], fill=(60, 60, 60))
    d.ellipse([x - r, y - r, x + r, y + r], fill=(236, 234, 226))
    for i in range(12):
        a = i * np.pi / 6
        r0 = r * (0.78 if i % 3 else 0.7)
        d.line([(x + r0 * np.sin(a), y - r0 * np.cos(a)), (x + r * 0.92 * np.sin(a), y - r * 0.92 * np.cos(a))],
               fill=(20, 20, 20), width=max(1, int(0.07 * PPM)))
    am = mm / 60 * 2 * np.pi; ah = (hh % 12 + mm / 60) / 12 * 2 * np.pi
    d.line([(x, y), (x + r * 0.5 * np.sin(ah), y - r * 0.5 * np.cos(ah))], fill=(10, 10, 10), width=int(0.12 * PPM))
    d.line([(x, y), (x + r * 0.8 * np.sin(am), y - r * 0.8 * np.cos(am))], fill=(10, 10, 10), width=int(0.08 * PPM))
    d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(200, 30, 30))


def board():
    """the whole face, RGB, (FW*PPM) x (FH*PPM)."""
    W, H = int(FW * PPM), int(FH * PPM)
    im = Image.new('RGB', (W, H), (8, 8, 8))
    d = ImageDraw.Draw(im)
    # black panels with faint matrix dots
    d.rectangle([*_P(0, TOP_H), *_P(FW, BOT_V)], fill=(8, 8, 8))
    _dots(d, 0.35, TOP_H + 0.3, CU0 - 0.2, BOT_V - 0.3, 0.26, (30, 26, 20))
    d.rectangle([*_P(CU0, 0), *_P(CU1, BOT_V)], fill=(6, 6, 6))
    d.rectangle([*_P(CU0, 2.95), *_P(CU1, 3.0)], fill=(54, 50, 44))
    for (a, b) in ((CU0, CU0 + 0.06), (CU1 - 0.06, CU1)):              # thin dividers
        d.rectangle([*_P(a, 0), *_P(b, BOT_V)], fill=(40, 38, 34))
    for a, b in ((0, CU0), (CU1, FW)):
        d.rectangle([*_P(a, TOP_H), *_P(b, TOP_H + 0.06)], fill=(40, 38, 34))
    _ad_lager(im, d, 0.0, 0.0, CU0, TOP_H)
    _ad_cola(im, d, CU1, 0.0, FW, TOP_H)
    _bottom(d)
    for mat, (u, v, k) in LAYOUT.items():
        _cell(d, u, v, k, *QUAD[mat])
    # colon between minutes and seconds
    uc = (LAYOUT[36][0] + LAYOUT[37][0]) / 2
    for dv in (-0.25, 0.25):
        x, y = _P(uc, LAYOUT[36][1] + dv); r = 0.07 * PPM
        d.ellipse([x - r, y - r, x + r, y + r], fill=AMBER)
    for text, u, v, h in LABELS:
        d.text(_P(u, v), text, font=_font(SANS_B, h), fill=AMBER, anchor='mm')
    for uh in (CU1 + 2.2, FW - 2.2):                                       # underline the score cells
        d.rectangle([*_P(uh - 1.75, 8.85), *_P(uh + 1.75, 8.92)], fill=AMBER)
    _analog_clock(d, (CU1 + 2.2 + FW - 2.2) / 2, 7.45)
    return im.filter(ImageFilter.GaussianBlur(0.6))


def textures(face=None):
    """{19: RGBA 512^2, 21: RGBA 256^2} with every region resampled from the face."""
    face = face or board()
    out = {t: Image.new('RGB', (s, s), (8, 8, 8)) for t, s in TEX_SIZE.items()}
    for name, ((u0, v0, u1, v1), (t, (x0, y0, x1, y1))) in REGIONS.items():
        crop = face.crop((int(round(u0 * PPM)), int(round(v0 * PPM)), int(round(u1 * PPM)), int(round(v1 * PPM))))
        out[t].paste(crop.resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
    return {t: im.convert('RGBA') for t, im in out.items()}


def uv(name):
    """region UVs inset by one texel: u0, u1, v0, v1."""
    _, (t, (x0, y0, x1, y1)) = REGIONS[name]
    s = TEX_SIZE[t]
    return (x0 + 1) / s, (x1 - 1) / s, (y0 + 1) / s, (y1 - 1) / s


if __name__ == '__main__':
    o = '/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/'
    f = board(); f.save(o + 'sb_face.png')
    for t, im in textures(f).items():
        im.save(o + f'sb_tex{t}.png')
    print(LAYOUT)
