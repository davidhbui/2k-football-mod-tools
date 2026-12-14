"""GS3: move Federals' floodlight glow sprites onto Gillette's sideline light trusses (README hard rules 2 and 3).

Federals' glows: |lights and lights12 (364 + 364 sprites; hierarchy of identity transforms, so raw positions are
world) + 103 one-sprite nodes pPlane387..489.  831 sprites, 831 lens-flare records (FIXUPLIGHTFLARES table, one per
sprite, in sprite order with a few coincident duplicates), 4 lightbank markers.

A sprite = 4 consecutive vertices: POSITION0 corners, TEXCOORD1 centre, NORMAL0 facing (snorm 10:10:10); TEXCOORD0
corner UVs are left alone.  Material 12 sprites are the glows (758): spread in two rows along each truss's lamp strip.
Material 10 / 11 sprites (73, small coloured / dark flare quads) are parked zero-size 1 m behind the strip.
Every flare record follows the sprite it sat on; the 4 lightbank markers go to the truss quarter points.
"""
from __future__ import annotations

import struct
import numpy as np

GLOW_MAT = 12
HALF = 200.0           # sprite half size (cm); visible glow ~0.21 x half (README section 6) -> ~0.4 m lamps
PARK = 100.0           # cm behind the lamp strip
TILT = 0.45            # lamps aim down at the field: face = inward + (0, -TILT, 0), normalised
FLARE_MARKER = 'FIXUPLIGHTFLARES_MARKER'.encode('utf-16-be')


def snorm1010(v):
    q = [int(round(max(-1.0, min(1.0, c)) * 511)) & 0x3FF for c in v]
    return q[0] | (q[1] << 10) | (q[2] << 20)


def is_glow_node(name):
    return name in ('|lights', 'lights12') or name.startswith('pPlane')


def sprites(buf, sc):
    """[(node, first vertex, material)] in node order, and the decl offsets per node."""
    out = []
    for n in sc['nodes']:
        if not n['meshes'] or not is_glow_node(n['name']):
            continue
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + k * 0x30)
            assert w[5] % 4 == 0 and w[6] % 4 == 0
            for v in range(w[5], w[5] + w[6], 4):
                out.append((n, v, w[8]))
    return out


def flare_table(buf):
    raw = bytes(buf)
    i = raw.find(FLARE_MARKER)
    assert i >= 0
    o = (i + len(FLARE_MARKER) + 2 + 15) // 16 * 16
    n = struct.unpack_from('>I', raw, o)[0]
    base = o + 16
    for k in range(n):
        assert struct.unpack_from('>fI', raw, base + k * 32 + 12) == (1.0, 2), 'flare record layout'
    return base, n


