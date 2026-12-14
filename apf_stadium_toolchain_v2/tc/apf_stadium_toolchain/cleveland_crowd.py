"""Generate a crowdanchor (CDAN) file that seats the crowd on Cleveland's rows.

CDAN layout (big-endian), learned from the Firebird file:
  0x00 u32 seat count (46,988)   0x04 u32 section count (118)
  0x08 u32 9                     0x0C self-relative pointer to the seat table
  0x10 sections, 0x70 bytes each:
       4 x vec4 corners (x, y, z, section index); c0->c1 = back->front (toward
       the field), c1->c2 = along the row
       vec4 centre (x, y, z, radius)
       u32 w0 (copied), u32 first seat index, u32 seat count, u32 type (0-7)
       16 bytes flags (copied)
  seat table, 32 bytes per seat: x, y, z, type + random fraction,
       2 x random 0-1, 2 x random 0-64 (all but x, y, z copied from Firebird seats)
Seat count and section count are kept, so the file length is unchanged.
"""
import struct, math
import numpy as np
import cleveland_model as cm

import os
SRC = os.environ.get('CLE_CDAN_TEMPLATE', '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/outer_0014/crowdanchor.CDAN.part0.bin')
CROWD_W = float(os.environ.get('CLE_CROWD_W', '50'))
OUT = os.environ.get('CLE_CROWD_OUT', 'cleveland_crowd.cdan.bin')
SHADE = os.environ.get('CLE_CROWD_SHADE')
LIT_UV = tuple(float(v) for v in os.environ['CLE_CROWD_LITUV'].split(',')) if os.environ.get('CLE_CROWD_LITUV') else None


def parse(d):
    n_seats, n_sec, nine, ptr = struct.unpack_from('>4I', d, 0)
    base = 0x0C + ptr - 1
    seats = np.frombuffer(d[base:base + n_seats * 32], '>f4').reshape(n_seats, 8).astype(np.float64)
    secs = []
    for i in range(n_sec):
        o = 0x10 + i * 0x70
        w = struct.unpack_from('>4I', d, o + 80)
        secs.append({'w0': w[0], 'first': w[1], 'count': w[2], 'type': w[3], 'flags': d[o + 96:o + 112]})
    return n_seats, n_sec, nine, base, seats, secs


def row_cuts(a, b, L):
    """Seat sections along one merged piece, the same cut the seat sweep uses (cleveland_model.sweep)."""
    nsec = max(1, int(round(L / cm.SECTION_W)))
    out = []
    for k in range(nsec):
        t0 = k / nsec + min(cm.AISLE_W / L, 0.4 / nsec)
        t1 = (k + 1) / nsec
        out.append((t0, t1))
    return out


def candidate_sections(p=cm.PARAMS):
    """(corners, seat positions) per stretch of seating, in game coords.  WM20: one spectator spot per seat,
    on the seat pan (same rows, sections and aisles as the seat geometry; cross aisles are skipped)."""
    out = []
    tabs = cm.deck_tables(p)

    def deck(table, tread, piece_list):
        for (a, na), (b, nb) in cm.merge_straight(piece_list):
            a, b, na, nb = np.array(a), np.array(b), np.array(na), np.array(nb)
            pts = []
            rows = [r for r in table if r[3]]
            for k, d, y, _ in rows:
                dc = d + tread - 45.0                 # seat pan centre (pan spans sd-40..sd, sd = d + tread - 25)
                A = cm.at(a, na, dc); B = cm.at(b, nb, dc)
                spans, L = cm.seat_spans(tuple(a), tuple(na), tuple(b), tuple(nb), d + tread - 25.0, y)
                for t0, t1 in spans:
                    span = (t1 - t0) * L
                    ns = max(1, int(round(span / p["SEAT_W"])))
                    for s_ in range(ns):
                        t = t0 + (t1 - t0) * (s_ + 0.5) / ns
                        q = A + (B - A) * t
                        pts.append((q[0], y + 10.0, q[1]))
            d0 = rows[0][1]; dback = rows[-1][1] + tread
            y0, yb = rows[0][2], rows[-1][2]
            c0 = cm.at(a, na, dback); c1 = cm.at(a, na, d0); c2 = cm.at(b, nb, d0); c3 = cm.at(b, nb, dback)
            corners = [(c0[0], yb, c0[1]), (c1[0], y0, c1[1]), (c2[0], y0, c2[1]), (c3[0], yb, c3[1])]
            out.append((np.array(corners), np.array(pts)))

    cm.build(p)                       # fills cm.TUNNELS (bleacher tunnel holes)
    pieces = cm.grandstand_path(p)
    deck(tabs["lower"][0], p['L_TREAD'], pieces)
    deck(tabs["upper"][0], p['U_TREAD'], pieces)
    deck(tabs["bleach"][0], p['B_TREAD'], cm.bleacher_path(p, p['B_GAP']))
    deck(cm.ext_geometry(p)[4], p['L_TREAD'], cm.ext_pieces(p))      # WM34 field-level extension
    # WM82: the single row of black seats on the luxury-box balcony (pan centre at U_FRONT_D + 80 cm)
    deck([(1, p['U_FRONT_D'] + 25.0, p['U_FRONT_Y'] - p['LUX_H'], True)], 100.0, pieces)
    return out


