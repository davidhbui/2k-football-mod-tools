#!/usr/bin/env python3
"""GS5: the user's stadium art packed into free Federal Financial textures, plus the strip layout the model uses.

Free slots (only users are materials we fill; see Gillette-Stadium-2026.md):
    tex 80  1024^2 DXT1  mat 62 (8e4bbb1c, opaque food-court sign atlas)  -> banners 1-6, 3 x 2 grid
    tex 35   512^2 DXT5  mat 36 (139c83a5, alpha-cut statue; normal 36, 8-bit 37) -> "Gillette" (2 strips)
    tex 38   512^2 DXT5  mat 37 (139c83a5; normal 39, 8-bit 40) -> "STADIUM" navy (2 strips) + white spaced (3)
    tex 34   512^2 DXT5  mat 35 (8e4bbb1c, alpha-cut window)        -> glass_building lockup (2 strips)

A word is cut into vertical strips (equal widths of the source); each strip is stored in its own atlas rectangle
(resampled, so a strip may be stored squashed) and drawn on its own quad, side by side.  UV v = 0 is the top row.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ART = Path('/sessions/affectionate-busy-carson/mnt/2k8Textures/gillette-art')
GAP = 6                       # px between atlas rectangles (mip bleed guard)

# piece -> (texture, source file, number of strips, atlas rows (y0, y1) per strip, width)
SIZE = {19: (1024, 1024), 80: (1024, 1024), 35: (512, 512), 38: (512, 512), 34: (512, 512), 93: (512, 512), 52: (512, 256)}


def _rows(y0, y1, n, gap=GAP):
    h = (y1 - y0 - gap * (n + 1)) / n
    return [(int(round(y0 + gap + k * (h + gap))), int(round(y0 + gap + k * (h + gap) + h))) for k in range(n)]


PIECES = {
    'gillette': dict(tex=35, file='sign_gillette.png', rows=_rows(0, 256, 2)),
    'gillette_blue': dict(tex=35, file='sign_gillette_blue.png', rows=_rows(256, 512, 2)),   # GS10: north board (photo 31)
    'stadium': dict(tex=38, file='sign_stadium_blue.png', rows=_rows(0, 248, 2)),           # GS10: royal blue (north board)
    'stadium_white': dict(tex=38, file='sign_stadium_white.png', rows=_rows(248, 512, 3)),
    # GS9: cut from the user's night photo of the north end (photo_north_night.png)
    'north_ads': dict(tex=93, file='north_ad_strip.png', rows=_rows(0, 512, 4)),
    'toyota': dict(tex=52, file='bridge_toyota.png', rows=_rows(0, 256, 2)),
    # GS48: cut from the user's Encore close-up (photo_encore_closeup.png) -- name band + its screen ad (tex 34)
    'encore_name': dict(tex=34, file='encore_band.png', rows=_rows(0, 300, 1)),   # GS51: sign + its grey band
    'encore_ad': dict(tex=34, file='encore_screen_ad.png', rows=_rows(300, 512, 1)),
}
ENCORE_TERRACE_FIX = []
ENCORE_PAD = (0.03, 0.09)    # GS51: plain-grey fraction of the encore_band strip left / right of the sign


def encore_band():
    """GS51: the Encore sign (cut from the user's photo) on its own grey, padded left / right / top / bottom with the
    sign's border colour so the art can cover the whole name band (one surface, as the user asked)."""
    src = Image.open(ART / 'encore_name.png').convert('RGB')
    a = np.asarray(src, float)
    border = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    bg = tuple(int(v) for v in np.median(border, 0))
    W, H = 2000, 520
    out = Image.new('RGB', (W, H), bg)
    sw = int(W * (1 - ENCORE_PAD[0] - ENCORE_PAD[1])); sh = int(H * 3.2 / 4.6)
    # GS54 (user: just the letters on the building, no plaque): keep only the bright letters (and the divider),
    # as silver on one flat band grey -- the photo's panel edges, shading and the cable across it drop out
    sig = np.asarray(src.resize((sw, sh), Image.LANCZOS), float)
    lum = sig @ [0.299, 0.587, 0.114]
    from scipy import ndimage
    local = ndimage.median_filter(lum, size=(31, 31))
    m = np.clip((lum - local - 14.0) / 22.0, 0, 1)
    eh, ew = int(sh * 0.07), int(sw * 0.015)
    m[:eh] = 0; m[-eh:] = 0; m[:, :ew] = 0; m[:, -ew:] = 0     # photo panel edges
    m = ndimage.gaussian_filter(m, 0.6)
    # GS54b: the user's clean Encore / BOSTON HARBOR logo replaces the photo's left half (divider + TERRACE stay
    # from the photo); the (R) mark is dropped -- the building has bare letters
    lg = HERE / 'data' / 'art_src' / 'encore_logo_user.png'
    if lg.is_file():
        L = Image.open(lg).convert('RGBA')
        la = np.asarray(L, float)
        ink = (1 - (la[..., :3] @ [0.299, 0.587, 0.114]) / 255.0) * (la[..., 3] / 255.0)
        ink[int(0.31 * ink.shape[0]):int(0.42 * ink.shape[0]), int(0.79 * ink.shape[1]):int(0.83 * ink.shape[1])] = 0   # (R)
        xs = int(0.575 * sw)
        m[:, :xs] = 0; m[:, int(0.597 * sw):int(0.62 * sw)] = 0          # one divider line (the other was the panel edge)
        th = int(sh * 0.80); tw = int(th * ink.shape[1] / ink.shape[0])
        tw = min(tw, int(0.50 * sw)); th = int(tw * ink.shape[0] / ink.shape[1])
        inkr = np.asarray(Image.fromarray((ink * 255).astype(np.uint8)).resize((tw, th), Image.LANCZOS), float) / 255
        x0 = int(0.03 * sw); y0 = int((sh - th) * 0.55)
        m[y0:y0 + th, x0:x0 + tw] = np.maximum(m[y0:y0 + th, x0:x0 + tw], inkr)
    # GS55 (user: TERRACE is skewed against the Encore wording): level the TERRACE letters (photo perspective)
    x1 = int(0.62 * sw)
    reg = m[:, x1:].copy()
    ys, xs_ = np.nonzero(reg > 0.5)
    if len(xs_) > 50:
        A = np.c_[xs_, np.ones(len(xs_))]
        slope = np.linalg.lstsq(A, ys, rcond=None)[0][0]
        ang = np.degrees(np.arctan(slope))
        cy, cx = ys.mean(), xs_.mean()
        R_ = Image.fromarray((reg * 255).astype(np.uint8)).rotate(ang, resample=Image.BICUBIC, center=(cx, cy))
        reg = np.asarray(R_, float) / 255
        # sit TERRACE on the same centre line as the Encore script
        ys2 = np.nonzero(reg > 0.5)[0]
        enc = np.nonzero(m[:, :x1] > 0.5)[0]
        if len(ys2) and len(enc):
            target = int(np.percentile(enc, 30))
            reg = np.roll(reg, target - int(np.median(ys2)), axis=0)
        m[:, x1:] = reg
        ENCORE_TERRACE_FIX[:] = [round(float(ang), 2)]
    # GS55: divider + TERRACE closer to the Encore swash, as on the building
    sh_ = int(0.07 * sw); xr = int(0.575 * sw)
    right = m[:, xr:].copy(); m[:, xr:] = 0
    m[:, xr - sh_:sw - sh_] = np.maximum(m[:, xr - sh_:sw - sh_], right)
    letters = np.dstack([m] * 3)
    silver = np.array([226, 229, 233], float)
    patch = np.asarray(out.crop((0, 0, sw, sh)), float) * (1 - letters) + silver * letters
    out.paste(Image.fromarray(patch.clip(0, 255).astype(np.uint8)), (int(W * ENCORE_PAD[0]), int((H - sh) * 0.62)))
    out.save(ART / 'encore_band.png')
    return bg


BANNER_CELLS = [((i % 3) * 341, (i // 3) * 512, (i % 3) * 341 + 341, (i // 3) * 512 + 512) for i in range(6)]


def strips(piece):
    """[(s0, s1, (u0, v0, u1, v1))]: source-width fractions and the atlas UV rectangle of each strip."""
    pc = PIECES[piece]; SW, SH = SIZE[pc['tex']]; n = len(pc['rows'])
    out = []
    for k, (y0, y1) in enumerate(pc['rows']):
        out.append((k / n, (k + 1) / n, (GAP / SW, y0 / SH, (SW - GAP) / SW, y1 / SH)))
    return out


def banner_uv(i):
    x0, y0, x1, y1 = BANNER_CELLS[i - 1]
    return (x0 + 2) / 1024, (y0 + 2) / 1024, (x1 - 2) / 1024, (y1 - 2) / 1024


def aspect(piece):
    im = Image.open(ART / PIECES[piece]['file'])
    return im.width / im.height


def atlases():
    """{tex: RGBA image} for the four slots."""
    encore_band()
    out = {}
    A = Image.new('RGBA', (1024, 1024), (22, 36, 74, 255))
    for i in range(1, 7):
        x0, y0, x1, y1 = BANNER_CELLS[i - 1]
        A.paste(Image.open(ART / f'banner_{i}.png').convert('RGBA').resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
    out[80] = A
    out.update(led_atlas())                                   # GS8
    out.update(wall_atlas())                                  # GS9
    out[19] = board_atlas()                                   # GS10
    for piece, pc in PIECES.items():
        t = pc['tex']; SW, SH = SIZE[t]
        if t not in out:
            out[t] = Image.new('RGBA', (SW, SH), (0, 0, 0, 0) if t in (35, 38) else (0, 0, 0, 255))
        src = Image.open(ART / pc['file']).convert('RGBA')
        n = len(pc['rows'])
        for k, (y0, y1) in enumerate(pc['rows']):
            a, b = int(round(src.width * k / n)), int(round(src.width * (k + 1) / n))
            strip = src.crop((a, 0, b, src.height)).resize((SW - 2 * GAP, y1 - y0), Image.LANCZOS)
            out[t].alpha_composite(strip, (GAP, y0))
    # transparent texels keep the letter colour (no dark fringe when filtered / mipped)
    for t in (35, 38):
        a = np.asarray(out[t]).astype(float)
        al = a[..., 3:] / 255
        if al.sum() > 0:
            from scipy import ndimage
            solid = al[..., 0] > 0.5
            idx = ndimage.distance_transform_edt(~solid, return_distances=False, return_indices=True)
            fill = a[idx[0], idx[1], :3]
            rgb = np.where(al > 0.5, a[..., :3], fill)
            out[t] = Image.fromarray(np.dstack([rgb, a[..., 3]]).clip(0, 255).astype(np.uint8), 'RGBA')
    # GS45 (user: hole behind STADIUM on the south beam): the white STADIUM strips are baked opaque onto the
    # charcoal beam colour, so no transparent texel can show the sky through the sign quad
    y0_ = PIECES['stadium_white']['rows'][0][0] - GAP
    reg = out[38].crop((0, y0_, 512, 512)).convert('RGBA')
    bg = Image.new('RGBA', reg.size, (30, 32, 38, 255)); bg.alpha_composite(reg)
    out[38].paste(bg, (0, y0_))
    return out


def sign_quads(part, piece, centre, width, z, facing):
    """Emit one quad per strip for `piece`, `width` metres wide (height from the art's aspect), in the plane z.
    facing 'south': seen from the field looking north (left = +x); 'north': seen looking south (left = -x)."""
    h = width / aspect(piece)
    cx, cy = centre
    sgn = 1 if facing == 'south' else -1                  # +1: left edge at +x
    n = np.array([0, 0, -1.0]) if facing == 'south' else np.array([0, 0, 1.0])
    left = cx + sgn * width / 2
    for s0, s1, (u0, v0, u1, v1) in strips(piece):
        xa, xb = left - sgn * width * s0, left - sgn * width * s1
        part.quad((xa, cy + h / 2, z), (xb, cy + h / 2, z), (xb, cy - h / 2, z), (xa, cy - h / 2, z), n=n,
                  uv=((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
    return h


def sign_along(part, piece, line, y0, y1, centre_xz=(0.0, 0.0)):
    """GS48: lay `piece` along a (curved) polyline `line` (3-D points, left-to-right as seen from the field), from
    height y0 to y1.  One shared-vertex grid per atlas strip, u continuous along the arc length, so the sign follows
    the surface instead of being a flat plane the curve can hide.  Faces toward centre_xz."""
    pts = [np.asarray(q, float) for q in line]
    cum = np.concatenate([[0.0], np.cumsum([np.linalg.norm(pts[i + 1] - pts[i]) for i in range(len(pts) - 1)])])
    L = cum[-1]

    def at(s):
        j = min(max(int(np.searchsorted(cum, s) - 1), 0), len(pts) - 2)
        f = (s - cum[j]) / max(cum[j + 1] - cum[j], 1e-9)
        return pts[j] + (pts[j + 1] - pts[j]) * f
    c = np.array([centre_xz[0], 0, centre_xz[1]])
    for s0, s1, (u0, v0, u1, v1) in strips(piece):
        a, b = s0 * L, s1 * L
        ss = [a] + [x for x in cum if a + 1e-3 < x < b - 1e-3] + [b]
        P = [at(x) for x in ss]
        U = [u0 + (u1 - u0) * (x - a) / (b - a) for x in ss]
        top = [(q[0], y1, q[2]) for q in P]; bot = [(q[0], y0, q[2]) for q in P]
        uvs = [[(u, v0) for u in U], [(u, v1) for u in U]]

        def nrm(i, j, P=P):
            t = P[j + 1] - P[j]; nn = np.array([t[2], 0, -t[0]])
            mid = (P[j] + P[j + 1]) / 2
            return nn if nn @ (c - mid) > 0 else -nn
        part.grid([top, bot], nrm, uvs)


# ---- GS8: LED ribbon boards (our own procedural team-colour graphics; no logos) --------------------------------
NAVY, RED, WHITE, SILVER = (12, 34, 72), (198, 12, 48), (255, 255, 255), (176, 183, 188)
LED_FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf'
WALL_FONT = str(HERE / 'data' / 'fonts' / 'Jersey M54.ttf')   # GS146 (user's font); was Lato-BlackItalic
WALL_SLANT = 0.30
WALL_BOLD = 0.018   # GS147 (user: a bit bolder): outline stroke, fraction of the font size   # GS146: ~17 deg faux italic (the font has no italic)


def _star(d, cx, cy, r, fill):
    import math
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.42
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def led_design(k, W=1024, H=128):
    """One wrap-around tile (8:1) per design.  0: NEW ENGLAND on navy; 1: PATRIOTS on red with stars;
    2: GILLETTE STADIUM on navy with red/white end bars; 3: red-white-blue stripes with a star field."""
    from PIL import ImageDraw, ImageFont
    im = Image.new('RGB', (W, H), NAVY); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(LED_FONT, int(H * 0.62))
    def text(t, col, cx):
        w = d.textlength(t, font=f); d.text((cx - w / 2, H * 0.14), t, fill=col, font=f)
    def block(x0, x1, bg, t, col, fr=0.55):
        d.rectangle([x0, 0, x1, H], fill=bg)
        sz = int(H * fr)
        while ImageFont.truetype(LED_FONT, sz).getlength(t) > (x1 - x0) * 0.86:
            sz -= 2
        ff = ImageFont.truetype(LED_FONT, sz); w = d.textlength(t, font=ff)
        d.text(((x0 + x1) / 2 - w / 2, H / 2 - sz * 0.62), t, fill=col, font=ff)
    LG = ART / 'logos'

    def ink(name, crop=None):
        """GS73: the user's logo file -> (ink alpha 0..1, own RGB), trimmed to its ink."""
        L = Image.open(LG / f'{name}.png').convert('RGBA')
        if crop:
            L = L.crop(crop)
        a = np.asarray(L, float)
        al = a[..., 3] / 255.0 * np.clip((255.0 - a[..., :3].min(-1)) / 160.0, 0, 1)
        ys, xs = np.nonzero(al > 0.5)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        return al[y0:y1, x0:x1], a[y0:y1, x0:x1, :3]

    def logo(x0, x1, bg, name, col=WHITE, fr=0.7, crop=None, own=False):
        """block filled with bg; the logo centred at fr of the height (or fit to 88 % of the width), in col
        (own=True keeps the logo's own colours)."""
        d.rectangle([x0, 0, x1, H], fill=bg)
        al, rgb = ink(name, crop)
        h_, w_ = al.shape
        s_ = min(H * fr / h_, (x1 - x0) * 0.88 / w_)
        tw, th = max(1, int(w_ * s_)), max(1, int(h_ * s_))
        if own:                                     # badge logo (oval): keep everything inside its ellipse
            from PIL import ImageDraw as _D
            A = Image.new('L', (w_, h_), 0); _D.Draw(A).ellipse([0, 0, w_ - 1, h_ - 1], fill=255)
            A = A.resize((tw, th), Image.LANCZOS)
        else:
            A = Image.fromarray((al * 255).astype(np.uint8)).resize((tw, th), Image.LANCZOS)
        C = Image.fromarray(rgb.astype(np.uint8)).resize((tw, th), Image.LANCZOS) if own else Image.new('RGB', (tw, th), col)
        im.paste(C, (int((x0 + x1 - tw) / 2), int((H - th) / 2)), A)

    def words(x0, x1, t, col=WHITE, fr=0.42, font=LED_FONT):
        sz = int(H * fr)
        while ImageFont.truetype(font, sz).getlength(t) > (x1 - x0) * 0.95:
            sz -= 2
        ff = ImageFont.truetype(font, sz); w = d.textlength(t, font=ff)
        d.text(((x0 + x1) / 2 - w / 2, H / 2 - sz * 0.62), t, fill=col, font=ff)

    # GS74 (user: match the ribbon pattern in the stadium photos)
    # GS101 (user: logos less high frequency, match the photos): one big mark per half tile, plain fields
    serif = '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
    if k == 0:                                     # suites / lower-bowl ribbons: GEICO | BUD LIGHT
        logo(0, W / 2, (16, 72, 160), 'geico', WHITE, 0.55)
        logo(W / 2, W, (10, 70, 175), 'budlight', WHITE, 0.5, crop=(45, 330, 725, 440))
    elif k == 1:                                   # club fronts: navy, oval + LEGAL SEA FOODS + small team logo
        d.rectangle([0, 0, W, H], fill=(16, 34, 84))
        logo(W * 0.03, W * 0.13, (16, 34, 84), 'legalseafoods', WHITE, 0.62, crop=(0, 0, 450, 576), own=True)
        words(W * 0.14, W * 0.66, 'LEGAL SEA FOODS', WHITE, 0.44, serif)
        lg = logo_rgba(int(H * 0.55))
        im.paste(lg.convert('RGB'), (int(W * 0.82 - lg.width / 2), int((H - lg.height) / 2)), lg)
    elif k == 2:                                   # upper-deck front: the green Gillette razor ribbon (sideline photo)
        d.rectangle([0, 0, W, H], fill=(0, 150, 72))
        words(0, W * 0.2, 'GET YOUR', WHITE, 0.4)
        logo(W * 0.2, W * 0.42, (0, 150, 72), 'gillette', WHITE, 0.62)
        words(W * 0.42, W * 0.98, 'RAZOR AT GILLETTE.COM/NFL', WHITE, 0.4)
    elif k == 3:                                   # Field Lounge fascia: white Optum on red (photo), twice per tile
        for x0 in (0, W / 2):
            logo(x0, x0 + W / 2, (205, 32, 38), 'optum', WHITE, 0.55)
    else:
        sw = H / 7
        for i in range(7):
            d.rectangle([W * 0.3, i * sw, W, (i + 1) * sw], fill=RED if i % 2 == 0 else WHITE)
        d.rectangle([0, 0, W * 0.3, H], fill=NAVY)
        for r in range(3):
            for c in range(6):
                _star(d, W * 0.03 + c * W * 0.045 + (r % 2) * W * 0.022, H * (0.2 + 0.3 * r), H * 0.1, WHITE)
    return im


def led_atlas():
    """tex 64 (256x128, mat 53) and tex 116 (256x256, mat 87): the 4 designs stacked in quarter-height strips, so the
    same UVs (v = k/4 .. (k+1)/4) address the same design in either texture."""
    out = {}
    for t, (W, H) in ((64, (256, 128)), (116, (256, 256))):
        A = Image.new('RGBA', (W, H))
        h = H // 4
        for k in range(4):
            A.paste(led_design(k).resize((W, h), Image.LANCZOS).convert('RGBA'), (0, k * h))
        out[t] = A
    return out


# ---- GS9: field-wall wraps (our own procedural, photos 23/24: navy pads, red/white/navy bars, team words) -----------
WALL_STRIPS = 2


def crest_rgba(h):
    """The user's Patriots crest (their game mask, data/art_src/user_patriots_crest_mask.png) in real colours:
    blue = navy, red = red, green = white; alpha kept.  Returned at height h."""
    m = np.asarray(Image.open(HERE / 'data' / 'art_src' / 'user_patriots_crest_mask.png').convert('RGBA')).astype(float)
    r, g, b, a = (m[..., i] / 255 for i in range(4))
    a = a * np.clip((np.maximum(np.maximum(r, g), b) - 0.08) / 0.3, 0, 1)    # black background -> transparent
    tot = np.maximum(r + g + b, 1e-6)
    r, g, b = (np.clip((c / tot - 0.4) / 0.2, 0, 1) for c in (r, g, b))      # region weights (sharper)
    tot = np.maximum(r + g + b, 1e-6)
    col = (np.array(NAVY) * (b / tot)[..., None] + np.array(RED) * (r / tot)[..., None] + np.array(WHITE) * (g / tot)[..., None])
    im = Image.fromarray(np.dstack([col, a * 255]).clip(0, 255).astype(np.uint8), 'RGBA')
    im = im.crop(im.getbbox())
    return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)


def logo_rgba(h):
    """GS13: the user's Patriots logo PNG (data/art_src/patriots_logo_user.png, transparent background), height h."""
    im = Image.open(HERE / 'data' / 'art_src' / 'patriots_logo_user.png').convert('RGBA')
    im = im.crop(im.getbbox())
    return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)


def wall_design(k, W=4114, H=240):
    """GS32 (patriots.com virtual venue): navy pads; slanted red/white stripe blocks; PATRIOTS; the logo on a star
    field; FOREVER NEW ENGLAND.  One tile = 24 m of a 1.4 m wall (17:1)."""
    from PIL import ImageDraw, ImageFont
    im = Image.new('RGBA', (W, H), (16, 24, 50, 255)); d = ImageDraw.Draw(im)   # GS98: darker navy, as in the photos
    sk = H * 0.35                        # GS37 (user): slanted after all
    def diag(x0, w):                     # red-white-red-white-red bars
        bw = w / 3                       # GS34 (user): red-white-red only
        for i in range(3):
            col = RED if i % 2 == 0 else WHITE
            a = x0 + i * bw
            d.polygon([(a + sk, 0), (a + bw + sk, 0), (a + bw, H), (a, H)], fill=col)
    def word(t, xc, wmax, frac=0.5, widen=1.3):
        # GS98 (user: the wider italic look on the real wall): generic heavy italic (Lato Black Italic), stretched
        # 1.3x wide -- not the team's own lettering
        sz = int(H * frac)
        f = ImageFont.truetype(WALL_FONT, sz)
        while f.getlength(t) * widen > wmax:
            sz -= 2; f = ImageFont.truetype(WALL_FONT, sz)
        bb = f.getbbox(t); tw, th = bb[2] - bb[0] + 8, bb[3] - bb[1] + 8
        sw = max(1, int(sz * WALL_BOLD)); tw += 2 * sw; th += 2 * sw
        L = Image.new('L', (tw, th), 0); ImageDraw.Draw(L).text((4 + sw - bb[0], 4 + sw - bb[1]), t, fill=255, font=f, stroke_width=sw, stroke_fill=255)
        L = L.resize((int(tw * widen), th), Image.LANCZOS)
        if WALL_SLANT:
            ex = int(WALL_SLANT * th) + 2; L2 = Image.new('L', (L.width + ex, th), 0); L2.paste(L, (ex // 2, 0))
            L = L2.transform(L2.size, Image.AFFINE, (1, WALL_SLANT, -WALL_SLANT * th / 2, 0, 1, 0), Image.BICUBIC)
        im.paste(Image.new('RGBA', L.size, (236, 238, 242, 255)), (int(xc - L.width / 2), int(H / 2 - th / 2)), L)
    def stars(x0, x1, fade_x=None, fade_w=1.0):
        nx = int((x1 - x0) / (H * 0.22))
        for r_ in range(3):
            for c_ in range(nx):
                x = x0 + (c_ + 0.5 + 0.5 * (r_ % 2)) * (x1 - x0) / (nx + 0.5)
                k = 1.0 if fade_x is None else float(np.clip(abs(x - fade_x) / fade_w, 0.0, 1.0)) ** 1.5
                if k < 0.08:
                    continue                    # GS33: stars fade out behind the logo
                col = tuple(int(NAVY[i] + (np.array((190, 198, 215))[i] - NAVY[i]) * k) for i in range(3))
                _star(d, x, H * (0.22 + 0.28 * r_), H * 0.07, col)
    U = W / 100.0
    # GS99 (user photos, sideline wall close-up): stripe | FOREVER NEW ENGLAND | red panel with the logo |
    # waving-flag sweep with stars | stripe | PATRIOTS -- lettering wider (1.6x)
    diag(0, 3 * U)
    word('FOREVER NEW ENGLAND', 22.5 * U, 38 * U, 0.72, widen=1.3)
    d.polygon([(42 * U + sk, 0), (51 * U + sk, 0), (51 * U, H), (42 * U, H)], fill=RED)
    lg = logo_rgba(int(H * 0.78))
    if lg.width > 8 * U:
        lg = lg.resize((int(8 * U), int(lg.height * 8 * U / lg.width)), Image.LANCZOS)
    # GS100 (user: the white logo is wrong): the user's full-colour logo, on a thin white keyline so it reads on red
    from PIL import ImageFilter
    pad = 6; base = Image.new('RGBA', (lg.width + 2 * pad, lg.height + 2 * pad), (0, 0, 0, 0)); base.alpha_composite(lg, (pad, pad))
    ring = base.getchannel('A').filter(ImageFilter.MaxFilter(7))
    wl = Image.new('RGBA', base.size, (255, 255, 255, 0)); wl.putalpha(ring); wl.alpha_composite(base)
    lg = wl
    im.alpha_composite(wl, (int(46.5 * U + sk / 2 - lg.width / 2), int(H / 2 - lg.height / 2)))
    # flag sweep: red / white / red bands curving down to the right over a star field
    stars(52 * U, 66 * U)                          # star field only
    xs_ = np.linspace(53 * U, 66 * U, 60)
    for k_, col in enumerate(()):                  # GS102 (user): red/white sweep over the stars removed
        y0_ = H * (0.42 + 0.13 * k_); amp = H * 0.12
        top = [(x_, y0_ + amp * np.sin((x_ - 53 * U) / (13 * U) * np.pi)) for x_ in xs_]
        bot = [(x_, y_ + H * 0.09) for x_, y_ in top[::-1]]
        msk = [(x_, y_) for x_, y_ in top + bot]
        d.polygon([(x_ + (x_ - 51 * U) * 0.0, y_) for x_, y_ in msk], fill=col)
    diag(67 * U, 3 * U)
    word('PATRIOTS', 84 * U, 27 * U, 0.66, widen=1.6)
    return im.convert('RGB')


def wall_atlas():
    """tex 95 (256x128, mat 73) and tex 17 (256x256, mat 27): 2 designs in half-height strips (same UVs in both)."""
    out = {}
    full = wall_design(0)                          # GS36: one design, cut into 4 quarter strips
    q = full.width // 4
    for t, (W, H) in ((95, (256, 128)), (17, (256, 256))):
        A = Image.new('RGBA', (W, H)); h = H // 4
        for k in range(4):
            A.paste(full.crop((k * q, 0, (k + 1) * q, full.height)).resize((W, h), Image.LANCZOS).convert('RGBA'), (0, k * h))
        out[t] = A
    return out


# ---- GS10: north board side panels (cut from the user's photos 30/31) -------------------------------------------
BOARD_ADS = ['board_ad_1_v2.png', 'board_ad_2_v2.png', 'board_ad_3_v2.png', 'board_ad_4_v2.png',     # BA2 logo rebuilds (board_ads_v2.py); photo crops: drop _v2
             'south_board_ad_left_v2.png', 'south_board_ad_right_v2.png']              # GS15 south columns, BA2


def board_atlas():
    """tex 19 (1024^2 DXT1, mat 28): ad columns, 8 cells of 256 x 512 (4 across, 2 down)."""
    A = Image.new('RGBA', (1024, 1024), (12, 20, 40, 255))
    for k, f in enumerate(BOARD_ADS):
        A.paste(Image.open(ART / f).convert('RGBA').resize((256 - 6, 512 - 6), Image.LANCZOS), ((k % 4) * 256 + 3, (k // 4) * 512 + 3))
    return A


def board_uv(k):
    x0, y0 = (k % 4) * 256 + 3, (k // 4) * 512 + 3
    return x0 / 1024, y0 / 1024, (x0 + 250) / 1024, (y0 + 506) / 1024


def sign_cutout(part, piece, centre, width, z, facing, cols=26, thresh=100, margin=0.012):
    """GS23 (user: cut the geometry to the artwork): a quad strip that follows the letters' silhouette -- per column
    the lowest and highest opaque rows of the art -- so almost no transparent texels are drawn (the north-board words
    showed their quad as a black box against the night sky).  Each texture strip of the word gets `cols` columns."""
    im = np.asarray(Image.open(ART / PIECES[piece]['file']).convert('RGBA'))[..., 3] >= thresh
    Hh, Ww = im.shape
    h = width / aspect(piece)
    cx, cy = centre
    sgn = 1 if facing == 'south' else -1
    nrm = np.array([0, 0, -1.0]) if facing == 'south' else np.array([0, 0, 1.0])
    left = cx + sgn * width / 2
    for s0, s1, (u0, v0, u1, v1) in strips(piece):
        xs = np.linspace(s0, s1, cols + 1)
        bot, top = [], []
        for k, s in enumerate(xs):                 # rows covered in a window around this column
            a = int(max(0, (s - (s1 - s0) / cols * 0.6) * Ww)); b = int(min(Ww, (s + (s1 - s0) / cols * 0.6) * Ww)) + 1
            rows = np.nonzero(im[:, a:b].any(1))[0]
            if len(rows):
                t_, b_ = rows[0] / Hh - margin, rows[-1] / Hh + margin
            else:
                t_ = b_ = 0.5
            top.append(max(t_, 0.0)); bot.append(min(b_, 1.0))
        lo_, hi_, uvl, uvh = [], [], [], []
        for s, t_, b_ in zip(xs, top, bot):
            x = left - sgn * width * s
            hi_.append((x, cy + h / 2 - t_ * h, z)); lo_.append((x, cy + h / 2 - b_ * h, z))
            u = u0 + (s - s0) / (s1 - s0) * (u1 - u0)
            uvh.append((u, v0 + t_ * (v1 - v0))); uvl.append((u, v0 + b_ * (v1 - v0)))
        part.grid([lo_, hi_], lambda i, j: nrm, [uvl, uvh])
    return h


# ---- GS31: glass window pattern (luminance, tex 75 = mat 59's only texture, 8-bit 64 x 128) -----------------------
GLASS_TILE = (6.0, 3.0)        # metres per texture tile (across, up)


def glass_pattern(W=64, H=128, seed=7):
    """GS37 (user: windows look stretched / streaky): calm -- a vertical sky-reflection gradient per floor band and
    faint mullions only (high-contrast panes shimmered at grazing broadcast angles)."""
    a = np.zeros((H, W))
    ph = H // 2
    for r in range(2):
        a[r * ph:(r + 1) * ph, :] = np.linspace(118, 82, ph)[:, None]
    for c in range(5):
        x = min(c * W // 4, W - 1); a[:, x:x + 1] = 112
    for r in range(3):
        y = min(r * ph, H - 2); a[max(y - 1, 0):y + 1, :] = 130
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'L')
