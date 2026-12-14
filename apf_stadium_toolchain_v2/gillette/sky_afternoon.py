#!/usr/bin/env python3
"""SK1 (user: an orange sunset sky for a whole 4:25 game makes no sense): the Federals afternoon skies get the day
skies (same part sizes) -- sky_federals_afternoon_{dry,rain,snow}.iff <- sky_federals_day_{...} 'sky' SCNE parts."""
from __future__ import annotations
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE.parent / 'tc' / 'apf_stadium_toolchain'), str(HERE)]
import apf_pkg_build as B  # noqa


def build(index_0a: Path):
    res = []
    for w in ('dry', 'rain', 'snow'):
        src, dst = f'sky_federals_day_{w}.iff', f'sky_federals_afternoon_{w}.iff'
        _, rs, _, bs = B.read_source(index_0a, src)
        _, rd, _, bd = B.read_source(index_0a, dst)
        sw = {}
        for part in (0, 1):
            b, o, n = B.part_location(rs, 'sky', 'SCNE', part)
            b2, o2, n2 = B.part_location(rd, 'sky', 'SCNE', part)
            assert n == n2
            sw[('sky', 'SCNE', part)] = bs[b][o:o + n]
        pkg, rep = B.build_package(index_0a, dst, sw)
        B.verify_package(pkg, index_0a, dst, sw)
        res.append((w, dst, pkg, rep))
    return res
