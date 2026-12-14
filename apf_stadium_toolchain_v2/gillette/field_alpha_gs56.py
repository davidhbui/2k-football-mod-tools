#!/usr/bin/env python3
"""GS27 (user: the midfield logo is washed out / greenish -- make it opaque like the end zones).

The field scene ('field' SCNE in four packages, name ids below; SCNE_FINDINGS.md section 6e-SOLVED) composites its
overlay materials with a (1, 1, 1, A) float4.  Material 6 = the midfield logo quad (A 0.6 retail), material 1 =
the end zones.  This sets the listed materials' A and rebuilds the packages for the append installer.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apf_pkg_build as B   # noqa: E402

FIELD_IDS = [0x09478873, 0x2a1c6b95, 0x5f132f88, 0xde584911]
RULES = {6: 1.0, 1: 1.0, 4: 1.0, 5: 1.0, 7: 1.0, 9: 1.0}


def material_range(d, mat):
    u32 = lambda o: struct.unpack_from('>I', d, o)[0]
    mc = u32(0x30); mp = 0x38 + u32(0x38) - 1
    s = mp + mat * 0x28 + 0x20 + u32(mp + mat * 0x28 + 0x20) - 1
    e = mp + (mat + 1) * 0x28 + 0x20 + u32(mp + (mat + 1) * 0x28 + 0x20) - 1 if mat + 1 < mc else s + 0x300
    return s, e


def patch(d):
    out = bytearray(d); done = {}
    for m, a in RULES.items():
        s, e = material_range(d, m)
        hits = [o for o in range(s, e - 15, 4)
                if struct.unpack_from('>3f', d, o) == (1.0, 1.0, 1.0) and 0.05 < struct.unpack_from('>f', d, o + 12)[0] <= 1.0]
        if len(hits) != 1:
            done[m] = f'skip ({len(hits)} candidates)'
            continue
        old = struct.unpack_from('>f', d, hits[0] + 12)[0]
        struct.pack_into('>f', out, hits[0] + 12, a)
        done[m] = (round(old, 3), a)
    return bytes(out), done


def build(index_0a: Path):
    pkgs = []
    real = B.name_id
    for nid in FIELD_IDS:
        B.name_id = lambda _n, nid=nid: nid
        try:
            name = f'field_0x{nid:08x}'
            e, rec, raw, blocks = B.read_source(index_0a, name)
            hit = [(f, i) for f in rec.files if (f.name or '') == 'field' and (f.type_name or '') == 'SCNE'
                   for i in (0,)]
            if not hit:
                print(name, 'no field SCNE'); continue
            b, o, n = B.part_location(rec, 'field', 'SCNE', 0)
            new, done = patch(blocks[b][o:o + n])
            print(name, 'row', e.table_index, done)
            if new == blocks[b][o:o + n]:
                continue
            sw = {('field', 'SCNE', 0): new}
            pkg, rep = B.build_package(index_0a, name, sw)
            B.verify_package(pkg, index_0a, name, sw)
            pkgs.append((name, pkg, rep))
        finally:
            B.name_id = real
    return pkgs


if __name__ == '__main__':
    for name, pkg, rep in build(Path(sys.argv[1])):
        print(name, len(pkg), rep['changed_blocks'])
