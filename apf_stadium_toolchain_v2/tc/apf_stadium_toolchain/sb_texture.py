"""WM18: Cleveland scoreboard + bleacher ad boards painted into Landmark texture 49 (1024x1024 DXT1, sign atlas
used by material 42 = signs_group / our 'ads' group), with its full mip chain.

Atlas (v down):  0..400   scoreboard face (38.6 m x 15 m)
                 400..712 left ad board      712..1024 right ad board
Layout follows the 1980s-90s Cleveland scoreboard: big sign across the top, the main board in the middle
(the game's video screen sits on it), official-time box + ad panel on the left, clock + ad panel on the right.
Names on the signs are invented (no real sponsor logos).
"""
import math, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, 'tools')
import apf_inner

FONT = '/usr/share/fonts/truetype/dejavu/'
F = lambda name, size: ImageFont.truetype(FONT + name, size)
TEX = 49
# face regions (fractions of the face) -- shared with cleveland_model / inplace for the video screen
SB_V = (0, 400)                  # atlas rows of the face
BOARD = (0.205, 0.415, 0.795, 0.955)   # centre board (x0, y0, x1, y1) as fractions of the face, y down
AD_L, AD_R = (400, 660), (660, 920)
ROOFBAND = (920, 960)           # WM68: riveted grey-green zig-zag plate along the roof's front edge (one 8 m panel)
FASCIA = (960, 1024)            # WM65: luxury-box rail signs + bunting strip
FASCIA_BOARDS = 5
# WM82: band order around the stadium -- message board (two 5.2 m slots), then the four sponsor boards
FASCIA_SEQ = [(0.5 / 1024, 169.5 / 1024), (170.5 / 1024, 339.5 / 1024)] + [((340 + k * 170 + 0.5) / 1024, (340 + (k + 1) * 170 - 0.5) / 1024) for k in range(4)]
# WM60: live digits -- Landmark jumbowall material -> (x0, y0, x1, y1) px on the face (1024 x 400).  Order left to
# right as seen from the field: home 47 48, away 45 46, clock 55 56 : 57 41, down 49, to go 50 51, ball on 52 53, qtr 54
DIGITS = {47: (62, 204, 104, 246), 48: (108, 204, 150, 246), 45: (62, 318, 104, 360), 46: (108, 318, 150, 360),
          55: (835, 198, 871, 236), 56: (874, 198, 910, 236), 57: (924, 198, 960, 236), 41: (963, 198, 999, 236),
          49: (859, 288, 883, 312), 50: (936, 288, 960, 312), 51: (963, 288, 987, 312),
          52: (845, 342, 869, 366), 53: (872, 342, 896, 366), 54: (950, 342, 974, 366)}


def centered(d, box, text, font, fill, dy=0):
    x0, y0, x1, y1 = box
    b = d.textbbox((0, 0), text, font=font)
    d.text(((x0 + x1 - (b[2] - b[0])) / 2 - b[0], (y0 + y1 - (b[3] - b[1])) / 2 - b[1] + dy), text, font=font, fill=fill)


def fit_font(d, text, name, box, start=200):
    s = start
    while s > 8:
        f = F(name, s); b = d.textbbox((0, 0), text, font=f)
        if b[2] - b[0] <= (box[2] - box[0]) and b[3] - b[1] <= (box[3] - box[1]):
            return f
        s -= 2
    return F(name, 8)


