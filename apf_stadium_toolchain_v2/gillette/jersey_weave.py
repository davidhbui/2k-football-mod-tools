#!/usr/bin/env python3
"""NB8 (user): swap in the jersey weave texture used on the PS3 version (2k8Textures/edits/657_weave_jersey0.png)
for weave_jersey0 in the Xbox uniform-detail package (archive row 659)."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent
TEX = Path('/sessions/affectionate-busy-carson/mnt/2k8Textures')
sys.path[:0] = [str(HERE), str(TEX), str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools')]
import apf_pkg_build as B  # noqa
import uniform_numbers as U  # noqa  (loads xbox_digit_patch / decode_base, box mips)
import apf_outer  # noqa
ROW = 659
SRC = TEX / 'edits' / '657_weave_jersey0.png'


def build(index_0a: Path, preview=None):
    arc = apf_outer.parse_archive(Path(index_0a))
    nid = [e for e in arc.entries if e.table_index == ROW][0].name_id
    real = B.name_id
    B.name_id = lambda _n: nid
    try:
        name = f'row_{ROW}'
        e, rec, raw, blocks = B.read_source(index_0a, name)
        f = [f for f in rec.files if f.name == 'weave_jersey0' and f.type_name == 'TXTR'][0]
        hp, bp = f.parts[0], f.parts[-1]
        md = U.apf_inner.parse_txtr_metadata(blocks[hp.block_index][hp.offset:hp.offset + hp.length])
        base = blocks[bp.block_index][bp.offset:bp.offset + bp.length]
        w, h, rgba = U.decode_base(U.apf_inner, md, base)
        old = Image.frombytes('RGBA', (w, h), rgba)
        new = Image.open(SRC).convert('RGBA').resize((w, h), Image.LANCZOS)
        if preview:
            c = Image.new('RGBA', (w * 2 + 4, h)); c.paste(old, (0, 0)); c.paste(new, (w + 4, 0)); c.resize(((w * 2 + 4) * 4, h * 4), Image.NEAREST).save(preview)
        sys.path.insert(0, str(HERE.parents[1] / 'tools'))
        import apf_field_art_patch as FP
        bl = int(md['vc_base_data_length'])
        enc = FP.encode_8888_base(dict(md), new.tobytes(), bl)
        # mip tail: keep the stock weave's mips (packed-mip layout not covered; the weave is a fine detail map,
        # its distant mips average to near-neutral either way)
        data = bytearray(enc + base[bl:])
        # NB31 (user: the weave only shows up close): regenerate every mip level from the new weave (box filter),
        # written through the Xenos packed-mip addressing for 8_8_8_8 (xenos_8888_mips)
        import xenos_8888_mips as X
        for loc in X.L.derive_layout_8888(md)[1:]:
            lv = new.resize((loc.width, loc.height), Image.BOX).tobytes()
            rawpx = FP._inverse_swizzle_pixels(lv, md['swizzle_components'])
            lin = b''.join(bytes(px) for px in rawpx)
            X.L.write_level(data, loc, U.apf_inner._endian_swap(lin, int(md['endianness'])))
        data = bytes(data)
        assert len(data) == len(base)
        for loc in X.L.derive_layout_8888(md)[1:]:       # read back
            back_l = U.apf_inner._endian_swap(X.L.read_level(data, loc), int(md['endianness']))
            want = FP._inverse_swizzle_pixels(new.resize((loc.width, loc.height), Image.BOX).tobytes(), md['swizzle_components'])
            assert back_l == b''.join(bytes(px) for px in want), loc.level
        w2, h2, back = U.decode_base(U.apf_inner, md, data)
        assert back == new.tobytes(), 'round trip'
        sw = {(f.name, 'TXTR', len(f.parts) - 1): data}
        pkg, rep = B.build_package(index_0a, name, sw)
        B.verify_package(pkg, index_0a, name, sw)
        rep['weave'] = (w, h, md.get('format') if isinstance(md, dict) else None)
        return pkg, rep
    finally:
        B.name_id = real


if __name__ == '__main__':
    pkg, rep = build(Path(sys.argv[1]), sys.argv[3] if len(sys.argv) > 3 else None)
    Path(sys.argv[2]).write_bytes(pkg); print(len(pkg), rep.get('changed_blocks'), rep['weave'])
