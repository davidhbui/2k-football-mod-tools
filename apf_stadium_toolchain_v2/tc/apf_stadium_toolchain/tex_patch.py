"""Write a new image (with its full Xenos mip chain) into a stadium SCNE texture slot (block 1).

Supports DXT1 (format 18) and DXT4_5 (format 20), square or wide/tall, tiled, packed mips -- the layout was
verified by decoding Landmark's own textures 49 (1024^2 DXT1) and 72 (512x256 DXT5):
  base at  (word 0x6C & ~0xFFF);  mips at base + mip_address_pages*4096
  levels below the packed base each own a tiled allocation, pitch/height in blocks aligned to 32
  packed tail (levels whose short side <= 16 texels) share one 32x32-block tile:
     packed level pm < 3 at offset (16 >> pm) texels along the SHORT axis... i.e.
     wide (w > h): y = 16 >> pm;  tall/square: x = 16 >> pm
"""
import math, struct, sys
import numpy as np
from PIL import Image
sys.path.insert(0, 'tools')
import apf_inner


def _q565(c):
    r = np.clip(np.round(c[:, 0] * 31 / 255), 0, 31).astype(np.int64)
    g = np.clip(np.round(c[:, 1] * 63 / 255), 0, 63).astype(np.int64)
    b = np.clip(np.round(c[:, 2] * 31 / 255), 0, 31).astype(np.int64)
    return (r << 11) | (g << 5) | b


def _unq(v):
    return np.stack([((v >> 11) & 31) * 255 / 31, ((v >> 5) & 63) * 255 / 63, (v & 31) * 255 / 31], 1).astype(np.float32)


