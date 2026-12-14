"""GS3: crowd (CDAN) on Gillette's seat rows, written over Federals' crowdanchor template (README section 3, Crowd).

CDAN (big-endian): u32 seat count, u32 section count, u32 9, self-relative (+1) pointer to the seat table at 0x0C;
sections from 0x10, 0x70 bytes each: 4 corners (x, y, z, section index) -- c0 -> c1 = back/top -> front/bottom,
c1 -> c2 along the row -- then centre (x, y, z, radius), u32 w0, first seat, seat count, facing octant, 16 bytes of
flags; seat table 32 bytes per seat: x, y, z, octant + random fraction, lightmap u, v, two random 0..64.
Federals' template: 55,774 seats in 261 sections.  We keep the section count (splitting our sections along their
rows until there are 261), lower the seat count to ours, zero the unused seat slots and keep the file length.
"""
from __future__ import annotations

import math
import struct
import numpy as np

SEAT_W = 0.5
PAN_CENTRE = 0.215        # m from the pan front line to the pan centre (pan 0.12 .. 0.55 from the row front)


def _spots(row):
    """Seat spots (cm) along one row: one per 50 cm seat, on the pan centre, 10 cm above it."""
    F = np.array(row['front'], float); B = np.array(row['back'], float)
    seg = np.linalg.norm(np.diff(F, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    out = []
    for s in range(row['seats']):
        d = (s + 0.5) * cum[-1] / row['seats']
        j = min(max(np.searchsorted(cum, d) - 1, 0), len(F) - 2)
        f = (d - cum[j]) / max(seg[j], 1e-6)
        fr = F[j] + (F[j + 1] - F[j]) * f
        bk = B[j] + (B[j + 1] - B[j]) * f
        q = fr + (bk - fr) * (PAN_CENTRE / max(np.linalg.norm(bk - fr), 1e-6))
        out.append((q[0] * 100.0, (row['y'] + 0.10) * 100.0, q[2] * 100.0, d / cum[-1]))
    return out


def sections_from_rows(rows):
    """Our sections: {id: [(row, spots with along-fraction)]}, rows ordered front -> back."""
    by = {}
    for r in rows:
        by.setdefault(r['section'], []).append(r)
    out = []
    for sid in sorted(by):
        rr = sorted(by[sid], key=lambda r: r['row'])
        out.append({'rows': rr, 'lo': 0.0, 'hi': 1.0, 'spots': [s for r in rr for s in _spots(r) if True]})
    return out


def _split(sec):
    """Split a section in two along its rows at the median along-fraction of its spots."""
    t = np.array([s[3] for s in sec['spots']])
    m = float(np.clip(np.median(t), sec['lo'] + 0.15 * (sec['hi'] - sec['lo']), sec['hi'] - 0.15 * (sec['hi'] - sec['lo'])))
    a = {'rows': sec['rows'], 'lo': sec['lo'], 'hi': m, 'spots': [s for s in sec['spots'] if s[3] < m]}
    b = {'rows': sec['rows'], 'lo': m, 'hi': sec['hi'], 'spots': [s for s in sec['spots'] if s[3] >= m]}
    return a, b


def _row_point(row, f, which):
    L = np.array(row[which], float)
    seg = np.linalg.norm(np.diff(L, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    d = f * cum[-1]
    j = min(max(np.searchsorted(cum, d) - 1, 0), len(L) - 2)
    return (L[j] + (L[j + 1] - L[j]) * ((d - cum[j]) / max(seg[j], 1e-6))) * 100.0


def corners(sec):
    front, back = sec['rows'][0], sec['rows'][-1]
    yb, yf = (back['y'] + 0.1) * 100.0, (front['y'] + 0.1) * 100.0
    c0 = _row_point(back, sec['lo'], 'back'); c1 = _row_point(front, sec['lo'], 'front')
    c2 = _row_point(front, sec['hi'], 'front'); c3 = _row_point(back, sec['hi'], 'back')
    c0[1] = c3[1] = yb; c1[1] = c2[1] = yf
    return np.array([c0, c1, c2, c3])


def build(template: bytes, rows, lit_uv, seed=2026):
    n_tmpl, n_sec, nine, ptr = struct.unpack_from('>4I', template, 0)
    base = 0x0C + ptr - 1
    tseats = np.frombuffer(template[base:base + n_tmpl * 32], '>f4').reshape(n_tmpl, 8).astype(np.float64)
    tsec = [struct.unpack_from('>4I', template, 0x10 + i * 0x70 + 80) for i in range(n_sec)]
    secs = [s for s in sections_from_rows(rows) if s['spots']]
    while len(secs) < n_sec:
        k = max(range(len(secs)), key=lambda i: len(secs[i]['spots']))
        a, b = _split(secs.pop(k))
        secs[k:k] = [a, b]
    if len(secs) > n_sec:
        raise SystemExit(f'{len(secs)} crowd sections > template {n_sec}')
    total = sum(len(s['spots']) for s in secs)
    rng = np.random.default_rng(seed)
    keep = None
    if total > n_tmpl:            # more seats than the template holds: a random subset
        keep = set(rng.choice(total, n_tmpl, replace=False).tolist())
    out = bytearray(template[:0x10])
    sec_bytes = bytearray()
    seat_rows = []
    first = 0
    gi = 0
    for i, s in enumerate(secs):
        pts = []
        for sp in s['spots']:
            if keep is None or gi in keep:
                pts.append(sp)
            gi += 1
        C = corners(s)
        cen = C.mean(0)
        rad = float(np.linalg.norm(C - cen, axis=1).max())
        ref = np.array([p[:3] for p in pts]) if pts else cen[None]
        v = np.array([-ref[:, 0], -ref[:, 2]]); v /= np.linalg.norm(v, axis=0) + 1e-9
        vm = v.mean(1)
        stype = int(round((math.degrees(math.atan2(vm[0], vm[1])) % 360) / 45)) % 8
        for c in C:
            sec_bytes += struct.pack('>4f', c[0], c[1], c[2], float(i))
        sec_bytes += struct.pack('>4f', cen[0], cen[1], cen[2], rad)
        sec_bytes += struct.pack('>4I', tsec[i][0], first, len(pts), stype)
        sec_bytes += template[0x10 + i * 0x70 + 96:0x10 + i * 0x70 + 112]
        pick = rng.integers(0, n_tmpl, len(pts))
        extra = tseats[pick, 3:8].copy()
        extra[:, 0] = stype + (extra[:, 0] % 1.0)
        if callable(lit_uv):                       # GS9: per-spectator lightmap texel (gillette_shade)
            if len(pts):
                uv_ = np.asarray(lit_uv(np.array([p[:3] for p in pts], float)))
                extra[:, 1], extra[:, 2] = uv_[:, 0], uv_[:, 1]
        else:
            extra[:, 1], extra[:, 2] = lit_uv
        for p, e in zip(pts, extra):
            seat_rows.append((p[0], p[1], p[2], *e))
        first += len(pts)
    struct.pack_into('>I', out, 0, first)
    out += sec_bytes
    out += template[len(out):base]
    out += np.array(seat_rows, dtype='>f4').tobytes()
    out += bytes(base + n_tmpl * 32 - len(out))
    out += template[len(out):]
    assert len(out) == len(template)
    return bytes(out), {'seats': first, 'sections': len(secs), 'our_sections': len(sections_from_rows(rows)),
                        'template_seats': n_tmpl}
