#!/usr/bin/env python3
"""NB3 (user: make the numbers wrap further round the jersey sides, like the helmet crest carrier work).

global.iff 'player' SCNE (hi LOD) draw 59 (material 48, 149 vertices) is the number carrier: a front and a back
panel over the torso (x +-17.3, torso x +-34).  This widens it about the centre line by WIDEN and re-seats every
moved vertex on the torso surface (draw 0) at its original height above it, so the panel follows the chest / back
curvature round toward the sides.  Only POSITION xyz of that draw's vertex range changes."""
from __future__ import annotations
import struct, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE.parent / 'tc' / 'apf_stadium_toolchain'), str(HERE)]
import apf_pkg_build as B, apf_scene  # noqa
from scipy.spatial import cKDTree

WIDEN = 1.22
LIFT = 1.2          # model units (~8 mm) off the torso so the panel's chords stay outside the curved chest / back
CARRIER_DRAW, TORSO_DRAW = 59, 0


def patch(d):
    out = bytearray(d)
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; s0 = m['streams'][0]
    pos = m['position']; C = np.array(pos['center']); S = np.array(pos['scale'])
    raw = np.frombuffer(d, '>i2', m['vertex_count'] * 4, s0['start']).reshape(-1, 4).astype(float)
    P = raw[:, :3] / 32767 * S + C
    w = lambda k: struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30)
    wc, wt = w(CARRIER_DRAW), w(TORSO_DRAW)
    car = np.arange(wc[5], wc[5] + wc[6]); tor = P[wt[5]:wt[5] + wt[6]]
    import struct as _st
    from apf_scne_mesh_writer import expand_strip
    idx = _st.unpack_from(f">{n['index_count']}H", d, n['index_offset'])
    tt = np.array([x for x in expand_strip(list(idx[wt[1]:wt[1] + wt[2]])) if len(set(x)) == 3]).reshape(-1, 3)
    tt = tt[(tt < len(P)).all(1)]
    TRI = P[tt]                                                     # torso triangles

    def surf(xy, side):
        """z of the outermost torso surface on `side` (+1 front / -1 back) straight along z at each (x, y)."""
        A, Bv, Cv = TRI[:, 0], TRI[:, 1], TRI[:, 2]
        out_z = []
        for x, y in xy:
            v0 = Bv[:, :2] - A[:, :2]; v1 = Cv[:, :2] - A[:, :2]; v2 = np.array([x, y]) - A[:, :2]
            den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
            ok = np.abs(den) > 1e-9
            l1 = np.where(ok, (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / np.where(ok, den, 1), -1)
            l2 = np.where(ok, (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / np.where(ok, den, 1), -1)
            hit = ok & (l1 >= -1e-4) & (l2 >= -1e-4) & (l1 + l2 <= 1 + 1e-4)
            z = A[hit, 2] + l1[hit] * (Bv[hit, 2] - A[hit, 2]) + l2[hit] * (Cv[hit, 2] - A[hit, 2])
            out_z.append((z.max() if side > 0 else z.min()) if len(z) else np.nan)
        return np.array(out_z)
    rep = {}
    for side in (1, -1):
        ids = car[np.sign(P[car, 2]) == side]
        if not len(ids):
            continue
        z0 = surf(P[ids, :2], side)
        off = np.where(np.isnan(z0), 0.0, P[ids, 2] - z0)
        new = P[ids].copy(); z1 = np.full(len(ids), np.nan)
        for f_ in np.linspace(WIDEN, 1.0, 12):              # widest scale that still lands on the torso
            cand = P[ids].copy(); cand[:, 0] *= f_
            zc = surf(cand[:, :2], side)
            take = np.isnan(z1) & ~np.isnan(zc)
            new[take, 0] = cand[take, 0]; z1[take] = zc[take]
        new[:, 2] = np.where(np.isnan(z1), P[ids, 2], z1 + off + side * LIFT * (np.abs(new[:, 0]) > np.abs(P[ids, 0]) + 0.01))
        for i, q in zip(ids, new):
            qq = np.clip(np.round((q - C) / S * 32767), -32767, 32767)
            struct.pack_into('>3h', out, s0['start'] + i * 8, *[int(v) for v in qq])
        rep[side] = (len(ids), round(float(np.nanmax(np.abs(off))), 3), int(np.isnan(z1).sum()))
    return bytes(out), rep


def build(index_0a: Path):
    name = 'global.iff'
    e, rec, raw, blocks = B.read_source(index_0a, name)
    b, o, ln = B.part_location(rec, 'player', 'SCNE', 0)
    new, rep = patch(blocks[b][o:o + ln])
    sw = {('player', 'SCNE', 0): new}
    pkg, r = B.build_package(index_0a, name, sw)
    B.verify_package(pkg, index_0a, name, sw)
    r['carrier'] = rep
    return pkg, r


if __name__ == '__main__':
    pkg, r = build(Path(sys.argv[1]))
    Path(sys.argv[2]).write_bytes(pkg); print(len(pkg), r.get('changed_blocks'), r['carrier'])
