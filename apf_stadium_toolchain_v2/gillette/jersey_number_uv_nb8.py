#!/usr/bin/env python3
"""NB4 (user: wider jersey number area).  The player meshes (global.iff 'player' hi, 'player_lo') carry their UV
in the 4th short of NORMAL0 (u * 16384) and TANGENT0 (v * 16384) -- not a TEXCOORD stream, which is why NB3's
position edit looked like a no-op.  The number panel (last draw) spans u 0..1 across ~31 model units with the
digits laid out by the shader inside that u range.  Squeezing u about 0.5 by 1/WIDEN makes the whole number
(both digits and the gap between them) WIDEN times wider on the same panel -- no digit overlap.  Only the u
shorts of that draw change."""
from __future__ import annotations
import struct, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE.parent / 'tc' / 'apf_stadium_toolchain'), str(HERE)]
import apf_pkg_build as B, apf_scene  # noqa

WIDEN = 1.45        # NB6 (user: a tiny bit too wide at 1.6)
NAME_WIDEN = 1.2    # NB6 (user: stretch the name plate text)
# NB7 (user photo of MAYE 10): taller numbers (about the panel centre, using its spare v room -0.1..1.1) and a
# taller name growing upward from its baseline (the plate's v runs -0.51..1.22; text bottom stays at v 1)
TALL, TALL_C = 1.0, 0.5          # NB8 (user: 1.18 cut the numbers off)
NAME_TALL, NAME_ANCHOR = 1.0, 1.0   # NB8 (user: fixed name height -- 1.4 fell off the jersey)


def patch(d, widen=WIDEN, back=1, out=None, tall=1.0, anchor=0.5):
    """back=1: the number panel (last draw); back=2: the name plate (the draw before it)."""
    out = bytearray(d) if out is None else out
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]
    s1 = m['streams'][1]; assert s1['stride'] == 24
    w = struct.unpack_from('>12I', d, n['draw_record_offset'] + (n['draw_record_count'] - back) * 0x30)
    rep = []
    for v in range(w[5], w[5] + w[6]):
        o = s1['start'] + v * 24 + 6
        u = struct.unpack_from('>h', d, o)[0] / 16384.0
        u2 = 0.5 + (u - 0.5) / widen
        struct.pack_into('>h', out, o, int(round(u2 * 16384)))
        if tall != 1.0:
            ov = s1['start'] + v * 24 + 14
            vv = struct.unpack_from('>h', d, ov)[0] / 16384.0
            struct.pack_into('>h', out, ov, int(round((anchor + (vv - anchor) / tall) * 16384)))
        rep.append(u)
    return bytes(out), (w[8], w[6], round(min(rep), 3), round(max(rep), 3))


def build(index_0a: Path, widen=WIDEN):
    name = 'global.iff'
    e, rec, raw, blocks = B.read_source(index_0a, name)
    sw, info = {}, {}
    for scn in ('player', 'player_lo'):
        b, o, ln = B.part_location(rec, scn, 'SCNE', 0)
        src = blocks[b][o:o + ln]
        new, r = patch(src, widen, tall=TALL, anchor=TALL_C)
        new, r2 = patch(src, NAME_WIDEN, back=2, out=bytearray(new), tall=NAME_TALL, anchor=NAME_ANCHOR)
        sw[(scn, 'SCNE', 0)] = new; info[scn] = (r, r2)
    pkg, rep = B.build_package(index_0a, name, sw)
    B.verify_package(pkg, index_0a, name, sw)
    rep['uv'] = info
    return pkg, rep


if __name__ == '__main__':
    pkg, r = build(Path(sys.argv[1]))
    Path(sys.argv[2]).write_bytes(pkg); print(len(pkg), r.get('changed_blocks'), r['uv'])
