"""8-bit (format 2) texture writer, same Xenos layout rules as tex_patch.write_texture."""
import math, numpy as np
from PIL import Image
import tex_patch as tp
from tex_patch import apf_inner


def write_texture8(block1, scne0, tex, img):
    meta, base_at, mip_at = tp.texture_slot(scne0, tex)
    assert int(meta['format']) == 2 and meta['tiled'] and meta['packed_mips']
    W, H, levels, endian = int(meta['width']), int(meta['height']), int(meta['mip_max_level']), int(meta['endianness'])
    sw = lambda b: apf_inner._endian_swap(b, endian)
    g = img.convert('L')
    lv = [g] + [g.resize((max(W >> L, 1), max(H >> L, 1)), Image.LANCZOS) for L in range(1, levels + 1)]
    def tile(a, pitch):
        a = np.asarray(a, np.uint8); h, w = a.shape
        out = bytearray(4096 * max(1, -(-pitch * max(h, 32) // 4096)))
        lin = sw(a.tobytes())
        for y in range(h):
            for x in range(w):
                out[apf_inner._tiled_2d_offset(x, y, pitch, 0)] = lin[y * w + x]
        return bytes(out)
    base = tile(lv[0], max(W, 32))[:int(meta['vc_base_data_length'])]
    log2w, log2h = int(math.log2(W)), int(math.log2(H))
    packed_base = max(min(log2w, log2h) - 4, 0)
    mips = bytearray()
    for L in range(1, levels + 1):
        if L < packed_base:
            mips += tile(lv[L], max(W >> L, 32))
            continue
        tail = np.zeros((32, 32), np.uint8)
        for M in range(packed_base, levels + 1):
            pm = M - packed_base
            if pm >= 3:
                break
            a = np.array(lv[M], np.uint8); off = 16 >> pm
            if log2w > log2h:
                tail[off:off + a.shape[0], 0:a.shape[1]] = a
            else:
                tail[0:a.shape[0], off:off + a.shape[1]] = a
        mips += tile(tail, 32)
        break
    ml = int(meta['vc_mip_data_length'])
    assert len(mips) <= ml, (len(mips), ml)
    out = bytearray(block1)
    out[base_at:base_at + len(base)] = base
    out[mip_at:mip_at + len(mips)] = mips
    return bytes(out), meta