def lightbank_markers(buf):
    raw = bytes(buf)
    a = np.frombuffer(raw[:len(raw) // 4 * 4], '>u4').astype(np.int64)
    pos = np.arange(len(a), dtype=np.int64) * 4
    out = []
    for k in range(8):
        so = raw.find(f'lightbank{k}markerShape'.encode('utf-16-be') + b'\0\0')
        if so < 0:
            break
        hit = np.where(pos + a - 1 == so)[0]
        assert len(hit) == 1
        p = int(hit[0]) * 4
        t, c = p - 0x10, p + 0x20
        tv, cv = struct.unpack_from('>4f', raw, t), struct.unpack_from('>4f', raw, c)
        assert tv[3] == 1.0 and cv[3] == 0.0 and tv[:3] == cv[:3]
        out.append((t, c))
    return out


def targets(rows, count):
    """`count` sprite placements (centre cm, right, up, face) spread over the lamp rows: 2 rows per strip."""
    lines = []
    for r in rows:
        L = np.array(r['line'], float) * 100.0
        IN = np.array(r['inward'], float)
        seg = np.linalg.norm(np.diff(L, axis=0), axis=1)
        lines.append((L, IN, np.concatenate([[0], np.cumsum(seg)]), r['h'] * 100.0))
    tot = sum(x[2][-1] for x in lines)
    per = [int(round(count * x[2][-1] / tot)) for x in lines]
    per[-1] = count - sum(per[:-1])
    out = []
    for (L, IN, cum, h), m in zip(lines, per):
        cols = (m + 1) // 2
        for i in range(m):
            col, row = i // 2, i % 2
            s = (col + 0.5) / cols * cum[-1]
            j = min(np.searchsorted(cum, s) - 1, len(L) - 2); j = max(j, 0)
            f = (s - cum[j]) / max(cum[j + 1] - cum[j], 1e-6)
            c = L[j] + (L[j + 1] - L[j]) * f
            right = (L[j + 1] - L[j]) / max(np.linalg.norm(L[j + 1] - L[j]), 1e-6)
            inward = IN[j] / np.linalg.norm(IN[j])
            face = inward + np.array([0, -TILT, 0]); face /= np.linalg.norm(face)
            c = c + np.array([0, (row - 0.5) * h * 0.5, 0]) + inward * 15.0
            up = np.cross(right, face); up /= np.linalg.norm(up)
            if up[1] < 0:
                up = -up
            out.append((c, right, up, face))
    return out, per


def place(buf, sc, rows, allowed, touched):
    orig = bytes(buf)
    spr = sprites(orig, sc)
    decl = {}
    for n, _, _ in spr:
        decl[n['index']] = {d['indexed_semantic']: d['byte_offset'] for d in n['vertex_declarations']}

    def voff(n, v):
        st = n['meshes'][0]['streams'][0]
        return st['start'] + v * st['stride']
    old_centre = np.array([struct.unpack_from('>3f', orig, voff(n, v) + decl[n['index']]['TEXCOORD1']) for n, v, _ in spr])
    glows = [i for i, (_, _, m) in enumerate(spr) if m == GLOW_MAT]
    others = [i for i, (_, _, m) in enumerate(spr) if m != GLOW_MAT]
    tg, per = targets(rows, len(glows))
    new_centre = old_centre.copy()
    for i, (c, right, up, face) in zip(glows, tg):
        n, v, _ = spr[i]; dc = decl[n['index']]
        r_, u_ = right * HALF, up * HALF
        for q, P in enumerate((c + r_ - u_, c - r_ - u_, c + r_ + u_, c - r_ + u_)):
            o = voff(n, v + q)
            struct.pack_into('>3f', buf, o + dc['POSITION0'], *P)
            struct.pack_into('>3f', buf, o + dc['TEXCOORD1'], *c)
            struct.pack_into('>I', buf, o + dc['NORMAL0'], snorm1010(face))
        new_centre[i] = c
    for j, i in enumerate(others):            # parked: zero size, 1 m behind a lamp
        c, right, up, face = tg[(j * 7) % len(tg)]
        c = c - face * PARK
        n, v, _ = spr[i]; dc = decl[n['index']]
        for q in range(4):
            o = voff(n, v + q)
            struct.pack_into('>3f', buf, o + dc['POSITION0'], *c)
            struct.pack_into('>3f', buf, o + dc['TEXCOORD1'], *c)
            struct.pack_into('>I', buf, o + dc['NORMAL0'], snorm1010(face))
        new_centre[i] = c
    for n, v, _ in spr:
        a = voff(n, v)
        allowed.append((a, a + 4 * n['meshes'][0]['streams'][0]['stride']))
        touched.add(n['index'])
    # flare records follow their sprites (unique greedy match on the original centres)
    base, nf = flare_table(orig)
    F = np.array([struct.unpack_from('>3f', orig, base + k * 32) for k in range(nf)])
    free = list(range(len(spr)))
    used = np.zeros(len(spr), bool)
    moved = 0
    for k in range(nf):
        d = np.linalg.norm(old_centre - F[k], axis=1)
        d[used] = np.inf
        i = int(np.argmin(d))
        assert d[i] < 1.0, ('flare record without a sprite', k, d[i])
        used[i] = True
        struct.pack_into('>3f', buf, base + k * 32, *new_centre[i])
        allowed.append((base + k * 32, base + k * 32 + 12))
        moved += 1
    # lightbank markers -> quarter points of the two trusses
    marks = lightbank_markers(orig)
    pts = []
    for r in rows:
        L = np.array(r['line'], float) * 100.0
        pts += [L[len(L) // 4], L[(3 * len(L)) // 4]]
    for k, (t, c) in enumerate(marks):
        x, y, z = pts[k % len(pts)]
        struct.pack_into('>4f', buf, t, x, y, z, 1.0)
        struct.pack_into('>4f', buf, c, x, y, z, 0.0)
        allowed += [(t, t + 16), (c, c + 16)]
    return {'sprites': len(spr), 'glows': len(glows), 'parked': len(others), 'per_truss': per,
            'flares_moved': moved, 'lightbanks': len(marks), 'half_cm': HALF}