def orient(corners):
    """Make c0->c1 point toward the field and c1->c2 run along the row like retail."""
    c0, c1, c2, c3 = corners
    fwd = c1 - c0
    along = c2 - c1
    want = np.array([fwd[2], 0.0, -fwd[0]])       # retail handedness: along = (fwd_z, -fwd_x)
    if np.dot(along[[0, 2]], want[[0, 2]]) < 0:
        corners = np.array([c3, c2, c1, c0])
    return corners


def quad_t(c0, c1, c2, c3, pts):
    """For each point, the t in [0,1] of the line from c1+(c2-c1)t (front) to c0+(c3-c0)t (back) through it."""
    if not len(pts):
        return np.zeros(0)
    ts = np.linspace(0.0, 1.0, 401)
    F = c1[[0, 2]] + (c2 - c1)[[0, 2]] * ts[:, None]; Bk = c0[[0, 2]] + (c3 - c0)[[0, 2]] * ts[:, None]
    D = Bk - F                                                   # (T,2)
    P = pts[:, [0, 2]]
    cr = D[None, :, 0] * (P[:, None, 1] - F[None, :, 1]) - D[None, :, 1] * (P[:, None, 0] - F[None, :, 0])
    s0 = np.sign(cr[:, :1])
    ch = np.argmax(np.sign(cr) != s0, axis=1)                    # first sign change
    ch = np.where((np.sign(cr) != s0).any(1), ch, np.where(np.abs(cr[:, 0]) < np.abs(cr[:, -1]), 0, len(ts) - 1))
    return ts[np.clip(ch, 0, len(ts) - 1)]


