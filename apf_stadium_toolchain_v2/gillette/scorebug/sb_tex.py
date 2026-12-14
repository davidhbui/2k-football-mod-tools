"""Write an image into a scene texture slot (no mips): DXT1/DXT5 linear or tiled, 8_8 tiled/linear."""
import sys, numpy as np
from pathlib import Path
_TC = Path(__file__).resolve().parents[2] / 'tc' / 'apf_stadium_toolchain'
sys.path[:0] = [str(_TC), str(_TC / 'tools')]
import tex_patch as TP, apf_inner


def layout(meta, data_linear, wb, hb, bpb):
    data = apf_inner._endian_swap(data_linear, int(meta['endianness']))
    if meta['tiled']:
        return TP._tile(data, wb, hb, bpb)
    pb = -(-int(meta['pitch_pixels']) // (4 if bpb in (8, 16) else 1))
    out = bytearray(int(meta['vc_base_data_length']))
    for y in range(hb):
        out[y * pb * bpb:y * pb * bpb + wb * bpb] = data[y * wb * bpb:(y + 1) * wb * bpb]
    return bytes(out)


def put(block1, scne0, tex, img, chan88=(0, 3)):
    meta, base_at, _ = TP.texture_slot(scne0, tex)
    fmt, W, H = int(meta['format']), int(meta['width']), int(meta['height'])
    assert int(meta['mip_max_level']) == 0 and img.size == (W, H)
    a = np.asarray(img.convert('RGBA'))
    if fmt in (18, 20):
        bpb = 8 if fmt == 18 else 16
        raw = layout(meta, TP.encode(a, fmt), W // 4, H // 4, bpb)
    elif fmt == 10:                    # 8_8: placement found by decoding a buffer of unique texel ids
        n = int(meta['vc_base_data_length']); ids = np.arange(n // 2)
        probe = np.stack([ids & 0xFF, ids >> 8], -1).astype(np.uint8).tobytes()
        dec = np.asarray(get(probe, scne0, tex, at=0)).astype(np.int64)
        src = dec[..., 3] | (dec[..., 0] << 8)          # decoded A = stored byte 0, L = byte 1
        word = bytearray(block1[base_at:base_at + n])
        tex_bytes = np.ascontiguousarray(a[..., list(chan88)[::-1]]).reshape(-1, 2)
        for t, w in enumerate(src.reshape(-1)):
            word[2 * w:2 * w + 2] = bytes(tex_bytes[t])
        raw = bytes(word)
        assert np.array_equal(np.asarray(get(raw, scne0, tex, at=0))[..., [0, 3]], a[..., list(chan88)])
    else:
        raise ValueError(fmt)
    n = int(meta['vc_base_data_length'])
    raw = raw[:n] + bytes(block1[base_at + len(raw):base_at + n]) if len(raw) < n else raw[:n]
    out = bytearray(block1); out[base_at:base_at + n] = raw
    return bytes(out)


def get(block1, scne0, tex, at=None):
    from PIL import Image
    meta, base_at, _ = TP.texture_slot(scne0, tex)
    sys.path.append('/sessions/affectionate-busy-carson/mnt/2k8Textures'); sys.path.append('/sessions/affectionate-busy-carson/mnt/2k-football-mod-tools/tools')
    from build_xbox_gallery import decode_base
    base_at = base_at if at is None else at
    w, h, rgba = decode_base(apf_inner, meta, bytes(block1[base_at:base_at + int(meta['vc_base_data_length'])]))
    return Image.frombytes('RGBA', (w, h), rgba)
