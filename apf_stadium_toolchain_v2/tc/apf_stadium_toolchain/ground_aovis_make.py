"""Build a Cleveland ground_aovis (DXN 1024x1024, tiled, no mips) for venue 258/472/800.

Channel 0 (sky occlusion) and channel 1 (sun shadow): 0 = lit, 255 = dark.
Texture maps world x/z (field-centred) at S cm per texel around the centre; the lit area is
Cleveland's floor united with its mirror images (z direction of the map is not pinned down, and
only ground-level geometry samples this map, all of which lies inside Cleveland's floor).
"""
import sys, math, numpy as np
sys.path.insert(0, 'tools'); sys.path.insert(0, '.')
import apf_inner


def _tile_2d(linear, width, height, pitch_pixels, bw, bh, bpb, allocation_size):
    wb, hb = width // bw, height // bh
    pa = apf_inner._align_up((pitch_pixels + bw - 1) // bw, 32)
    ha = apf_inner._align_up(hb, 32)
    assert allocation_size == pa * ha * bpb, 'allocation has padding/mips'
    out = bytearray(allocation_size); seen = set(); l2 = bpb.bit_length() - 1
    for y in range(hb):
        for x in range(wb):
            dst = apf_inner._tiled_2d_offset(x, y, pa, l2)
            assert dst not in seen; seen.add(dst)
            src = (y * wb + x) * bpb
            out[dst:dst + bpb] = linear[src:src + bpb]
    assert len(seen) * bpb == allocation_size
    return bytes(out)
from matplotlib.path import Path as MPath
import cleveland_model as cm
from aovis_decode import decode_dxn

# WM89: Landmark's ground map is 18.05 cm per texel, like Metro's (SF79).  Fit on Landmark's own maps: its stands
# projected along its own day / afternoon suns against its own c1 give ~3,000 mismatched floor texels at 17.95-18.1
# vs over 12,000 at 19.2 (more at 19.35), and its lit floor then ends at +-49.5 / +-63 m, just inside its walls (+-51 / +-64.5 m);
# at 19.35 the floor ran 2 m past them.  The old value came from a pads-ring fit.  At 19.35 the game read Cleveland's
# map 7 % small: dark bands inside the walls, shadows too long and shifted.
S = 18.05      # cm per texel
RAMP = 300.0   # cm from lit to dark outside the floor edge


def bc4_block(v):
    v = np.asarray(v, float).ravel()
    lo, hi = int(v.min().round()), int(v.max().round())
    if hi == lo:
        return bytes([hi, lo]) + b'\0' * 6
    a0, a1 = hi, lo                                  # a0 > a1: 8-value mode
    pal = [a0, a1] + [((7 - i) * a0 + i * a1) / 7 for i in range(1, 7)]
    pal = np.array(pal)
    idx = np.abs(v[:, None] - pal[None, :]).argmin(1)
    bits = 0
    for i, k in enumerate(idx):
        bits |= int(k) << (3 * i)
    return bytes([a0, a1]) + bits.to_bytes(6, 'little')


def encode_dxn(meta_bytes, c0, c1):
    m = apf_inner.parse_txtr_metadata(meta_bytes)
    w, h = int(m['width']), int(m['height'])
    lin = bytearray()
    for by in range(h // 4):
        for bx in range(w // 4):
            s = (slice(by * 4, by * 4 + 4), slice(bx * 4, bx * 4 + 4))
            lin += bc4_block(c0[s]) + bc4_block(c1[s])
    lin = apf_inner._endian_swap(bytes(lin), int(m['endianness']))
    return _tile_2d(lin, w, h, int(m['pitch_pixels']), 4, 4, 16, int(m['vc_base_data_length']))


def floor_mask(n=1024):
    loop = np.array(cm.front_loop(cm.PARAMS))
    c = (np.arange(n) + 0.5 - n / 2) * S
    X, Z = np.meshgrid(c, c)                          # rows = z, cols = x
    pts = np.stack([X.ravel(), Z.ravel()], 1)
    inside = np.zeros(len(pts), bool)
    for sx in (1, -1):
        for sz in (1, -1):
            inside |= MPath(loop * [sx, sz]).contains_points(pts)
    return inside.reshape(n, n)


def make(c1_value=None):
    from scipy.ndimage import distance_transform_edt
    inside = floor_mask()
    d = distance_transform_edt(~inside) * S           # cm outside the floor
    c0 = np.clip(d / RAMP, 0, 1) * 255
    c1 = c0.copy() if c1_value is None else np.full_like(c0, c1_value)
    return c0.round(), c1.round()


if __name__ == '__main__':
    import os
    SD = "/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan"
    out = {}
    for tod, p, c1v in (('day', 'pkg_0472_day', None), ('afternoon', 'pkg_0258_afternoon', None), ('night', 'pkg_0800_night', 5)):
        meta = open(f'{SD}/{p}/ground_aovis.TXTR.part0.bin', 'rb').read()
        orig = open(f'{SD}/{p}/ground_aovis.TXTR.part1.bin', 'rb').read()
        c0, c1 = make(c1v)
        data = encode_dxn(meta, c0, c1)
        assert len(data) == len(orig)
        d0, d1 = decode_dxn(meta, data)
        e0, e1 = np.abs(d0 - c0).max(), np.abs(d1 - c1).max()
        # sanity: re-decode the original through the same path gives the known picture
        o0, _ = decode_dxn(meta, orig)
        print(tod, 'bytes', len(data), 'round-trip max err c0', e0, 'c1', e1, '| lit fraction', (d0 < 20).mean().round(3), 'orig lit', (o0 < 20).mean().round(3))
        fn = f'cleveland_ground_aovis_{tod}.bin'
        open(fn, 'wb').write(data)
        np.save(f'gao_new_{tod}.npy', np.stack([d0, d1]))
