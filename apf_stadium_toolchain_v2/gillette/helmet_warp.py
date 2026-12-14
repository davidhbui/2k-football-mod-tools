#!/usr/bin/env python3
"""HM: reshape APF 2K8's helmet toward a modern NFL shell (Riddell SpeedFlex-style silhouette), same topology.

Scene: global.iff / helmet_00 SCNE.  Nodes: helmet_hi (shell, logo carrier, stickers, pads), helmet_lo, 30 face-
mask cages, a visor.  Every vertex is snorm16 x 4 with a per-node quantisation box (declaration +0x10 centre,
+0x20 scale); POSITION.w is a per-side decal flag, NORMAL.w / TANGENT.w carry U / V -- the .w words are never touched.

One smooth space warp is applied to EVERY node, so the logo carrier and stickers (whose vertices sit exactly on
shell vertices) stay flush and the facemasks stay attached.  Normals go through the warp's inverse-transpose
Jacobian, tangents through the Jacobian.  Each node's box is refitted to its new extent; its bounding sphere too.
The warp only ever moves the shell outward from the head (checked), so no head can poke through.

Helmet frame (cm): x lateral, y up (crown ~ +18.9, chin ~ -9), z forward (face ~ +14.7, back ~ -11.2).
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools')]
import apf_scene                                           # noqa: E402
from apf_scne_mesh_writer import bounding_sphere            # noqa: E402

HEAD = np.array([0.0, 4.0, 1.5])     # approximate head centre inside the shell (cm)

# warp parameters (cm / ratios); HM1 = a first, moderate pass for the user to judge in game
W = dict(
    scale=1.06,               # whole helmet a little bigger (modern shells are larger)
    stretch_z=1.06,           # and longer front-to-back
    crown_rise=1.0,           # taller crown
    rear_flare=2.4,           # occipital lip at the lower back, pushed back and out
    rear_drop=1.2,
    bumper=1.6,               # forehead bumper pushed forward
    jaw_down=2.4,             # longer jaw flaps: down and forward along the lower sides
    jaw_fwd=1.8,
    ridge=0.45,               # raised centre ridge over the crown
)


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def warp(p, w=W):
    p = np.atleast_2d(np.asarray(p, float))
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    q = HEAD + (p - HEAD) * w['scale']
    q[:, 2] = HEAD[2] + (q[:, 2] - HEAD[2]) * w['stretch_z']
    # crown rise: top region up
    top = smooth((y - 8.0) / 10.0)
    q[:, 1] += w['crown_rise'] * top
    # centre ridge over the crown: narrow band |x| < 3, top half
    band = np.exp(-(x / 2.2) ** 2) * smooth((y - 6.0) / 8.0)
    q[:, 1] += w['ridge'] * band
    # rear flare: back (z < -3) and low (y < 6)
    rear = smooth((-z - 3.0) / 8.0) * smooth((6.0 - y) / 9.0)
    q[:, 2] -= w['rear_flare'] * rear
    q[:, 1] -= w['rear_drop'] * rear * smooth((2.0 - y) / 8.0)
    # front bumper: forehead (z > 7, 3 < y < 15)
    fore = smooth((z - 7.0) / 6.0) * smooth((y - 3.0) / 3.0) * smooth((15.0 - y) / 4.0)
    q[:, 2] += w['bumper'] * fore
    # jaw flaps: lower sides (y < 1, |x| > 6, z > -3)
    jaw = smooth((1.0 - y) / 8.0) * smooth((np.abs(x) - 6.0) / 4.0) * smooth((z + 3.0) / 6.0)
    q[:, 1] -= w['jaw_down'] * jaw
    q[:, 2] += w['jaw_fwd'] * jaw
    return q


def jacobian(p, eps=0.01):
    J = np.zeros((len(p), 3, 3))
    for i in range(3):
        d = np.zeros(3); d[i] = eps
        J[:, :, i] = (warp(p + d) - warp(p - d)) / (2 * eps)
    return J


def _decl(n, sem):
    return [d for d in n['vertex_declarations'] if d['indexed_semantic'] == sem][0]


def snorm(v):
    return np.clip(np.rint(np.clip(v, -1, 1) * 32767), -32767, 32767).astype(np.int64)


def apply(buf: bytes):
    """Return (new bytes, report, allowed byte ranges)."""
    sc = apf_scene.parse_scene_system_part(buf, outer_index=0, inner_index=0, capture_geometry=True)
    out = bytearray(buf)
    allowed, rep = [], {}
    for n in sc['nodes']:
        if not n['meshes']:
            continue
        m = n['meshes'][0]; st = m['streams'][0]; V = m['vertex_count']; S = st['stride']
        pd, nd, td = _decl(n, 'POSITION0'), _decl(n, 'NORMAL0'), _decl(n, 'TANGENT0')
        assert pd['format_name'] == nd['format_name'] == td['format_name'] == 'snorm16x4'
        raw = np.frombuffer(buf, np.uint8, V * S, st['start']).reshape(V, S)
        def col(off):
            return np.ascontiguousarray(raw[:, off:off + 8]).view('>i2').astype(float)
        Pq, Nq, Tq = col(pd['byte_offset']), col(nd['byte_offset']), col(td['byte_offset'])
        c0 = np.array(pd['vector_10'][:3]); s0 = np.array(pd['vector_20'][:3])
        P = c0 + Pq[:, :3] / 32767.0 * s0
        P2 = warp(P)
        # outward-only check (relative to the head centre)
        r0 = np.linalg.norm(P - HEAD, axis=1); r1 = np.linalg.norm(P2 - HEAD, axis=1)
        assert (r1 >= r0 - 1e-3).all(), (n['name'], float((r1 - r0).min()))
        J = jacobian(P)
        Jit = np.linalg.inv(J).transpose(0, 2, 1)
        N = Nq[:, :3] / 32767.0; T = Tq[:, :3] / 32767.0
        N2 = np.einsum('vij,vj->vi', Jit, N); T2 = np.einsum('vij,vj->vi', J, T)
        N2 /= np.maximum(np.linalg.norm(N2, axis=1, keepdims=True), 1e-9)
        T2 /= np.maximum(np.linalg.norm(T2, axis=1, keepdims=True), 1e-9)
        keep_n0 = np.linalg.norm(N, axis=1) < 1e-6          # zero normals stay zero
        N2[keep_n0] = 0; T2[np.linalg.norm(T, axis=1) < 1e-6] = 0
        lo, hi = P2.min(0), P2.max(0)
        c1 = (lo + hi) / 2
        s1 = np.full(3, float(np.max(hi - c1)) * 1.002 + 0.01)
        newP = snorm((P2 - c1) / s1)
        for i in range(V):
            o = st['start'] + i * S
            struct.pack_into('>3h', out, o + pd['byte_offset'], *newP[i])
            struct.pack_into('>3h', out, o + nd['byte_offset'], *snorm(N2[i]))
            struct.pack_into('>3h', out, o + td['byte_offset'], *snorm(T2[i]))
        allowed.append((st['start'], st['start'] + V * S))
        struct.pack_into('>3f', out, pd['offset'] + 0x10, *c1)
        struct.pack_into('>3f', out, pd['offset'] + 0x20, *s1)
        allowed += [(pd['offset'] + 0x10, pd['offset'] + 0x1C), (pd['offset'] + 0x20, pd['offset'] + 0x2C)]
        c, r = bounding_sphere(P2)
        f = n['offset']
        struct.pack_into('>f', out, f + 0x10, float(r))
        struct.pack_into('>3f', out, f + 0x30, *c)
        allowed += [(f + 0x10, f + 0x14), (f + 0x30, f + 0x3C)]
        rep[n['name']] = {'vertices': V, 'old_box': [list(map(float, c0)), float(s0[0])],
                          'new_box': [list(map(float, c1)), float(s1[0])], 'max_move_cm': float(np.linalg.norm(P2 - P, axis=1).max())}
    return bytes(out), rep, allowed


def verify(orig, new, allowed):
    a = np.frombuffer(orig, np.uint8); b = np.frombuffer(new, np.uint8)
    diff = np.nonzero(a != b)[0]
    mask = np.zeros(len(a), bool)
    for lo, hi in allowed:
        mask[lo:hi] = True
    return int(len(diff)), int((~mask[diff]).sum())


if __name__ == '__main__':
    src = Path('/tmp/gs/helm/helmet_00.scne.bin').read_bytes()
    new, rep, allowed = apply(src)
    print('changed / outside allowed:', verify(src, new, allowed))
    for k in ('helmet_hi', 'helmet_lo', 'cage_01_grp', 'visor_hi_grp'):
        print(k, rep[k])
    Path('/tmp/gs/helm/helmet_00_HM1.scne.bin').write_bytes(new)