def build_cdan(seed=1993):
    src = open(SRC, 'rb').read()
    n_seats, n_sec, nine, base, oseats, osecs = parse(src)
    rng = np.random.default_rng(seed)
    cands = candidate_sections()
    # exactly n_sec sections: split the biggest (by seat rows) until we reach n_sec
    while len(cands) < n_sec:
        k = max(range(len(cands)), key=lambda i: len(cands[i][1]))
        corners, pts = cands.pop(k)
        c0, c1, c2, c3 = corners
        # split along the row at the seats' median, so each half keeps the seats inside its quad
        a2 = (c2 - c1)[[0, 2]]; a3 = (c3 - c0)[[0, 2]]
        tt = quad_t(c0, c1, c2, c3, pts)          # WM51: exact position along the section (fanned end pieces)
        t = float(np.clip(np.median(tt), 0.15, 0.85)) if len(pts) else 0.5
        m12 = c1 + (c2 - c1) * t; m03 = c0 + (c3 - c0) * t
        side = tt < t
        cands[k:k] = [(np.array([c0, c1, m12, m03]), pts[side]), (np.array([m03, m12, c2, c3]), pts[~side])]
    def joined(i):
        return np.allclose(cands[i][0][3], cands[i + 1][0][0], atol=1) and np.allclose(cands[i][0][2], cands[i + 1][0][1], atol=1)
    while len(cands) > n_sec:            # merge the two smallest touching neighbours
        k = min((i for i in range(len(cands) - 1) if joined(i)), key=lambda i: len(cands[i][1]) + len(cands[i + 1][1]))
        (ca, pa), (cb, pb) = cands[k], cands[k + 1]
        cands[k:k + 2] = [(np.array([ca[0], ca[1], cb[2], cb[3]]), np.vstack([pa, pb]))]
    total = sum(len(p) for _, p in cands)
    # WM20: one spectator spot per real seat.  If the model has fewer seats than the template file, the header's
    # seat count is lowered (sections stay consistent; the unused tail of the table is zeroed).  With more seats
    # than the template, a random subset is kept.
    n_template = n_seats
    n_seats = min(n_seats, total)
    keep = np.sort(rng.choice(total, n_seats, replace=False))
    owner = np.concatenate([np.full(len(p), i, dtype=int) for i, (_, p) in enumerate(cands)])
    allpts = np.vstack([p for _, p in cands])
    sel_owner = owner[keep]; sel_pts = allpts[keep]
    # donors: pair our sections with Firebird sections of similar size
    our_counts = np.bincount(sel_owner, minlength=n_sec)
    donor_order = sorted(range(n_sec), key=lambda i: osecs[i]['count'])
    ours_order = sorted(range(n_sec), key=lambda i: our_counts[i])
    donor = dict(zip(ours_order, donor_order))
    out = bytearray(src[:0x10])
    struct.pack_into('>I', out, 0, n_seats)
    seat_rows = []
    first = 0
    sec_bytes = bytearray()
    for i, (corners, _) in enumerate(cands):
        corners = orient(corners.astype(np.float64))
        pts = sel_pts[sel_owner == i]
        dn = osecs[donor[i]]
        cnt = len(pts)
        cen = corners.mean(0)
        rad = float(np.linalg.norm(corners - cen, axis=1).max())
        ref = pts if len(pts) else corners.mean(0)[None]
        v = np.array([-ref[:, 0], -ref[:, 2]]); v /= np.linalg.norm(v, axis=0)   # toward field centre (model coords)
        vm = v.mean(1)
        stype = int(round((math.degrees(math.atan2(vm[0], vm[1])) % 360) / 45)) % 8
        for c in corners:
            sec_bytes += struct.pack('>4f', c[0] + cm.FIELD_X, c[1], c[2], float(i))
        sec_bytes += struct.pack('>4f', cen[0] + cm.FIELD_X, cen[1], cen[2], rad)
        sec_bytes += struct.pack('>4I', dn['w0'], first, cnt, stype)
        sec_bytes += osecs[i]['flags']      # tool-export bookkeeping; kept per position
        # per-seat extras copied from random Firebird seats; col3 = type + that seat's fraction
        pick = rng.integers(0, n_template, cnt)
        extra = oseats[pick, 3:8].copy()
        extra[:, 0] = stype + (extra[:, 0] % 1.0)
        if LIT_UV is not None:                    # WM59: cols 4,5 = lightmap (stadium_aovis) uv -> one fully lit texel
            extra[:, 1], extra[:, 2] = LIT_UV
        if SHADE and cnt:                         # WM75: each seat's own sun / sky visibility (head height)
            import cle_shade
            uvs = cle_shade.lm_uv(np.asarray(pts, float)[:, :3] + np.array([0.0, 90.0, 0.0]), None, SHADE, role='crowd')
            extra[:, 1], extra[:, 2] = uvs[:, 0], uvs[:, 1]
        for q, e in zip(pts, extra):
            seat_rows.append((q[0] + cm.FIELD_X, q[1], q[2], *e))
        first += cnt
    assert first == n_seats and len(sec_bytes) == n_sec * 0x70
    out += sec_bytes
    out += src[len(out):base]                       # anything between sections and seats (padding)
    out += np.array(seat_rows, dtype='>f4').tobytes()
    out += b'\0' * (base + n_template * 32 - len(out))   # unused seat slots (fewer seats than the template)
    out += src[len(out):]                           # tail padding
    assert len(out) == len(src)
    return bytes(out), cands


if __name__ == '__main__':
    data, cands = build_cdan()
    open(OUT, 'wb').write(data)
    n, s, _, base, seats, secs = parse(data)
    ok = all(((seats[x['first']:x['first'] + x['count'], [0, 2]] >= np.frombuffer(data[0x10 + i * 0x70:0x10 + i * 0x70 + 64], '>f4').reshape(4, 4)[:, [0, 2]].min(0) - 5)).all()
             for i, x in enumerate(secs))
    print('seats', n, 'sections', s, 'len', len(data), 'seats inside their sections (lower bound check):', ok)
    print('seat y range', seats[:, 1].min().round(), seats[:, 1].max().round(), 'x', seats[:, 0].min().round(), seats[:, 0].max().round())