def paint():
    im = Image.new('RGB', (1024, 1024), (20, 22, 24))
    d = ImageDraw.Draw(im)
    W, H = 1024, 400
    # ---- scoreboard face
    d.rectangle((0, 0, W, H), fill=(28, 30, 33))
    # top sign: white panel, red frame, big red serif lettering
    top = (14, 10, W - 14, 152)
    d.rectangle(top, fill=(244, 242, 236)); d.rectangle(top, outline=(170, 30, 28), width=6)
    f = fit_font(d, 'CLEVELAND STADIUM', 'DejaVuSerif-Bold.ttf', (60, 22, W - 60, 118))
    centered(d, (top[0], 18, top[2], 122), 'CLEVELAND STADIUM', f, (176, 28, 30))
    centered(d, (top[0], 122, top[2], 148), 'HOME OF THE BROWNS SINCE 1946', F('DejaVuSans-Bold.ttf', 18), (60, 60, 60))
    # WM60: live game values.  Landmark's end-wall scoreboard digits are separate quads, one material each, that
    # the game feeds at runtime (all use placeholder texture 48).  Their quads are moved onto these dark cells
    # (DIGITS, px boxes on this face); the panels around them are painted here.
    yellow, lab = (236, 196, 40), F('DejaVuSans-Bold.ttf', 20)
    def panel(box):
        d.rectangle(box, fill=(10, 10, 10), outline=(90, 90, 90), width=3)
        d.rectangle((box[0] + 6, box[1] + 6, box[2] - 6, box[3] - 6), outline=yellow, width=2)
    def cells(mats):
        for m in mats:
            x0, y0, x1, y1 = DIGITS[m]
            d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), fill=(3, 3, 3), outline=(40, 40, 40))
    lx0, lx1 = 16, int(BOARD[0] * W) - 12
    rx0, rx1 = int(BOARD[2] * W) + 12, W - 16
    for box, name, mats in (((lx0, 166, lx1, 272), 'HOME', (47, 48)), ((lx0, 280, lx1, 386), 'AWAY', (45, 46))):
        panel(box); centered(d, (box[0], box[1] + 8, box[2], box[1] + 34), name, F('DejaVuSans-Bold.ttf', 24), yellow); cells(mats)
    panel((rx0, 166, rx1, 252)); centered(d, (rx0, 170, rx1, 192), 'TIME', lab, yellow); cells((55, 56, 57, 41))
    cx_ = (DIGITS[56][2] + DIGITS[57][0]) / 2
    for cy_ in (210, 226):
        d.ellipse((cx_ - 3, cy_ - 3, cx_ + 3, cy_ + 3), fill=(255, 190, 60))
    panel((rx0, 260, rx1, 386))
    hm = (rx0 + rx1) // 2
    for (a, b), y0_, txt in ((((rx0, hm), (hm, rx1)), 264, ('DOWN', 'TO GO')), (((rx0, hm), (hm, rx1)), 318, ('BALL ON', 'QTR.'))):
        centered(d, (a[0], y0_, a[1], y0_ + 20), txt[0], F('DejaVuSans-Bold.ttf', 17), yellow)
        centered(d, (b[0], y0_, b[1], y0_ + 20), txt[1], F('DejaVuSans-Bold.ttf', 17), yellow)
    cells((49, 50, 51, 52, 53, 54))
    # centre board: video screen in the middle; the two small ads move into its lower corners
    bx0, by0, bx1, by1 = int(BOARD[0] * W), int(BOARD[1] * H), int(BOARD[2] * W), int(BOARD[3] * H)
    d.rectangle((bx0 - 6, by0 - 6, bx1 + 6, by1 + 6), fill=(70, 70, 72))
    d.rectangle((bx0, by0, bx1, by1), fill=(6, 6, 6))
    # WM61: the video screen fills the board's height and ~82 % of its width -- nothing painted under or beside it
    # LED dot texture over the board
    a = np.array(im).astype(np.float32)
    yy, xx = np.mgrid[by0:by1, bx0:bx1]
    dots = 0.82 + 0.18 * ((xx % 3 == 1) & (yy % 3 == 1))
    a[by0:by1, bx0:bx1] *= dots[..., None]
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    # ---- left ad board (red, white lettering)
    y0, y1 = AD_L
    d.rectangle((0, y0, W, y1), fill=(200, 26, 32)); d.rectangle((8, y0 + 8, W - 8, y1 - 8), outline=(255, 255, 255), width=8)
    centered(d, (0, y0 + 20, W, y0 + 120), 'Enjoy a cold', F('DejaVuSerif-BoldItalic.ttf', 54), (255, 255, 255))
    centered(d, (0, y0 + 110, W, y1 - 20), 'ERIE COLA', fit_font(d, 'ERIE COLA', 'DejaVuSerif-BoldItalic.ttf', (60, 0, W - 60, 170)), (255, 255, 255))
    # ---- right ad board (dark, red and yellow lettering)
    y0, y1 = AD_R
    d.rectangle((0, y0, W, y1), fill=(24, 24, 28)); d.rectangle((8, y0 + 8, W - 8, y1 - 8), outline=(230, 190, 40), width=8)
    centered(d, (0, y0 + 24, W, y0 + 180), 'LAKESIDE PIZZA', fit_font(d, 'LAKESIDE PIZZA', 'DejaVuSans-Bold.ttf', (50, 0, W - 50, 150)), (220, 40, 36))
    centered(d, (0, y0 + 180, W, y1 - 20), 'FREE DELIVERY  524-0000', F('DejaVuSans-Bold.ttf', 58), (240, 200, 50))
    # ---- WM68: roof-front plate (photo): grey-green riveted steel with a double zig-zag, rivet rows top and bottom
    y0, y1 = ROOFBAND
    base, dark, light = (118, 134, 121), (78, 92, 82), (150, 166, 152)
    d.rectangle((0, y0, 1023, y1 - 1), fill=base)
    d.rectangle((0, y0, 1023, y0 + 4), fill=dark); d.rectangle((0, y1 - 5, 1023, y1 - 1), fill=dark)
    per = 1024 // 8
    for k in range(9):
        x = k * per
        for off, col, wdt in ((0, dark, 4), (3, light, 1)):
            d.line([(x - per // 2, y1 - 9 + off), (x, y0 + 8 + off), (x + per // 2, y1 - 9 + off)], fill=col, width=wdt)
    for x in range(4, 1024, 10):
        d.point((x, y0 + 2), fill=light); d.point((x, y1 - 3), fill=light)
    # ---- WM82: continuous sign band under the box balcony (photo): a black message board with amber text and
    # sponsor boards (invented names).  Slots: message board 0..340, then four 170 px boards.
    y0, y1 = FASCIA
    d.rectangle((0, y0, 339, y1 - 1), fill=(12, 12, 14))
    amber = (255, 168, 40)
    lines = (('GAME DAY PROGRAM - ROSTERS & STATS $3.00', y0 + 7), ('TICKET INFORMATION: 1-800-DAWG-PND', y0 + 35))
    f = min((fit_font(d, ln, 'DejaVuSansMono-Bold.ttf', (0, 0, 328, 22), 22) for ln, _ in lines), key=lambda q: q.size)
    for line, yy in lines:
        d.text((6, yy), line, font=f, fill=amber)
    boards = [('BUCKEYE JAC', (238, 192, 28), (160, 20, 24)), ('LAKESIDE.COM', (246, 246, 244), (170, 24, 30)),
              ('FLATS PIZZA DELIVERS!', (246, 246, 244), (20, 24, 30)), ('LAKE ERIE MOBILE', (24, 70, 160), (255, 255, 255))]
    for k, (txt, bg, fg) in enumerate(boards):
        x0, x1 = 340 + k * 170, 340 + (k + 1) * 170
        d.rectangle((x0, y0, x1 - 1, y1 - 1), fill=bg); d.rectangle((x0 + 1, y0 + 1, x1 - 2, y1 - 2), outline=(30, 30, 30), width=2)
        if txt == 'FLATS PIZZA DELIVERS!':          # photo style: small name over a big slogan
            centered(d, (x0 + 6, y0 + 4, x1 - 6, y0 + 20), 'FLATS PIZZA', fit_font(d, 'FLATS PIZZA', 'DejaVuSans-Bold.ttf', (0, 0, 150, 14), 14), (190, 30, 34))
            centered(d, (x0 + 6, y0 + 22, x1 - 6, y1 - 5), 'DELIVERS!', fit_font(d, 'DELIVERS!', 'DejaVuSans-Bold.ttf', (0, 0, 152, 34), 40), fg)
        else:
            centered(d, (x0 + 6, y0 + 6, x1 - 6, y1 - 6), txt, fit_font(d, txt, 'DejaVuSans-Bold.ttf', (0, 0, 152, 44), 40), fg)
    d.rectangle((1020, y0, 1023, y1 - 1), fill=(12, 12, 14))
    return im


# ------------------------------------------------------------------ DXT1 + Xenos layout
def dxt1_encode(rgb):
    """Vectorised DXT1 (4-colour mode, luminance-extreme endpoints, refined once)."""
    h, w, _ = rgb.shape
    B = rgb.reshape(h // 4, 4, w // 4, 4, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 3).astype(np.float32)
    lum = B @ np.array([0.299, 0.587, 0.114], np.float32)
    hi = B[np.arange(len(B)), lum.argmax(1)]; lo = B[np.arange(len(B)), lum.argmin(1)]

    def q565(c):
        r = np.clip(np.round(c[:, 0] * 31 / 255), 0, 31).astype(np.int64)
        g = np.clip(np.round(c[:, 1] * 63 / 255), 0, 63).astype(np.int64)
        b = np.clip(np.round(c[:, 2] * 31 / 255), 0, 31).astype(np.int64)
        return (r << 11) | (g << 5) | b

    def unq(v):
        return np.stack([((v >> 11) & 31) * 255 / 31, ((v >> 5) & 63) * 255 / 63, (v & 31) * 255 / 31], 1).astype(np.float32)

    for _ in range(2):
        c0, c1 = q565(hi), q565(lo)
        swap = c0 < c1
        c0, c1 = np.where(swap, c1, c0), np.where(swap, c0, c1)
        e0, e1 = unq(c0), unq(c1)
        pal = np.stack([e0, e1, (2 * e0 + e1) / 3, (e0 + 2 * e1) / 3], 1)          # (n,4,3)
        dist = ((B[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1)              # (n,16,4)
        idx = dist.argmin(2)
        eq = c0 == c1
        idx[eq] = 0
        # refine endpoints: mean of pixels assigned to the two extremes
        w0 = (idx == 0)[..., None]; w1 = (idx == 1)[..., None]
        n0, n1 = w0.sum(1), w1.sum(1)
        hi = np.where(n0 > 0, (B * w0).sum(1) / np.maximum(n0, 1), e0)
        lo = np.where(n1 > 0, (B * w1).sum(1) / np.maximum(n1, 1), e1)
    bits = (idx.astype(np.uint64) << (2 * np.arange(16, dtype=np.uint64))).sum(1)
    out = np.zeros((len(B), 8), np.uint8)
    out[:, 0] = c0 & 255; out[:, 1] = c0 >> 8; out[:, 2] = c1 & 255; out[:, 3] = c1 >> 8
    for k in range(4):
        out[:, 4 + k] = (bits >> np.uint64(8 * k)) & np.uint64(255)
    return out.tobytes()          # little-endian BC1 blocks, row-major


def tile(linear, w_blocks, h_blocks, pitch_blocks, bpb=8):
    pa = -(-pitch_blocks // 32) * 32; ha = -(-h_blocks // 32) * 32
    out = bytearray(pa * ha * bpb)
    lg = bpb.bit_length() - 1
    for y in range(h_blocks):
        for x in range(w_blocks):
            o = apf_inner._tiled_2d_offset(x, y, pa, lg)
            s = (y * w_blocks + x) * bpb
            out[o:o + bpb] = linear[s:s + bpb]
    return bytes(out)


def encode_chain(img, meta):
    """Base + mip chain (levels 1..max, packed tail per Xenos rules) as the bytes at base and mip addresses."""
    endian = int(meta['endianness'])
    w = int(meta['width']); levels = int(meta['mip_max_level'])
    sw = lambda b: apf_inner._endian_swap(b, endian)
    lv = [img]
    for L in range(1, levels + 1):
        lv.append(img.resize((max(w >> L, 1), max(w >> L, 1)), Image.LANCZOS))
    base = tile(sw(dxt1_encode(np.array(lv[0]))), w // 4, w // 4, w // 4)
    mips = bytearray()
    log2 = int(math.log2(w))
    packed_base = max(log2 - 4, 0)              # first level whose size <= 16 texels
    for L in range(1, levels + 1):
        s = w >> L
        if L < packed_base:
            nb = s // 4
            mips += tile(sw(dxt1_encode(np.array(lv[L]))), nb, nb, max(nb, 32))
        else:
            # packed tail: one 32x32-block tile holding levels packed_base..levels
            tail = np.zeros((32, 32, 8), np.uint8)
            for M in range(packed_base, levels + 1):
                pm = M - packed_base
                sz = w >> M
                xoff = (16 >> pm) // 4 if pm < 3 else 0
                im = np.array(lv[M].resize((max(sz, 4), max(sz, 4)), Image.LANCZOS)) if sz < 4 else np.array(lv[M])
                blk = np.frombuffer(dxt1_encode(im), np.uint8).reshape(max(sz, 4) // 4, max(sz, 4) // 4, 8)
                assert pm < 3, 'deeper packed levels not needed for 1024 / max level 8'
                tail[0:blk.shape[0], xoff:xoff + blk.shape[1]] = blk
            mips += tile(sw(tail.tobytes()), 32, 32, 32)
            break
    return base, bytes(mips)


def decode_level(meta, data, w, pitch):
    mm = dict(meta); mm.update(width=w, height=w, pitch_pixels=pitch, vc_base_data_length=len(data))
    W, H, rgba = apf_inner.decode_txtr_base_rgba(mm, data)
    return Image.frombytes('RGBA', (W, H), rgba).convert('RGB')


def build(scne0, block1):
    u32 = lambda o: struct.unpack_from('>I', scne0, o)[0]
    t = 0x24 + u32(0x24) - 1
    raw = scne0[t + TEX * 0xE0:t + TEX * 0xE0 + 0xE0]
    meta = dict(apf_inner.parse_txtr_metadata(raw))
    assert meta['format'] == 18 and meta['width'] == 1024 and meta['packed_mips'] and meta['mip_max_level'] == 8
    base_at = u32(t + TEX * 0xE0 + 0x6C) & ~0xFFF
    mip_at = base_at + int(meta['mip_address_pages']) * 4096
    img = paint()
    base, mips = encode_chain(img, meta)
    assert len(base) == meta['vc_base_data_length'] and len(mips) == meta['vc_mip_data_length'], (len(base), len(mips))
    out = bytearray(block1)
    out[base_at:base_at + len(base)] = base
    out[mip_at:mip_at + len(mips)] = mips
    # self-check: decode what we wrote
    dec = decode_level(meta, bytes(out[base_at:base_at + len(base)]), 1024, 1024)
    err = np.abs(np.array(dec).astype(int) - np.array(img).astype(int)).mean()
    m1 = decode_level(meta, bytes(out[mip_at:mip_at + 131072]), 512, 512)
    err1 = np.abs(np.array(m1).astype(int) - np.array(img.resize((512, 512), Image.LANCZOS)).astype(int)).mean()
    tail_at = mip_at + 131072 + 32768 + 8192 * 3
    tl = decode_level(meta, bytes(out[tail_at:tail_at + 8192]), 128, 128)
    err6 = np.abs(np.array(tl)[0:16, 16:32].astype(int) - np.array(img.resize((16, 16), Image.LANCZOS)).astype(int)).mean()
    changed = [i for i in (0,) if False]
    return bytes(out), img, dict(base_err=round(float(err), 2), mip1_err=round(float(err1), 2), mip6_err=round(float(err6), 2),
                                 base_at=base_at, mip_at=mip_at), dec


if __name__ == '__main__':
    s0 = open('v258/part-00.bin', 'rb').read(); b1 = open('v258/part-01.bin', 'rb').read()
    out, img, rep, dec = build(s0, b1)
    img.save('/tmp/claude-0/sb_atlas.png'); dec.save('/tmp/claude-0/sb_atlas_decoded.png')
    diff = [i for i in range(0, len(b1), 4096) if out[i:i + 4096] != b1[i:i + 4096]]
    print(rep, 'changed pages', len(diff), hex(diff[0] * 0 + min(diff) if diff else 0), hex(max(diff) + 4096 if diff else 0))
    open('cleveland_tex49_block1.bin', 'wb').write(out)