def _blocks(img, ch):
    h, w = img.shape[:2]
    return img.reshape(h // 4, 4, w // 4, 4, ch).transpose(0, 2, 1, 3, 4).reshape(-1, 16, ch).astype(np.float32)


def _color_block(B, weight=None):
    """BC1 colour half (4-colour mode).  weight (n,16) excludes transparent texels from the endpoint fit."""
    if weight is None:
        weight = np.ones(B.shape[:2], np.float32)
    lum = B @ np.array([0.299, 0.587, 0.114], np.float32)
    big = np.where(weight > 0, lum, -1e9); small = np.where(weight > 0, lum, 1e9)
    idx_hi, idx_lo = big.argmax(1), small.argmin(1)
    n = np.arange(len(B))
    hi, lo = B[n, idx_hi], B[n, idx_lo]
    for _ in range(2):
        c0, c1 = _q565(hi), _q565(lo)
        sw = c0 < c1
        c0, c1 = np.where(sw, c1, c0), np.where(sw, c0, c1)
        e0, e1 = _unq(c0), _unq(c1)
        pal = np.stack([e0, e1, (2 * e0 + e1) / 3, (e0 + 2 * e1) / 3], 1)
        idx = ((B[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(-1).argmin(2)
        idx[c0 == c1] = 0
        w0 = ((idx == 0) & (weight > 0))[..., None]; w1 = ((idx == 1) & (weight > 0))[..., None]
        hi = np.where(w0.sum(1) > 0, (B * w0).sum(1) / np.maximum(w0.sum(1), 1), e0)
        lo = np.where(w1.sum(1) > 0, (B * w1).sum(1) / np.maximum(w1.sum(1), 1), e1)
    bits = (idx.astype(np.uint64) << (2 * np.arange(16, dtype=np.uint64))).sum(1)
    out = np.zeros((len(B), 8), np.uint8)
    out[:, 0] = c0 & 255; out[:, 1] = c0 >> 8; out[:, 2] = c1 & 255; out[:, 3] = c1 >> 8
    for k in range(4):
        out[:, 4 + k] = (bits >> np.uint64(8 * k)) & np.uint64(255)
    return out


def _alpha_block(A):
    a0 = A.max(1); a1 = A.min(1)
    a0i, a1i = np.round(a0).astype(np.int64), np.round(a1).astype(np.int64)
    eq = a0i == a1i
    a0i = np.where(eq & (a0i < 255), a0i + 1, a0i)          # keep the 8-level mode (a0 > a1)
    a1i = np.where(eq & (a0i == 255) & (a1i == 255), 254, a1i)
    pal = np.stack([a0i, a1i] + [((7 - k) * a0i + k * a1i) / 7 for k in range(1, 7)], 1).astype(np.float32)
    idx = np.abs(A[:, :, None] - pal[:, None, :]).argmin(2).astype(np.uint64)
    bits = (idx << (3 * np.arange(16, dtype=np.uint64))).sum(1)
    out = np.zeros((len(A), 8), np.uint8)
    out[:, 0] = a0i; out[:, 1] = a1i
    for k in range(6):
        out[:, 2 + k] = (bits >> np.uint64(8 * k)) & np.uint64(255)
    return out


def encode(img_rgba, fmt):
    a = np.asarray(img_rgba)
    if fmt == 18:
        return _color_block(_blocks(a[..., :3], 3)).tobytes()
    B = _blocks(a[..., :3], 3); A = _blocks(a[..., 3:4], 1)[..., 0]
    col = _color_block(B, weight=(A > 8).astype(np.float32))
    return np.concatenate([_alpha_block(A), col], 1).tobytes()


def _tile(linear, wb, hb, bpb):
    pa = -(-wb // 32) * 32; ha = -(-hb // 32) * 32
    out = bytearray(pa * ha * bpb); lg = bpb.bit_length() - 1
    for y in range(hb):
        for x in range(wb):
            o = apf_inner._tiled_2d_offset(x, y, pa, lg)
            s = (y * wb + x) * bpb
            out[o:o + bpb] = linear[s:s + bpb]
    return bytes(out)


def texture_slot(scne0, tex):
    u32 = lambda o: struct.unpack_from('>I', scne0, o)[0]
    t = 0x24 + u32(0x24) - 1
    meta = dict(apf_inner.parse_txtr_metadata(scne0[t + tex * 0xE0:t + tex * 0xE0 + 0xE0]))
    base = u32(t + tex * 0xE0 + 0x6C) & ~0xFFF
    return meta, base, base + int(meta['mip_address_pages']) * 4096


def write_texture(block1, scne0, tex, img):
    """Return block1 with texture `tex` replaced by img (PIL RGBA, exactly the slot's size) incl. all mips."""
    meta, base_at, mip_at = texture_slot(scne0, tex)
    fmt = int(meta['format']); bpb = 8 if fmt == 18 else 16
    assert fmt in (18, 20) and meta['tiled'] and meta['packed_mips']
    W, H, levels, endian = int(meta['width']), int(meta['height']), int(meta['mip_max_level']), int(meta['endianness'])
    assert img.size == (W, H), (img.size, W, H)
    sw = lambda b: apf_inner._endian_swap(b, endian)
    lv = [img.convert('RGBA')] + [img.convert('RGBA').resize((max(W >> L, 1), max(H >> L, 1)), Image.LANCZOS)
                                  for L in range(1, levels + 1)]
    base = _tile(sw(encode(np.array(lv[0]), fmt)), W // 4, H // 4, bpb)
    log2w, log2h = int(math.log2(W)), int(math.log2(H))
    packed_base = max(min(log2w, log2h) - 4, 0)
    mips = bytearray()
    for L in range(1, levels + 1):
        w, h = W >> L, H >> L
        if L < packed_base:
            mips += _tile(sw(encode(np.array(lv[L]), fmt)), w // 4, h // 4, bpb)
            continue
        tail = np.zeros((32, 32, bpb), np.uint8)
        for M in range(packed_base, levels + 1):
            pm = M - packed_base
            assert pm < 3, 'deeper packed levels not implemented'
            w_, h_ = max(W >> M, 1), max(H >> M, 1)
            im = lv[M].resize((max(w_, 4), max(h_, 4)), Image.LANCZOS) if min(w_, h_) < 4 else lv[M]
            blk = np.frombuffer(encode(np.array(im), fmt), np.uint8).reshape(im.size[1] // 4, im.size[0] // 4, bpb)
            off = (16 >> pm) // 4
            if log2w > log2h:
                tail[off:off + blk.shape[0], 0:blk.shape[1]] = blk
            else:
                tail[0:blk.shape[0], off:off + blk.shape[1]] = blk
        mips += _tile(sw(tail.tobytes()), 32, 32, bpb)
        break
    assert len(base) == meta['vc_base_data_length'] and len(mips) == meta['vc_mip_data_length'], (len(base), len(mips))
    out = bytearray(block1)
    out[base_at:base_at + len(base)] = base
    out[mip_at:mip_at + len(mips)] = mips
    return bytes(out), meta


def decode(block1, scne0, tex):
    meta, base_at, _ = texture_slot(scne0, tex)
    W, H, rgba = apf_inner.decode_txtr_base_rgba(meta, block1[base_at:base_at + int(meta['vc_base_data_length'])])
    return Image.frombytes('RGBA', (W, H), rgba)
