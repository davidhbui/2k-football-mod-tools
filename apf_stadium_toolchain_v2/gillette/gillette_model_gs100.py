"""GS2: Gillette Stadium (2023+), procedural model from the user's reference photos (2026-10-15).

Frame (toolchain convention): metres, Y up, field centre at the origin, +z = north end (lighthouse, big board),
+x = west sideline.  Game = model x 100 (cm), unmirrored.  Front faces are CCW seen from the side they face.

Layout read from the photos:
  * lower bowl all round (~30 rows), navy;
  * sidelines (|z| <= SIDE_Z): ribbon, club tier (~8 rows; red between the 25s, navy beyond), two glass suite
    levels, a steep upper deck (~26 rows) overhanging the suites, a white canopy with a light rack on top;
  * the upper deck wraps the south corners (horseshoe) and stops at the north corners; corners fill the gap between
    the lower bowl and the upper deck with a concourse fascia;
  * south centre: glass concourse level, the south board (164 x 41.5 ft) and the end-zone building above it;
  * north end: lower bowl only, the curved 370 x 60 ft board just above it, the 218 ft lighthouse behind.
Seats follow the donor's seat texture layout (Federals texture 68, same as Metro / Landmark): per row a seat back
(vertical, 0.5 m, v 0 -> 0.5) and a pan (horizontal, 0.4 m, v 0.5 -> 1), u = 2 per metre (one 50 cm seat per
repeat), whole seats only, u restarted at every aisle.
"""
from __future__ import annotations

import math
import numpy as np

import gillette_art as GA

P = {
    # field-wall loop (rounded rectangle): half extents and corner radius
    'wall_x': 41.0, 'wall_z': 63.0, 'wall_r': 15.0, 'wall_r_s': 11.0, 'wall_h': 1.4,
    'seg': 6.0, 'arc_k': 10,              # straights split ~every 6 m; 10 segments per corner arc at every offset
    'aisle_every': 2,                     # loop segments per seating section (aisle between sections)
    'aisle_w': 1.2,                       # aisle width (m)
    'side_z': 48.0,                       # |z| of the sideline zone (club, suites, canopy) = end of the straights
    'ntier_x': 24.0, 'upper_wrap_x_se': 36.0, 'encore_x': (25.0, 34.0), 'encore_wrap_x': 34.0, 'scorn_gap_x': 29.0,   # GS51 (user): Encore ends just past its screen, then the upper deck wraps; no corner seats under the first segment
      # GS46: Encore starts right at the board edge 'encore_wrap_x': 41.5,                      # GS24: north second tier only outside |x| > this
    'upper_wrap_x': 30.0, 'upper_wrap_x_n': 38.5,                 # GS19: corner segments with |x| >= this carry the upper deck
    'red_z': 43.0,                        # GS62: east red block goal line to goal line (calibrated photo)                        # GS18: club seats red between the 20-yard lines (photos)
    'south_centre_x': 24.0,               # |x| of the south-end centre (board building, no upper deck)
    # tiers: first-row front offset, first tread height, rise, tread depth, rows
    'lower': dict(o0=0.8, y0=1.6, R=0.36, D=0.85, N=30),
    # GS4d (user photos 2/4, 2026-10-16): the south end stand sits on a field-level glass lounge, a short tier
    # rising straight to the ribbon under the south board
    'lower_s': dict(o0=8.5, y0=5.2, R=0.42, D=0.85, N=20),    # GS41 (photo 133): stand starts behind the field lounge    # GS39 (overhead photo): rows rise to the board bottom
    'lower_ss': dict(o0=0.8, y0=4.6, R=0.42, D=0.85, N=40),   # GS39: beside the board -- up to about half its height
    'lounge_glass': (1.4, 3.4), 'lounge_recess': 1.6,   # GS29 (IG frames): pavilion right behind the field walk
    # GS55 (user wide photo): the sideline club tier is the same big tier as the corners -- starts out over the back
    # of the lower bowl at the corner ribbon height and rises to the suites (was 8 rows tucked under the suites)
    # GS62 (calibrated cameras on the user's clear photos: sightlines at the 50): club front 15 m behind the wall at
    # ~15.5 m, red top ~25 m at 27 m back; LED fascia top 28.4; upper floor 34; top rail 51.5
    'club': dict(o0=15.0, y0=15.5, R=0.6, D=0.72, N=17),
    'upper': dict(o0=30.0, y0=35.6, R=0.62, D=0.88, N=27),     # GS62: top rail 51.5 m (calibrated photo)     # GS30: back down (mezzanine removed)
    'ncorn': dict(o0=15.0, y0=15.5, R=0.6, D=0.72, N=12),
    'ncorn_b': dict(o0=15.0, y0=15.5, R=0.6, D=0.72, N=7),     # GS64: top ~19.5 m, 3.5 m clear of the board bottom   # GS62: board raised -- tier top 22.1 stays under it   # GS61: back row stays in front of / under the north board (was poking through it)
      # GS59 (clear photos): the club tier continues round the north corners to the board  # GS23 (photos 34/44/63): directly above the lower bowl, top under the board
    'scorn': dict(o0=15.0, y0=15.5, R=0.55, D=1.0, N=20),   # GS65 (calibrated sideline photo): the east club tier carries on round the SE corner to the board
    'scorn_w': dict(o0=15.0, y0=15.5, R=0.55, D=1.0, N=20),   # GS66: same as the SE corner tier (Encore sits on it)
    'mezz': dict(o0=32.0, y0=28.6, R=0.45, D=0.85, N=5),      # GS14 (model renders): narrow tier above the suites
    'cross_aisle': 2.3,                   # walkway behind the lower bowl (m)
    # GS50 (user's box-seat photo): two glass suite levels with an LED ribbon between them (was a 3 m concrete band)
    'suite_off': 27.5, 'suite_bands': [(25.1, 26.4, 'concrete'), (26.4, 28.4, 'led'), (28.4, 30.6, 'glass'),   # GS62 (calibrated photo)
                                       (30.6, 31.6, 'led'), (31.6, 34.0, 'glass')],
    'deck_front_drop': 1.0,               # upper-deck front fascia depth below the first tread
    'rim_h': 1.0,                         # parapet at the back of the upper deck
    # GS3 (photos 10/11): a steel light truss over each sideline upper deck on raked arms, lamps along its face
    'truss_off': 48.0, 'truss_y': 57.0, 'truss_h': 1.5, 'truss_d': 0.8, 'arm_every': 3,
    # GS3: north-end gateway (opening through the north lower bowl under the board, bridge across it)
    'gate_hw': 9.0, 'bridge_y0': 8.5, 'bridge_y1': 12.4,
    'gate_x': -20.0,                      # GS4d: the gateway is ~20 m east of centre (photos 1/3/5)
    # GS3: north-corner towers between the upper-deck ends and the board
    'tower_y': 42.0, 'tower_d': 22.0,
    # GS4b
    'red_upper_z': 0.0,                   # GS58 (clear photos): the upper deck is all blue                  # red upper-deck sections within this many m of the sideline's north end
    'arch_y0': 4.0,                       # gateway arch springing height
    'gate_clear': 11.0,                   # passage height through the glass building
    'club_board_y': 19.2, 'club_board_w': 7.2,
    # north board: 370 x 60 ft along loop offset nb_off, just above the north lower bowl
    'nb_len': 104.0, 'nb_sign_lift': 0.4, 'nb_score_w': 12.0, 'nb_screen_w': 41.0, 'sb_screen_w': 49.0, 'nb_h': 17.5, 'nb_off': 30.0, 'nb_y0': 23.0,   # GS62 (calibrated photos): board 23-40.5 m, ~100 m wide
    'nb_depth': 1.5,
    # south board (164 x 41.5 ft) + end-zone building above it
    # GS4d (photo 2, horizon from the goal): board 11.5 -> 24.15 m, right behind the short south tier
    'sb_w': 60.0, 'sb_h': 18.0, 'sb_off': 45.0, 'sb_y0': 14.0,   # GS65 (calibrated sideline photo): board east end at x -30, z -108, 14-32 m
    'bldg_d': 7.0,   # GS42: thin board/tower block (angled photos)
    # banner building: two concrete pylons, a sign beam between them, six banners hanging under it (photos 2/4)
    # GS35 (photo 105, scaled off the 50 m board): pylons stop at the beam, banners 2.55 x 5.15 m at 3.2 m pitch
    'pylon_x': (12.0, 19.2), 'pylon_top': 40.0, 'beam_y': (38.1, 40.3), 'banner_w': 2.55, 'banner_h': 5.15,
    'banner_pitch': 3.2, 'wing_top': 29.0,
    # north: sponsor strip hung under the board centre, two clocks under it (photos 1/3/5)
    'ad_hw': 26.0, 'ad_y': (19.4, 22.0), 'clocks_x': (4.2, -12.2), 'clock_y': 18.4,   # GS23: board moved back / up
    # lighthouse (OSM: x -1.0, z 136.5), 218 ft
    'lh_x': -1.0, 'lh_z': 136.5, 'lh_h': 66.4, 'lh_r0': 5.0, 'lh_r1': 3.4, 'lh_gallery_y': 54.0,
    # GS6 (photos 13/14/16 + OSM footprint): a chamfered-square concrete tower (11.6 m across, 3.6 m glazed
    # chamfers = the window "ladders"), tapering to 0.68 at the top; glazed band, balcony, octagonal glass cab, flat roof
    'lh_a0': 5.8, 'lh_c0': 2.55, 'lh_taper': 0.75,   # GS6b (user): wide base tapering to 3/4 at the top
    'lh_body_top': 55.2, 'lh_band_top': 59.7, 'lh_cab_top': 64.9,
    # north glass building (photos 14/16): open structure below, glazed floors from 18.5 m
    'gb_glass_y0': 18.5,
    # exterior Gillette / STADIUM signs on its roof edge either side of the lighthouse (photos 14/15/16)
    'ext_sign_x': 24.0, 'ext_gillette_w': 13.0, 'ext_plate': (18.0, 3.0), 'ext_stadium_w': 15.0,
}

COLORS = {'seat_navy': '#1f2d4d', 'seat_red': '#a3232b', 'slope': '#b9b4a8', 'concrete': '#bdb8ad',
          'glass': '#34404e', 'dark': '#14171b', 'ribbon': '#1a2440', 'white': '#ecebe6', 'wall': '#1b2a4a',
          'steel': '#8c949a', 'lamps': '#f4f1e2', 'lighthouse': '#ecebe4', 'lantern': '#2c3e4e',
          'art_banner': '#16244a', 'led': '#c8102e', 'wallart': '#0c2248', 'art_ads': '#e8e8e8', 'art_toyota': '#d00000', 'art_encore': '#c8c8c8', 'art_board': '#2a3f80', 'ivy': '#3f5a2a', 'art_gillette': '#1e3a8a', 'art_stadium': '#e4e8e8', 'art_glass': '#2a4a7a'}


class Part:
    def __init__(self, name):
        self.name = name
        self.P, self.N, self.UV, self.T = [], [], [], []

    def tri(self, a, b, c, n=None, uv=((0, 0), (1, 0), (0, 1))):
        a, b, c = (np.asarray(x, float) for x in (a, b, c))
        fn = np.cross(b - a, c - a)
        L = np.linalg.norm(fn)
        if L < 1e-9:
            return
        fn /= L
        if n is not None and fn @ np.asarray(n, float) < 0:
            b, c = c, b
            uv = (uv[0], uv[2], uv[1])
            fn = -fn
        i = len(self.P)
        self.P += [a, b, c]; self.N += [fn] * 3
        self.UV += [np.asarray(u, float) for u in uv]
        self.T.append((i, i + 1, i + 2))

    def quad(self, a, b, c, d, n=None, both=False, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
        for nn in ([n] if not both else [n, -np.asarray(n, float)]):
            self.tri(a, b, c, nn, (uv[0], uv[1], uv[2]))
            self.tri(a, c, d, nn, (uv[0], uv[2], uv[3]))

    def grid(self, rows, n, uvs=None):
        """Strip-friendly quad grid: rows = list of polylines (each a list of 3-D points, same length), adjacent
        rows joined.  n(i, j) -> facing normal for the quad between rows i, i+1 and points j, j+1.  Vertices are
        shared inside the grid (so the packer's strips stay long)."""
        base = len(self.P)
        R, C = len(rows), len(rows[0])
        for i in range(R):
            for j in range(C):
                self.P.append(np.asarray(rows[i][j], float))
                self.UV.append(np.asarray(uvs[i][j], float) if uvs is not None else np.zeros(2))
                self.N.append(np.zeros(3))
        acc = np.zeros((R * C, 3))
        for i in range(R - 1):
            for j in range(C - 1):
                a, b, c, d = (base + i * C + j, base + i * C + j + 1, base + (i + 1) * C + j + 1, base + (i + 1) * C + j)
                want = np.asarray(n(i, j), float)
                for t in ((a, b, c), (a, c, d)):
                    pa, pb, pc = (self.P[k] for k in t)
                    fn = np.cross(pb - pa, pc - pa)
                    if np.linalg.norm(fn) < 1e-9:
                        continue
                    if fn @ want < 0:
                        t = (t[0], t[2], t[1]); fn = -fn
                    self.T.append(t)
                    for k in t:
                        acc[k - base] += fn
        for k in range(R * C):
            L = np.linalg.norm(acc[k])
            self.N[base + k] = acc[k] / L if L > 1e-9 else np.array([0, 1.0, 0])

    def arrays(self):
        if not self.T:
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3), int)
        return np.array(self.P), np.array(self.N), np.array(self.UV), np.array(self.T, int)


# ---- the loop ----------------------------------------------------------------------------------------------
def loop(off, p=P):
    """Rounded rectangle offset outward by `off`: list of (x, z, nx, nz), anticlockwise from above, closed.
    Every offset has the same point count, so index i is the same radial line at every offset."""
    # GS60 (user, clear photo from the south): the south corners are much squarer than the north ones -- the
    # stands come out toward the south end (radius wall_r_s there, wall_r at the north)
    rn, rs = p['wall_r'], p.get('wall_r_s', p['wall_r'])
    pts = []

    def straight(x0, z0, x1, z1, nx, nz):
        L = math.hypot(x1 - x0, z1 - z0)
        k = max(1, int(round(L / p['seg'])))
        for i in range(k):
            t = i / k
            pts.append((x0 + (x1 - x0) * t, z0 + (z1 - z0) * t, nx, nz))

    def arc(cx, cz, a0, R):
        for i in range(p['arc_k']):
            a = math.radians(a0 + 90.0 * i / p['arc_k'])
            pts.append((cx + R * math.cos(a), cz + R * math.sin(a), math.cos(a), math.sin(a)))
    W, Zw = p['wall_x'], p['wall_z']
    straight(W + off, -(Zw - rs), W + off, Zw - rn, 1, 0); arc(W - rn, Zw - rn, 0.0, rn + off)
    straight(W - rn, Zw + off, -(W - rn), Zw + off, 0, 1); arc(-(W - rn), Zw - rn, 90.0, rn + off)
    straight(-W - off, Zw - rn, -W - off, -(Zw - rs), -1, 0); arc(-(W - rs), -(Zw - rs), 180.0, rs + off)
    straight(-(W - rs), -Zw - off, W - rs, -Zw - off, 0, -1); arc(W - rs, -(Zw - rs), 270.0, rs + off)
    return pts


def at(q, off, y):
    """3-D point on loop point q = (x, z, nx, nz) of loop(0) pushed out by `off`."""
    return (q[0] + q[2] * off, y, q[1] + q[3] * off)


def seg_mid(L0, i):
    j = (i + 1) % len(L0)
    return (L0[i][0] + L0[j][0]) / 2, (L0[i][1] + L0[j][1]) / 2


def zone(x, z, p=P):
    """Zone of a loop segment by its midpoint on the wall loop."""
    if abs(z) <= p['side_z'] and abs(x) >= p['wall_x'] - 1.0:
        return 'side'
    if z > 0:
        return 'north'
    if abs(x) <= p['south_centre_x']:
        return 'south_centre'
    return 'south_corner'


def runs(mask):
    """Contiguous runs [i0, i1) of True segments on the closed loop (a run may wrap)."""
    n = len(mask)
    if all(mask):
        return [(0, n)]
    start = next(i for i in range(n) if not mask[i])
    out, cur = [], None
    for k in range(1, n + 1):
        i = (start + k) % n
        if mask[i] and cur is None:
            cur = k
        if (not mask[i] or k == n) and cur is not None:
            end = k if not mask[i] else k + 1
            out.append(((start + cur) % n, end - cur))
            cur = None
    return out          # (first segment index, segment count)


def polyline(L, i0, cnt, off, y):
    n = len(L)
    return [at(L[(i0 + k) % n], off, y) for k in range(cnt + 1)]


def trim(line, a, b):
    """Cut a polyline to arc length [a, total - b]."""
    pts = [np.asarray(q, float) for q in line]
    cum = [0.0]
    for i in range(len(pts) - 1):
        cum.append(cum[-1] + np.linalg.norm(pts[i + 1] - pts[i]))
    s0, s1 = a, cum[-1] - b

    def point_at(s):
        for i in range(len(pts) - 1):
            if cum[i + 1] >= s:
                L = cum[i + 1] - cum[i]
                return pts[i] + (pts[i + 1] - pts[i]) * ((s - cum[i]) / L if L else 0.0)
        return pts[-1]
    return [point_at(s0)] + [pts[i] for i in range(len(pts)) if s0 < cum[i] < s1] + [point_at(s1)]


def trim_params(line, a, b):
    """(segment index, fraction) of the points of `line` cut to arc length [a, total - b]: the two cut points plus
    every interior vertex between them.  Evaluated on a concentric line at another offset, they stay radial."""
    pts = [np.asarray(q, float) for q in line]
    cum = [0.0]
    for i in range(len(pts) - 1):
        cum.append(cum[-1] + np.linalg.norm(pts[i + 1] - pts[i]))
    s0, s1 = a, cum[-1] - b

    def param(s):
        for i in range(len(pts) - 1):
            if cum[i + 1] >= s:
                L = cum[i + 1] - cum[i]
                return (i, (s - cum[i]) / L if L else 0.0)
        return (len(pts) - 2, 1.0)
    inner = [(i, 0.0) for i in range(1, len(pts) - 1) if s0 < cum[i] < s1]
    return [param(s0)] + inner + [param(s1)]


def arclen(line):
    return sum(np.linalg.norm(np.asarray(line[i + 1]) - np.asarray(line[i])) for i in range(len(line) - 1))


# ---- seating ---------------------------------------------------------------------------------------------
SEAT_BACK, PAN_FRONT, PAN_BACK, SEAT_H = 0.5, 0.12, 0.55, 0.45
SEAT_SPANS = []          # one dict per seat row (pan front / back polylines, seat count, section id) for the crowd
SECTION_COUNTER = [0]


def seat_section(parts, colour_of, L0, i0, cnt, tier, deck, p=P):
    """Seat rows over loop segments [i0, i0+cnt), whole seats, aisle gaps at both ends, u restarted per section.
    The slope underneath (one plane through the treads' rear corners) is emitted per section too."""
    t = p[tier]
    gap = p['aisle_w'] / 2
    sec_id = SECTION_COUNTER[0]; SECTION_COUNTER[0] += 1
    for r in range(t['N']):
        o = t['o0'] + r * t['D']
        y = t['y0'] + r * t['R']
        base_line = polyline(L0, i0, cnt, o + PAN_FRONT, y)
        L = arclen(base_line) - 2 * gap
        nseat = int(math.floor(L / 0.5))
        if nseat < 2:
            continue
        extra = (L - nseat * 0.5) / 2
        params = trim_params(base_line, gap + extra, gap + extra)     # same radial positions on every line
        # GS58 (seat budget): drop interior points where the row runs straight (collinear -- same geometry, fewer vertices)
        bl_ = [np.asarray(q, float) for q in base_line]
        def _straight(i):
            if not 0 < i < len(bl_) - 1:
                return False
            a_, b_ = bl_[i] - bl_[i - 1], bl_[i + 1] - bl_[i]
            return abs(a_[0] * b_[2] - a_[2] * b_[0]) < 1e-6 * np.linalg.norm(a_) * np.linalg.norm(b_)
        params = [params[0]] + [q for q in params[1:-1] if not (q[1] == 0.0 and _straight(q[0]))] + [params[-1]]
        rows3 = []
        for off, yy in ((o + PAN_FRONT, y + SEAT_H), (o + PAN_BACK, y + SEAT_H), (o + PAN_BACK + 0.07, y + SEAT_H + SEAT_BACK)):
            pl = [np.asarray(q, float) for q in polyline(L0, i0, cnt, off, yy)]
            rows3.append([pl[i] + (pl[i + 1] - pl[i]) * f for i, f in params])
        m = len(params)
        # u: 2 per metre along the front line, ending exactly on whole seats
        cum = [0.0]
        for j in range(1, m):
            cum.append(cum[-1] + np.linalg.norm(rows3[0][j] - rows3[0][j - 1]))
        k = nseat / max(cum[-1], 1e-6)
        us = [c * k for c in cum]
        uvs = [[(u, 1.0) for u in us], [(u, 0.5) for u in us], [(u, 0.0) for u in us]]
        nrm_in = lambda i, j, _r=rows3: np.array([-(_r[0][j][0]) , 0.0, -(_r[0][j][2])])
        col = colour_of(r)
        prt = parts['seat_' + col]
        def nfun(i, j, rr=rows3):
            if i == 0:
                return np.array([0, 1.0, 0])
            a = rr[0][j]; return np.array([-a[0], 0.0, -a[2]])   # back faces the field (roughly)
        prt.grid(rows3, nfun, uvs)
        SEAT_SPANS.append({'deck': deck, 'colour': col, 'section': sec_id, 'row': r, 'y': y + SEAT_H, 'seats': nseat,
                           'front': [q_.tolist() for q_ in rows3[0]], 'back': [q_.tolist() for q_ in rows3[1]]})
    # slope under this section: plane through the treads' rear corners, from below the first tread to the last
    o_a, y_a = t['o0'], t['y0'] - t['R']
    o_b, y_b = t['o0'] + t['N'] * t['D'], t['y0'] + (t['N'] - 1) * t['R']
    la = polyline(L0, i0, cnt, o_a, y_a); lb = polyline(L0, i0, cnt, o_b, y_b)
    parts['slope'].grid([la, lb], lambda i, j: np.array([-L0[(i0 + j) % len(L0)][2] * (y_b - y_a), o_b - o_a,
                                                          -L0[(i0 + j) % len(L0)][3] * (y_b - y_a)]))


LED_TILE = 8.0          # GS8: one ribbon-graphic tile covers 8 x the band height along the run
LED_STRIPS = 4          # designs stacked in the LED textures (gillette_art.led_atlas)


def band(part, L0, i0, cnt, off, y0, y1, facing='in', both=False, led=None, strips=LED_STRIPS, tile=LED_TILE):
    lo = polyline(L0, i0, cnt, off, y0); hi = polyline(L0, i0, cnt, off, y1)
    s = -1 if facing == 'in' else 1
    def n(i, j):
        q = L0[(i0 + j) % len(L0)]
        return np.array([s * q[2], 0, s * q[3]])
    uvs = None
    if led is not None:                              # GS8: tiling LED-ribbon UVs, one design strip per band
        cum = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(np.array(lo), axis=0), axis=1))])
        u = cum / (tile * max(y1 - y0, 0.3))
        v0 = (led % strips) / strips + 0.02; v1 = (led % strips + 1) / strips - 0.02
        uvs = [[(uu, v1) for uu in u], [(uu, v0) for uu in u]]
    part.grid([lo, hi], n, uvs)
    if both:
        part.grid([lo, hi], lambda i, j: -n(i, j))


def flat(part, L0, i0, cnt, off0, off1, y0, y1=None, up=True):
    y1 = y0 if y1 is None else y1
    a = polyline(L0, i0, cnt, off0, y0); b = polyline(L0, i0, cnt, off1, y1)
    part.grid([a, b], lambda i, j: np.array([0, 1.0 if up else -1.0, 0]))


SOFF = {}


def soffit_wall(part, L0, i0, cnt, t, off, y0, drop=1.0):
    """GS67 (holes): wall at offset `off` from y0 up to the overhanging tier's soffit, closing the void under it."""
    for j in range(cnt):
        SOFF[(i0 + j) % len(L0)] = (t, drop)
    yb = t['y0'] - t['R'] - drop
    back = t['o0'] + t['N'] * t['D']; ye = yb + (t['N'] - 1) * t['R']
    yt = yb + (ye - yb) * (off - t['o0']) / (back - t['o0'])
    if yt > y0 + 0.1:
        band(part, L0, i0, cnt, off, y0, yt + 0.05, both=True)


def soffit(part, L0, i0, cnt, t, drop=1.0):
    """GS55: underside of a tier that overhangs the lower bowl, parallel to its rake (front row - R - drop up to the
    back row), so the lower bowl's back rows stay under it."""
    yb = t['y0'] - t['R'] - drop
    back = t['o0'] + t['N'] * t['D']
    ye = yb + (t['N'] - 1) * t['R']
    a = polyline(L0, i0, cnt, t['o0'], yb); b = polyline(L0, i0, cnt, back, ye)
    part.grid([a, b], lambda i, j: np.array([0, -1.0, 0]))


def mullions(part, L0, i0, cnt, off, y0, y1, every=1.5, w=0.14, frame_w=0.5):
    """GS49 (user screenshots: suite levels read as plain grey walls): light window frames on a glass band --
    a wide frame at every segment joint and thin mullions about every `every` m, as single quads facing the field."""
    n = len(L0)
    for j in range(cnt + 1):
        qa = L0[(i0 + j) % n]
        A = np.array(at(qa, off, 0.0), float)
        nin = np.array([-qa[2], 0, -qa[3]])
        segs = [(0.0, frame_w)]
        if j < cnt:
            qb = L0[(i0 + j + 1) % n]
            B = np.array(at(qb, off, 0.0), float)
            ln = float(np.linalg.norm(B - A)); k = max(1, int(round(ln / every)))
            segs += [(f / k, w) for f in range(1, k)]
        else:
            B = None
        for f, ww in segs:
            if f == 0.0:
                c = A; t = (np.array(at(L0[(i0 + j + 1) % n], off, 0.0)) - A) if j < cnt else (A - np.array(at(L0[(i0 + j - 1) % n], off, 0.0)))
            else:
                c = A + (B - A) * f; t = B - A
            t = t / (np.linalg.norm(t) + 1e-9) * ww / 2
            a_, b_ = c - t, c + t
            part.quad((a_[0], y0, a_[2]), (b_[0], y0, b_[2]), (b_[0], y1, b_[2]), (a_[0], y1, a_[2]), n=nin)


def box(part, c, half, axes=None):
    cx, cy, cz = c; hx, hy, hz = half
    ex = np.array([1.0, 0, 0]) if axes is None else np.asarray(axes[0], float)
    ez = np.array([0, 0, 1.0]) if axes is None else np.asarray(axes[1], float)
    ey = np.array([0, 1.0, 0])
    C = np.array(c, float)
    v = lambda sx, sy, sz: C + ex * sx * hx + ey * sy * hy + ez * sz * hz
    for n, q in ((ex, [v(1, -1, -1), v(1, -1, 1), v(1, 1, 1), v(1, 1, -1)]),
                 (-ex, [v(-1, -1, 1), v(-1, -1, -1), v(-1, 1, -1), v(-1, 1, 1)]),
                 (ey, [v(-1, 1, -1), v(1, 1, -1), v(1, 1, 1), v(-1, 1, 1)]),
                 (-ey, [v(-1, -1, 1), v(1, -1, 1), v(1, -1, -1), v(-1, -1, -1)]),
                 (ez, [v(1, -1, 1), v(-1, -1, 1), v(-1, 1, 1), v(1, 1, 1)]),
                 (-ez, [v(-1, -1, -1), v(1, -1, -1), v(1, 1, -1), v(-1, 1, -1)])):
        part.quad(*q, n=n)


def chamfer_ring(cx, cz, a, c):
    """8 points of an axis-aligned square of half-width a with corners cut by c (anticlockwise from +x)."""
    return [(cx + a, cz - (a - c)), (cx + a, cz + (a - c)), (cx + (a - c), cz + a), (cx - (a - c), cz + a),
            (cx - a, cz + (a - c)), (cx - a, cz - (a - c)), (cx - (a - c), cz - a), (cx + (a - c), cz - a)]


def chamfer_prism(face_part, chamfer_part, cx, cz, y0, y1, a0, c0, a1, c1, caps=False):
    """GS6 lighthouse: tapering chamfered-square prism; the 4 wide faces and the 4 chamfers go to separate parts."""
    r0, r1 = chamfer_ring(cx, cz, a0, c0), chamfer_ring(cx, cz, a1, c1)
    for i in range(8):
        j = (i + 1) % 8
        p0, p1 = (r0[i][0], y0, r0[i][1]), (r0[j][0], y0, r0[j][1])
        q0, q1 = (r1[i][0], y1, r1[i][1]), (r1[j][0], y1, r1[j][1])
        m = np.array([(r0[i][0] + r0[j][0]) / 2 - cx, 0.0, (r0[i][1] + r0[j][1]) / 2 - cz])
        (face_part if i % 2 == 0 else chamfer_part).quad(p0, p1, q1, q0, m)
    if caps:
        for y, r, up in ((y1, r1, 1.0), (y0, r0, -1.0)):
            for i in range(8):
                j = (i + 1) % 8
                face_part.tri((cx, y, cz), (r[i][0], y, r[i][1]), (r[j][0], y, r[j][1]), (0, up, 0))


def ladders(part, cx, cz, y0, y1, a0, c0, a1, c1, yb0, yb1, panel=2.6, rung=0.45, inset=0.2, out=0.06):
    """GS6b lighthouse window ladders: stacked pale panels on each chamfer of a tapering chamfer_prism whose rings
    are (a0, c0) at yb0 and (a1, c1) at yb1; navy frame = the chamfer face showing between the panels."""
    def ring(y):
        t = (y - yb0) / (yb1 - yb0)
        return chamfer_ring(cx, cz, a0 + (a1 - a0) * t, c0 + (c1 - c0) * t)
    y = y0
    while y + panel <= y1:
        lo, hi = ring(y), ring(y + panel)
        for i in (1, 3, 5, 7):
            j = (i + 1) % 8
            def pt(r, f, yy):
                x = r[i][0] + (r[j][0] - r[i][0]) * f; z = r[i][1] + (r[j][1] - r[i][1]) * f
                n = np.array([x - cx, 0, z - cz]); n /= np.linalg.norm(n)
                return (x + n[0] * out, yy, z + n[2] * out)
            m = np.array([(lo[i][0] + lo[j][0]) / 2 - cx, 0, (lo[i][1] + lo[j][1]) / 2 - cz])
            part.quad(pt(lo, inset, y), pt(lo, 1 - inset, y), pt(hi, 1 - inset, y + panel), pt(hi, inset, y + panel), m)
        y += panel + rung


def north_corner_mask(L0, Z, p=P):
    """GS11: north segments the big board does not span (the corners either side of it)."""
    n = len(L0)
    nb = loop(p['nb_off'])
    north_pts = sorted([q for q in nb if q[1] > 0], key=lambda q: math.atan2(q[1], q[0]))
    cum = [0.0]
    for i in range(1, len(north_pts)):
        cum.append(cum[-1] + math.hypot(north_pts[i][0] - north_pts[i - 1][0], north_pts[i][1] - north_pts[i - 1][1]))
    mid = min(range(len(north_pts)), key=lambda i: abs(north_pts[i][0]))
    sel = [q for q, s in zip(north_pts, cum) if abs(s - cum[mid]) <= p['nb_len'] / 2]
    on_board = set()
    for q in sel:
        on_board.add(min(range(n), key=lambda i: (nb[i][0] - q[0]) ** 2 + (nb[i][1] - q[1]) ** 2))
    return [Z[i] == 'north' and not (i in on_board and (i + 1) % n in on_board) for i in range(n)]


def frustum(part, cx, cz, y0, y1, r0, r1, k=8, cap=True):
    for i in range(k):
        a0, a1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
        p0 = (cx + r0 * math.cos(a0), y0, cz + r0 * math.sin(a0)); p1 = (cx + r0 * math.cos(a1), y0, cz + r0 * math.sin(a1))
        q0 = (cx + r1 * math.cos(a0), y1, cz + r1 * math.sin(a0)); q1 = (cx + r1 * math.cos(a1), y1, cz + r1 * math.sin(a1))
        am = (a0 + a1) / 2
        part.quad(p0, p1, q1, q0, np.array([math.cos(am), 0.3 * (r0 - r1) / max(y1 - y0, 1e-6), math.sin(am)]))
        if cap and r1 > 0.01:
            part.tri((cx, y1, cz), q0, q1, (0, 1, 0))


def beam(part, a, b, r):
    """Square-section beam from a to b (half width r)."""
    ax = b - a; L = np.linalg.norm(ax); ax = ax / L
    u = np.cross(ax, [0, 1.0, 0]) if abs(ax[1]) < 0.95 else np.cross(ax, [1.0, 0, 0])
    u /= np.linalg.norm(u); v = np.cross(ax, u)
    c = [a + (u * sx + v * sy) * r for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for i in range(4):
        p0, p1 = c[i], c[(i + 1) % 4]
        nrm = (p0 + p1) / 2 - a
        part.quad(p0, p1, p1 + ax * L, p0 + ax * L, n=nrm)


SCREENS = {}
CLUB_BOARDS = {}
ENCORE_CLOCK = {}
SCORN_GAP = []
GAPSEG = set()
BOARD_OVER = []
CORNER_W = []
CW_ENDS = []
SIDE_RUNS = []
GATE = []
SOUTH_S = []
SCOREBOARD_ASPECT = 0.735   # GS11: Federals' score/clock board face, height / width (federals scan)
BOARD_ART = {}       # GS10: arc ranges of the north board side-panel art
BANNERS = []          # GS4d: banner quads (metres) for the GS5 art pass
LAMP_ROWS = []      # GS3: light-truss lamp strips (line in metres, inward normals, strip height) for the glows
LAMPS = []          # light-rack heads: dict(centre, right, up, face, w, h) in metres, for the glow placement (GS3)


# ---- build ---------------------------------------------------------------------------------------------
FIX_REPORT = {}
_RANK = {'concrete': 0, 'slope': 0, 'wall': 0, 'ribbon': 1, 'dark': 1, 'steel': 2, 'white': 2, 'glass': 1, 'ivy': 2, 'lamps': 3, 'led': 3}


def fix_coplanar(parts, push=0.04):
    """GS68 (user: flicker where geometry doubles up): find same-facing coplanar overlapping triangles; drop exact
    duplicates, and move the higher-priority one (signs / LED / glass over concrete; else the later one) `push` m
    forward along its normal on its own vertices, so the game's depth test always picks the same one."""
    import collections
    try:
        from shapely.geometry import Polygon
    except ImportError:
        FIX_REPORT['skipped'] = 'shapely missing'; return
    recs = []
    for k, p_ in parts.items():
        for ti, t in enumerate(p_.T):
            A = np.array([p_.P[j] for j in t], float)
            nn = np.cross(A[1] - A[0], A[2] - A[0]); L = np.linalg.norm(nn)
            if L < 1e-9:
                continue
            recs.append((k, ti, A, nn / L))
    buckets = collections.defaultdict(list)
    for r_ in recs:
        n_ = r_[3]; d_ = n_ @ r_[2][0]
        buckets[tuple(np.round(n_ * 40).astype(int)) + (int(round(d_ / 0.05)),)].append(r_)
    drop, moved = set(), set()
    for ids in buckets.values():
        if len(ids) < 2:
            continue
        n_ = ids[0][3]; u = np.cross(n_, [0, 1.0, 0] if abs(n_[1]) < 0.9 else [1.0, 0, 0]); u /= np.linalg.norm(u); v = np.cross(n_, u)
        polys = [Polygon([(q @ u, q @ v) for q in r_[2]]) for r_ in ids]
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                a_, b_ = ids[x], ids[y]
                if (b_[0], b_[1]) in drop or (a_[0], a_[1]) in drop:
                    continue
                if not (polys[x].is_valid and polys[y].is_valid):
                    continue
                ov = polys[x].intersection(polys[y]).area
                if ov < 0.02:
                    continue
                aa, ab = polys[x].area, polys[y].area
                if ov < 0.15 * min(aa, ab):
                    continue                      # GS70: edge sliver only -- moving whole bands opened slits
                same = a_[0] == b_[0] and np.allclose(np.sort(a_[2], 0), np.sort(b_[2], 0), atol=1e-4)
                if same:
                    drop.add((b_[0], b_[1])); continue
                ra, rb = _RANK.get(a_[0], 2 if a_[0].startswith('art') else 1), _RANK.get(b_[0], 2 if b_[0].startswith('art') else 1)
                w_ = a_ if ra > rb else b_
                lo_ = b_ if w_ is a_ else a_
                if ov > 0.9 * (ab if lo_ is b_ else aa):
                    drop.add((lo_[0], lo_[1])); continue    # GS70: the hidden one is fully covered -- just remove it
                # GS70: move every triangle of that part lying in this plane, so a quad is never split across
                # two depths (that opened diagonal slits through the suite glass)
                if a_[0] == b_[0]:
                    moved.add((w_[0], w_[1]))         # same part: just this triangle
                else:
                    for r_ in ids:
                        if r_[0] == w_[0] and (r_[0], r_[1]) not in drop:
                            moved.add((r_[0], r_[1]))
    for k, p_ in parts.items():
        newT = []
        for ti, t in enumerate(p_.T):
            if (k, ti) in drop:
                continue
            if (k, ti) in moved:
                A = [np.asarray(p_.P[j], float) for j in t]
                nn = np.cross(A[1] - A[0], A[2] - A[0]); nn /= np.linalg.norm(nn)
                base = len(p_.P)
                for j in t:
                    p_.P.append(np.asarray(p_.P[j], float) + nn * push); p_.N.append(p_.N[j]); p_.UV.append(p_.UV[j])
                t = (base, base + 1, base + 2)
            newT.append(t)
        p_.T[:] = newT
    FIX_REPORT.update(dropped=len(drop), moved=len(moved))


def build(p=P):
    SEAT_SPANS.clear(); SECTION_COUNTER[0] = 0; LAMPS.clear(); CLUB_BOARDS.clear(); ENCORE_CLOCK.clear(); SCREENS.clear(); SCORN_GAP.clear(); SOFF.clear(); GAPSEG.clear(); BOARD_OVER.clear(); CW_ENDS.clear(); SIDE_RUNS.clear(); LAMP_ROWS.clear()
    names = ('wall', 'seat_navy', 'seat_red', 'slope', 'concrete', 'glass', 'dark', 'ribbon', 'white', 'steel',
             'lamps', 'lighthouse', 'lantern', 'art_banner', 'art_gillette', 'art_stadium', 'led', 'wallart', 'art_ads', 'art_toyota', 'art_board', 'ivy', 'art_encore')
    parts = {k: Part(k) for k in names}
    L0 = loop(0.0)
    n = len(L0)
    Z = [zone(*seg_mid(L0, i)) for i in range(n)]
    lo, cl, up = p['lower'], p['club'], p['upper']
    lower_top = lo['y0'] + (lo['N'] - 1) * lo['R']
    lower_back = lo['o0'] + lo['N'] * lo['D']
    ca = lower_back + p['cross_aisle']

    # field wall (pads) and its cap, all round
    # GS9: field-wall wraps (PATRIOTS on the sidelines, NEW ENGLAND / EST. 1960 at the ends), tiling 6 m
    # GS36 (user: wall blurry): the 24 m design is stored as 4 quarter strips (4x the texture width per metre);
    # the wall is laid in ~6 m pieces, piece k shows quarter k % 4 (u 0..1 across the piece)
    i0_, acc, k_ = 0, 0.0, 0
    for i in range(n):
        a_, b_ = L0[i], L0[(i + 1) % n]
        acc += math.hypot(b_[0] - a_[0], b_[1] - a_[1])
        if acc >= 5.5 or i == n - 1:
            band(parts['wallart'], L0, i0_, i - i0_ + 1, 0.0, 0.0, p['wall_h'], led=k_ % 4, strips=4, tile=acc / p['wall_h'])
            i0_, acc, k_ = i + 1, 0.0, k_ + 1
    flat(parts['concrete'], L0, 0, n, 0.0, lo['o0'], p['wall_h'])

    # lower bowl: sections of aisle_every segments, every zone
    k = p['aisle_every']
    gate = [Z[i] == 'north' and abs(seg_mid(L0, i)[0] - p['gate_x']) < p['gate_hw'] for i in range(n)]
    south_s = [False] * n
    south_side = [False] * n
    for s in range(0, n, k):
        cnt_ = min(k, n - s)
        if any(gate[(s + j) % n] for j in range(cnt_)):
            continue
        if all(Z[(s + j) % n] == 'south_centre' for j in range(cnt_)):
            for j in range(cnt_):
                south_s[(s + j) % n] = True
            side_ = False              # GS40: no tall side sections (user: backwards)
            seat_section(parts, lambda r: 'navy', L0, s, cnt_, 'lower_ss' if side_ else 'lower_s', 'lower')
            if side_:
                for j in range(cnt_):
                    south_side[(s + j) % n] = True
            continue
        seat_section(parts, lambda r: 'navy', L0, s, cnt_, 'lower', 'lower')
    gate_sec = [any(gate[(s - s % k + j) % n] for j in range(min(k, n - (s - s % k)))) for s in range(n)]
    GATE[:] = gate_sec
    ls = p['lower_s']
    ls_top = ls['y0'] + (ls['N'] - 1) * ls['R']; ls_back = ls['o0'] + ls['N'] * ls['D']
    for (i0, cnt) in runs(south_s):
        g0, g1 = p['lounge_glass']
        # GS13 (model renders): the field lounge is recessed ~5 m under the stand's overhang, a patio in front
        rec = 2.5                                         # GS41: Optum Field Lounge -- glass box in front of the stand
        band(parts['glass'], L0, i0, cnt, rec, 0.0, g1 + 0.3)
        flat(parts['concrete'], L0, i0, cnt, 0.75, ls['o0'] + 0.2, g1 + 0.45)              # lounge roof: GS58 light grey deck (clear photo)
        flat(parts['concrete'], L0, i0, cnt, rec, ls['o0'] + 0.2, g1 + 0.3, up=False)
        band(parts['concrete'], L0, i0, cnt, ls['o0'], g1 + 0.3, ls['y0'] - ls['R'] + 0.35)
        band(parts['led'], L0, i0, cnt, 0.75, g1, g1 + 0.9, led=1)                          # GS29: red roof trim (Field Lounge)
        band(parts['led'], L0, i0, cnt, 0.7, g1 + 0.3, g1 + 1.1, led=0)                   # lounge fascia ribbon
        # GS59 (clear photo, south end from above): Optum painted on the roof deck, patio tables at its front edge
        rl = polyline(L0, i0, cnt, (ls['o0'] + 0.2 + 3.2) / 2 + 1.6, g1 + 0.47)
        Lr = arclen(rl)
        ou0, ov0, ou1, ov1 = 0.36 + 0.01, 3 / 4 + 0.01, 0.64 - 0.01, 4 / 4 - 0.01   # GS74: Optum moved to design 3
        for f_ in (0.2, 0.5, 0.8):
            c_ = np.array(trim(rl, Lr * f_, Lr * (1 - f_))[0], float)
            nin_ = -np.array([c_[0], 0, c_[2]]); nin_ /= np.linalg.norm(nin_)
            t_ = np.array([nin_[2], 0, -nin_[0]])              # along the run
            w_, h_ = 9.0, 2.6
            a_ = c_ - t_ * w_ / 2; b_ = c_ + t_ * w_ / 2
            parts['led'].quad(a_ - nin_ * h_ / 2, b_ - nin_ * h_ / 2, b_ + nin_ * h_ / 2, a_ + nin_ * h_ / 2,
                              n=np.array([0, 1.0, 0]), uv=((ou1, ov1), (ou0, ov1), (ou0, ov0), (ou1, ov0)))
        tl_ = polyline(L0, i0, cnt, 1.9, g1 + 0.45)
        Lt = arclen(tl_)
        for f_ in np.linspace(0.08, 0.92, 9):
            c_ = np.array(trim(tl_, Lt * f_, Lt * (1 - f_))[0], float)
            box(parts['steel'], (c_[0], c_[1] + 0.38, c_[2]), (0.4, 0.38, 0.4))
    for (i0, cnt) in runs([a and not b for a, b in zip(south_s, south_side)]):
        flat(parts['concrete'], L0, i0, cnt, ls_back, p['sb_off'], ls_top)                # walkway to the board
        # GS14 (model renders): the board stands on a vented box -- dark box, steel grille slats, LED ribbon on top
        band(parts['concrete'], L0, i0, cnt, p['sb_off'] - 0.05, ls_top, p['sb_y0'] - 1.0)
        band(parts['led'], L0, i0, cnt, p['sb_off'] - 0.05, p['sb_y0'] - 1.0, p['sb_y0'], led=2)
        for xg in np.arange(-p['sb_w'] / 2 + 1.0, p['sb_w'] / 2, 1.6):
            box(parts['steel'], (xg, (ls_top + p['sb_y0'] - 1.0) / 2, -(p['wall_z'] + p['sb_off']) + 0.12),
                (0.35, (p['sb_y0'] - 1.0 - ls_top) / 2 - 0.25, 0.05))
    # GS39: the tall side sections beside the board -- back wall, rim and radial end caps
    ss = p['lower_ss']; ss_top = ss['y0'] + (ss['N'] - 1) * ss['R']; ss_back = ss['o0'] + ss['N'] * ss['D']
    for (i0, cnt) in runs(south_side):
        band(parts['concrete'], L0, i0, cnt, ss_back, ss_top, ss_top + 1.2)
        band(parts['concrete'], L0, i0, cnt, ss_back + 0.3, 0.0, ss_top + 1.2, facing='out')
        flat(parts['concrete'], L0, i0, cnt, ss_back, ss_back + 0.3, ss_top + 1.2)
        for e, sgn in ((i0, -1), ((i0 + cnt) % n, 1)):
            q = L0[e % n]; tang = np.array([-q[3], 0, q[2]]) * sgn
            prof = [at(q, 0.0, 0.0), at(q, 0.0, p['wall_h']), at(q, ss['o0'], ss['y0'] - ss['R']),
                    at(q, ss_back, ss_top + 1.2), at(q, ss_back + 0.3, ss_top + 1.2), at(q, ss_back + 0.3, 0.0)]
            for a_ in range(1, len(prof) - 1):
                parts['concrete'].tri(prof[0], prof[a_], prof[a_ + 1], tang)
                parts['concrete'].tri(prof[0], prof[a_], prof[a_ + 1], -tang)
    for (i0, cnt) in runs(south_s):
        for e, sgn in ((i0, -1), ((i0 + cnt) % n, 1)):     # step walls to the full-height corner bowls
            q = L0[e % n]
            tang = np.array([-q[3], 0, q[2]]) * sgn
            prof = [at(q, 0.0, 0.0), at(q, 0.0, p['wall_h']), at(q, lo['o0'], lo['y0'] - lo['R']),
                    at(q, lower_back, lower_top), at(q, ca, lower_top), at(q, ca, 0.0)]
            for a_ in range(1, len(prof) - 1):
                parts['concrete'].tri(prof[0], prof[a_], prof[a_ + 1], tang)
                parts['concrete'].tri(prof[0], prof[a_], prof[a_ + 1], -tang)
    SOUTH_S[:] = south_s
    # cross-aisle walkway behind the lower bowl + ribbon board facing the field at its front
    for (i0, cnt) in runs([not g and not s_ for g, s_ in zip(gate_sec, south_s)]):
        flat(parts['concrete'], L0, i0, cnt, lower_back, ca, lower_top)
        band(parts['led'], L0, i0, cnt, lower_back, lower_top - 0.2, lower_top + 0.9, led=0)
        for e, sgn in ((i0, -1), ((i0 + cnt) % n, 1)):          # side walls of the gateway (lower-bowl profile)
            if not (gate_sec[(e - 1) % n] or gate_sec[e % n]):
                continue          # (south-tier step walls are drawn with the south tier)
            q = L0[e % n]
            tang = np.array([-q[3], 0, q[2]]) * sgn
            prof = [at(q, 0.0, 0.0), at(q, 0.0, p['wall_h']), at(q, lo['o0'], lo['y0'] - lo['R']),
                    at(q, lower_back, lower_top), at(q, ca, lower_top), at(q, ca, 0.0)]
            for a_ in range(1, len(prof) - 1):
                parts['concrete'].tri(prof[0], prof[a_], prof[a_ + 1], tang)
                parts['concrete'].tri(prof[0], prof[a_], prof[a_ + 1], -tang)
    # GS44 (under-board photo): ivy-covered walls either side of the gateway, fans' rail along the bridge top
    for (i0, cnt) in runs(gate_sec):
        for e_ in ((i0 - 3) % n, (i0 + cnt) % n):
            band(parts['ivy'], L0, e_, 3, ca + 0.1, 0.0, lower_top + 2.4, facing='in')
        band(parts['white'], L0, i0, cnt, lower_back - 2.0, p['bridge_y1'] + 1.0, p['bridge_y1'] + 1.15, both=True)
    for (i0, cnt) in runs(gate_sec):                             # the bridge across the gateway
        band(parts['concrete'], L0, i0, cnt, lower_back - 2.0, p['bridge_y0'] + 1.6, p['bridge_y1'])
        # GS18: the red TOYOTA sign fills the bridge face (as in the photos), 8 cm in front
        bpl = polyline(L0, i0, cnt, lower_back - 2.0, 0.0)
        bl = arclen(bpl) - 0.3                       # GS47: spans the whole bridge face, centred on the bridge
        bcx = (bpl[0][0] + bpl[-1][0]) / 2
        # GS48 (user: still stops early on the curved east end): the sign now follows the bridge polyline
        tl = trim(polyline(L0, i0, cnt, lower_back - 2.0 - 0.08, 0.0), 0.15, 0.15)
        if tl[0][0] < tl[-1][0]:
            tl = tl[::-1]                                     # left (+x) first, as seen from the field
        GA.sign_along(parts['art_toyota'], 'toyota', tl, p['bridge_y0'] + 1.6, p['bridge_y1'])
        print('GS48 toyota cnt', cnt, 'x', round(tl[0][0], 2), round(tl[-1][0], 2), 'len', round(arclen(tl), 2))
        # GS4b (photo 11): an arched truss under the deck, springing from the gateway walls
        fr = np.array(polyline(L0, i0, cnt, lower_back - 2.0, 0.0), float)
        segl = np.linalg.norm(np.diff(fr, axis=0), axis=1); cum_ = np.concatenate([[0], np.cumsum(segl)])
        M = 16
        tops, bots = [], []
        for m_ in range(M + 1):
            sv = cum_[-1] * m_ / M
            j = min(max(np.searchsorted(cum_, sv) - 1, 0), len(fr) - 2)
            ptv = fr[j] + (fr[j + 1] - fr[j]) * ((sv - cum_[j]) / max(segl[j], 1e-6))
            yb2 = p['arch_y0'] + (p['bridge_y0'] - p['arch_y0']) * math.sin(math.pi * m_ / M)
            tops.append((ptv[0], p['bridge_y0'] + 1.6, ptv[2])); bots.append((ptv[0], yb2, ptv[2]))
        qn = L0[(i0 + cnt // 2) % n]
        nin = np.array([-qn[2], 0, -qn[3]])
        parts['steel'].grid([bots, tops], lambda i, j: nin)
        parts['steel'].grid([bots, tops], lambda i, j: -nin)
        flat(parts['concrete'], L0, i0, cnt, lower_back - 2.0, ca, p['bridge_y0'], up=False)
        flat(parts['concrete'], L0, i0, cnt, lower_back - 2.0, ca, p['bridge_y1'])
        band(parts['steel'], L0, i0, cnt, ca, p['bridge_y0'], p['bridge_y1'], facing='out')

    def _wx(i):
        x_, z_ = seg_mid(L0, i)
        if z_ > 0:
            return p['upper_wrap_x_n']
        return p['encore_wrap_x'] if x_ > 0 else p['upper_wrap_x_se']   # GS62 (calibrated photos): the east upper deck wraps the SE corner too     # GS38 (photos 125/129): SE upper deck ends at the straight; open walkway beyond    # GS25: Encore holds the south-west corner
    # GS63 (user: the north board cuts into the seating either side): no upper-deck wrap on north-corner segments
    # the board passes over (board plan: 160 m arc at wall_z + nb_off, nb_len long, +1 m clearance)
    zc0_, hw0_ = p['wall_z'] + p['nb_off'], p['nb_len'] / 2 + 1.0
    bpts_ = [(x_, zc0_ - x_ * x_ / 320.0) for x_ in np.linspace(-hw0_, hw0_, 200)]
    def _under_board(i):
        a_, b_ = L0[i], L0[(i + 1) % n]
        for bx, bz in bpts_:
            # radial wedge test: point between the two radial lines of the segment
            ca_ = (bx - a_[0]) * a_[3] - (bz - a_[1]) * a_[2]
            cb_ = (bx - b_[0]) * b_[3] - (bz - b_[1]) * b_[2]
            if ca_ * cb_ <= 0 and (bx - a_[0]) * a_[2] + (bz - a_[1]) * a_[3] > 5.0:
                return True
        return False
    BOARD_OVER[:] = [Z[i] != 'side' and seg_mid(L0, i)[1] > 0 and _under_board(i) for i in range(n)]
    wrap = [Z[i] != 'side' and abs(seg_mid(L0, i)[0]) >= _wx(i) and not BOARD_OVER[i] for i in range(n)]
    encore = [Z[i] != 'side' and seg_mid(L0, i)[1] < 0 and p['encore_x'][0] < seg_mid(L0, i)[0] < p['encore_x'][1]
              for i in range(n)]
    # GS27 (user: the south end looks wrong -- corners were tall walls of suite glass): the club tier, suites and
    # mezzanine continue round the corners under the wrapped upper deck, like the photos
    # GS53 (user photo 165): the big corner tier under Encore keeps going round the south-west corner under the
    # wrapped upper deck (its DraftKings ribbon front), with the suites above it -- no club tier on those segments
    CORNER_W[:] = [w and Z[i] == 'south_corner' and seg_mid(L0, i)[0] > 0 and seg_mid(L0, i)[1] < 0
                   for i, w in enumerate(wrap)]
    cwi = [i for i in range(n) if CORNER_W[i]]
    cwi.sort(key=lambda i: (seg_mid(L0, i)[0], -seg_mid(L0, i)[1]))   # GS60: from Encore round to the sideline
    CW_ENDS[:] = [cwi[0], cwi[-1]] if cwi else []                    # GS56: [first (by Encore), last (by the sideline)]
    scw = p['club']; scw_top = scw['y0'] + (scw['N'] - 1) * scw['R']; scw_back = scw['o0'] + scw['N'] * scw['D']
    ysof_ = up['y0'] - up['R'] - p['deck_front_drop']
    cw_bands = p['suite_bands']                          # GS55: same suite levels as the sidelines
    for (i0, cnt) in runs([z == 'side' or w for z, w in zip(Z, wrap)]):
        # club tier (red between the 25s)
        def _red(ii):
            mx, mz = seg_mid(L0, ii)
            return Z[ii] == 'side' and (abs(mz) <= p['red_z'] if mx < 0 else mz <= 23.0)   # GS58 (clear photos)
        # GS63 (user: gaps between the red and blue club sections on both sidelines, like the photos): the first
        # segment beyond each end of a red block is a stair / vomitory gap with a back wall, no seats
        stat = []
        for j in range(cnt):
            ii = (i0 + j) % n
            if CORNER_W[ii]:
                stat.append((ii, 'skip')); continue
            if _red(ii):
                stat.append((ii, 'red'))
            elif Z[ii] == 'side' and (_red((ii - 1) % n) or _red((ii + 1) % n)):
                stat.append((ii, 'gap'))
            else:
                stat.append((ii, 'navy'))
        j = 0
        while j < len(stat):
            ii, st = stat[j]
            if st == 'skip':
                j += 1; continue
            if st == 'gap':
                GAPSEG.add(ii)
                cb_g = cl['o0'] + cl['N'] * cl['D']
                band(parts['concrete'], L0, ii, 1, cb_g, lower_top, cl['y0'] + (cl['N'] - 1) * cl['R'] + 0.5, both=True)
                band(parts['concrete'], L0, ii, 1, ca, lower_top, cl['y0'] - cl['R'], both=True)
                # GS70 (user: little rectangular hole along a side): close the club tier's sides at both edges of
                # the gap (the hollow under the neighbouring tier showed through as thin slits)
                ct_g = cl['y0'] + (cl['N'] - 1) * cl['R']
                for e_ in (ii, (ii + 1) % n):
                    q = L0[e_]; tg = np.array([-q[3], 0, q[2]])
                    parts['concrete'].quad(at(q, cl['o0'], cl['y0'] - cl['R'] - 1.0), at(q, cl['o0'], cl['y0'] - cl['R'] + 0.2),
                                           at(q, cb_g, ct_g + 0.5), at(q, cb_g, lower_top), n=tg, both=True)
                    parts['concrete'].quad(at(q, cb_g, lower_top), at(q, ca + 0.05, lower_top),
                                           at(q, ca + 0.05, ct_g + 0.5), at(q, cb_g, ct_g + 0.5), n=tg, both=True)
                flat(parts['concrete'], L0, ii, 1, cl['o0'], cb_g, cl['y0'] - cl['R'])           # landing in the gap
                j += 1; continue
            m = 1
            while m < k and j + m < len(stat) and stat[j + m][1] == st:
                m += 1
            seat_section(parts, lambda r, red=(st == 'red'): 'red' if red else 'navy', L0, ii, m, 'club', 'club')
            j += m
        sub = [((i0 + j) % n) for j in range(cnt)]
        for (j0, jc) in runs([not CORNER_W[ii] for ii in sub]):
            j0 = (i0 + j0) % n
            # GS55: the club tier overhangs the back of the lower bowl: LED ribbon on its front edge, sloped soffit
            # GS64 (user): the screen ribbon under the club sections stops in the stair gaps
            subj = [((j0 + t) % n) for t in range(jc)]
            for (r0, rc) in runs([ii not in GAPSEG for ii in subj]):
                band(parts['led'], L0, (j0 + r0) % n, rc, cl['o0'], cl['y0'] - cl['R'] - 1.0, cl['y0'] - cl['R'] + 0.2, led=1)
            soffit(parts['concrete'], L0, j0, jc, cl)
            soffit_wall(parts['concrete'], L0, j0, jc, cl, ca, lower_top)
            club_back = cl['o0'] + cl['N'] * cl['D']
            club_top = cl['y0'] + (cl['N'] - 1) * cl['R']
            flat(parts['concrete'], L0, j0, jc, club_back, p['suite_off'], club_top)
            # suite facade bands
            for y0, y1, kind in p['suite_bands']:
                band(parts[kind], L0, j0, jc, p['suite_off'], y0, y1, led=(3 if y0 < 20 else 0) if kind == 'led' else None)
            for gy0, gy1, kind in p['suite_bands']:      # GS50 (box-seat photo): thin dark frames, a wide one per suite
                if kind == 'glass':
                    mullions(parts['steel'], L0, j0, jc, p['suite_off'] - 0.12, gy0, gy1, every=3.0, w=0.12, frame_w=0.3)
            band(parts['concrete'], L0, j0, jc, p['suite_off'], club_top, p['suite_bands'][0][0])
            # GS30: no mezzanine (it came from third-party renders, not the photos); suite top capped to the deck soffit
            band(parts['concrete'], L0, j0, jc, p['suite_off'], p['suite_bands'][-1][1], ysof_)
        for (j0, jc) in runs([CORNER_W[ii] for ii in sub]):
            j0 = (i0 + j0) % n
            flat(parts['concrete'], L0, j0, jc, scw_back, p['suite_off'], scw_top)          # landing behind the top row
            for y0, y1, kind in cw_bands:                 # suites above the corner tier (lower, shorter levels)
                band(parts[kind], L0, j0, jc, p['suite_off'], y0, y1, led=0 if kind == 'led' else None)
                if kind == 'glass':
                    mullions(parts['steel'], L0, j0, jc, p['suite_off'] - 0.12, y0, y1, every=3.0, w=0.12, frame_w=0.3)
            band(parts['concrete'], L0, j0, jc, p['suite_off'], cw_bands[-1][1], ysof_)
        for ii in sub:
            if CW_ENDS and ii == CW_ENDS[1]:        # GS56 (photo 170): stair gap between the blue corner and red sideline tiers
                band(parts['concrete'], L0, ii, 1, cl['o0'] + cl['N'] * cl['D'], lower_top, cl['y0'] + (cl['N'] - 1) * cl['R'] + 0.5)
            if CW_ENDS and ii == CW_ENDS[0]:        # GS56: no upper deck right beside Encore -- roof the suite block
                flat(parts['concrete'], L0, ii, 1, p['suite_off'], p['suite_off'] + 12.0, ysof_)
                band(parts['concrete'], L0, ii, 1, p['suite_off'] + 12.0, 0.0, ysof_, facing='out')
        # (light truss added after the upper deck, which sets the arm footings)
        # GS7 (user screenshot: a see-through sliver where the sideline meets the corner): radial end walls closing
        # the club / suite levels at each end of the sideline run, both faces.  The outer facades are one-sided, so
        # without these the game showed the backdrop through the hollow behind the corner glazing.
        ysof = up['y0'] - up['R'] - p['deck_front_drop']
        up_back_ = up['o0'] + up['N'] * up['D'] + 0.5
        for e, sgn in ((i0, -1), ((i0 + cnt) % n, 1)):
            q = L0[e % n]
            if q[1] > 0:
                continue        # GS10: the north ends already have the upper-deck support wall here (was z-fighting)
            tang = np.array([-q[3], 0, q[2]]) * sgn
            if q[0] < 0 and q[1] < 0 and any(Z[(e + d) % n] == 'south_corner' for d in (-1, 0)):
                continue        # GS59: the east club tier runs on round the SE corner (no end wall)
            if q[0] > 0 and any((CORNER_W[(e + d) % n] and (e + d) % n != CW_ENDS[1]) or
                                (Z[(e + d) % n] == 'south_corner' and not CORNER_W[(e + d) % n]) for d in (-1, 0)):
                continue        # GS56 (user: big wall beside the seats under Encore): the corner tier runs on here
            # GS56: the club tier's own end profile (it overhangs the lower bowl), then the suites block behind it
            cb_ = cl['o0'] + cl['N'] * cl['D']; ct_ = cl['y0'] + (cl['N'] - 1) * cl['R']
            ys_ = cl['y0'] - cl['R'] - 1.0
            prof = [at(q, cl['o0'], ys_), at(q, cl['o0'], cl['y0'] - cl['R'] + 0.2), at(q, cb_, ct_ + 0.3),
                    at(q, cb_, ys_ + (cl['N'] - 1) * cl['R'])]
            for a_ in range(1, len(prof) - 1):
                parts['concrete'].tri(prof[0], prof[a_], prof[a_ + 1], tang)
                parts['concrete'].tri(prof[0], prof[a_], prof[a_ + 1], -tang)
            parts['concrete'].quad(at(q, cb_, lower_top), at(q, up_back_, lower_top), at(q, up_back_, ysof),
                                   at(q, cb_, ysof), n=tang, both=True)
            parts['concrete'].quad(at(q, ca + 0.2, 0.0), at(q, up_back_, 0.0), at(q, up_back_, lower_top),
                                   at(q, ca + 0.2, lower_top), n=tang, both=True)

    SIDE_RUNS.extend(runs([z == 'side' for z in Z]))      # trusses stay on the straights
    # upper deck: every zone but the north end and the south centre (horseshoe)
    # GS11 (photos 33/34/38): the upper deck wraps round the north corners up to the board ends (were blank towers)
    ncorner = north_corner_mask(L0, Z, p)
    # GS19 (photos 51-53: "the upper level is longer"): the sideline upper deck wraps round into all four corners
    # GS20 (user: too far round at the north end): the wrap is long at the south, short at the north
    ncorner = [c and not w for c, w in zip(ncorner, wrap)]
    # GS16 (photos 49/50): the south corners are OPEN -- the upper deck stops at the sideline ends there
    # GS17 (user: the north end is more open too): the north corners get a lower, shorter corner tier, not the
    # full 26-row upper deck (open above it, as in photos 34/38)
    # GS23 (photos 33/34/44): the second tier runs across the whole north end (in front of / under the board)
    # GS24 (comparison photo): the second tier sits in the corners only (under the board ends), none under its centre
    ntier = [z == 'north' and not g and not w and abs(seg_mid(L0, i)[0]) > p['ntier_x']
             for i, (z, g, w) in enumerate(zip(Z, GATE, wrap))]   # GS63: corner seats start where the board ends
    # GS40 (user overhead, red circles): a separate tier over each south corner starting about half way up the
    # board, open gap between it and the board (yellow circles)
    scorner = [((CORNER_W[i] and i != CW_ENDS[1]) or (z == 'south_corner' and not w)) and not (seg_mid(L0, i)[1] < 0 and p['encore_x'][0] < seg_mid(L0, i)[0] < p['scorn_gap_x'])
               for i, (z, w) in enumerate(zip(Z, wrap))]
    SCORN_GAP[:] = [i for i in range(n) if Z[i] == 'south_corner' and seg_mid(L0, i)[1] < 0
                    and p['encore_x'][0] < seg_mid(L0, i)[0] < p['scorn_gap_x']]
    sc_ = p['scorn']; sc_top = sc_['y0'] + (sc_['N'] - 1) * sc_['R']; sc_back = sc_['o0'] + sc_['N'] * sc_['D']
    scorner_cw = [m and CORNER_W[i] for i, m in enumerate(scorner)]          # GS66: under the wrapped upper deck -- the club tier
    scorner_w = [m and seg_mid(L0, i)[0] > 0 and not CORNER_W[i] for i, m in enumerate(scorner)]
    # GS61 (user: the stair gap between the blue corner tier and the red / blue sideline club seats, both sides)
    se_gap = [i for i in range(n) if Z[i] == 'south_corner' and seg_mid(L0, i)[0] < 0 and Z[(i - 1) % n] == 'side']
    scorner_e = [m and not w_ and not CORNER_W[i] and i not in se_gap for i, (m, w_) in enumerate(zip(scorner, scorner_w))]
    for i_ in se_gap:
        band(parts['concrete'], L0, i_, 1, cl['o0'] + cl['N'] * cl['D'], lower_top, cl['y0'] + (cl['N'] - 1) * cl['R'] + 0.5)   # GS62: stair-gap back wall
    ntier_b = [t and BOARD_OVER[i] for i, t in enumerate(ntier)]      # GS64: under the board ends -- lower tier, gap below the board
    ntier_o = [t and not BOARD_OVER[i] for i, t in enumerate(ntier)]
    for tmask, tname in (([(z == 'side' or w) and not (CW_ENDS and i == CW_ENDS[0]) for i, (z, w) in enumerate(zip(Z, wrap))], 'upper'), (ntier_o, 'ncorn'), (ntier_b, 'ncorn_b'), (scorner_e, 'scorn'), (scorner_cw, 'club'),
                         (scorner_w, 'scorn_w')):
        up = p[tname]
        up_back = up['o0'] + up['N'] * up['D']
        up_top = up['y0'] + (up['N'] - 1) * up['R']
        for (i0, cnt) in runs(tmask):
            for s in range(0, cnt, k):
                ii = (i0 + s) % n
                mx, mz = seg_mid(L0, ii)
                red_up = tname == 'upper' and Z[ii] == 'side' and mz > p['side_z'] - p['red_upper_z']      # GS4b: red blocks by the north corners
                seat_section(parts, lambda r, ru=red_up: 'red' if ru else 'navy', L0, ii, min(k, cnt - s), tname, 'upper')
            # deck front fascia + soffit
            band(parts['led'], L0, i0, cnt, up['o0'], up['y0'] - up['R'] - p['deck_front_drop'], up['y0'] - up['R'] + 0.3, led=2)
            # GS96 (user: the seats under the Encore float -- no grey wall): there the underside and the void
            # behind it are dark (open concourse look) instead of grey concrete
            enc_ = tname.startswith('scorn') and seg_mid(L0, i0)[0] > 0 and seg_mid(L0, i0)[1] < 0
            sp_ = parts['dark'] if enc_ else parts['concrete']
            if up['o0'] < lower_back:                     # GS55: overhangs the lower bowl -- soffit follows the rake
                soffit(sp_, L0, i0, cnt, up, drop=p['deck_front_drop'])
                soffit_wall(sp_, L0, i0, cnt, up, ca, lower_top, drop=p['deck_front_drop'])
            else:
                flat(parts['concrete'], L0, i0, cnt, up['o0'], p['suite_off'] + 0.3, up['y0'] - up['R'] - p['deck_front_drop'], up=False)
            # rear parapet, rim cap, outer facade down to the ground
            band(parts['concrete'], L0, i0, cnt, up_back, up_top, up_top + p['rim_h'])
            flat(parts['concrete'], L0, i0, cnt, up_back, up_back + 0.5, up_top + p['rim_h'])
            band(parts['concrete'], L0, i0, cnt, up_back + 0.5, 0.0, up_top + p['rim_h'], facing='out')
            # end caps where the deck stops (north corners, either side of the south-end building): radial profile
            yb = up['y0'] - up['R'] - p['deck_front_drop']
            for e, sgn in ((i0, -1), ((i0 + cnt) % n, 1)):
                q = L0[e]
                # GS96 (user: no grey wall at the end of the seats under the Encore -- that section just floats):
                # no end cap where an Encore-side corner tier meets the gap beside the south board
                if tname.startswith('scorn') and q[0] > 0 and ((e % n) in SCORN_GAP or ((e - 1) % n) in SCORN_GAP):
                    continue
                # GS68 (user: ledges sticking out): the cap is only the tier's own thickness -- its underside
                # follows the raked soffit instead of dropping to a flat ledge at the front-row height
                prof = [(up['o0'], yb), (up['o0'], up['y0'] - up['R'] + 0.3), (up_back, up_top + p['rim_h']),
                        (up_back + 0.5, up_top + p['rim_h']), (up_back + 0.5, yb + (up['N'] - 1) * up['R'])]
                pts = [at(q, o_, y_) for o_, y_ in prof]
                tang = np.array([-q[3], 0, q[2]]) * sgn          # along the loop, pointing out of the run
                for a_ in range(1, len(pts) - 1):
                    parts['concrete'].tri(pts[0], pts[a_], pts[a_ + 1], tang)
                    parts['concrete'].tri(pts[0], pts[a_], pts[a_ + 1], -tang)
                if tname == 'ncorn' or Z[e % n] == 'north' or Z[(e - 1) % n] == 'north':   # support wall under the cap down to the concourse
                    o_s = max(up['o0'], ca)                       # GS68: behind the lower bowl only (was a wedge across it)
                    y_s = yb + (o_s - up['o0']) / max(up_back - up['o0'], 1e-6) * (up['N'] - 1) * up['R']
                    parts['concrete'].quad(at(q, o_s, y_s), at(q, up_back + 0.5, yb + (up['N'] - 1) * up['R']),
                                           at(q, up_back + 0.5, 0.0), at(q, o_s, 0.0), n=tang, both=True)
    # GS51 (user photos): beside the south board, under the start of Encore, a grey wall instead of corner seats --
    # the score / clock board hangs on it (Federals' score board: CLUB_BOARDS 'club_board_s')
    for (i0, cnt) in runs([i in SCORN_GAP for i in range(n)]):
        # GS54 (user: the clock must be inset, not stick out at the seat front): the wall sits at the back of the
        # tier (under the Encore face), with a landing in front of it; the clock is high on it, under the ribbon
        sc_ = p['scorn_w']; ytw = sc_['y0'] + (sc_['N'] - 1) * sc_['R'] - 3.0
        wb_ = sc_['o0'] + sc_['N'] * sc_['D']
        flat(parts['concrete'], L0, i0, cnt, ca, wb_, lower_top)
        band(parts['concrete'], L0, i0, cnt, wb_, lower_top, ytw)
        qm_ = L0[(i0 + cnt // 2) % n]; qn_ = L0[(i0 + cnt) % n]
        cm_ = (np.array(at(qm_, wb_ - 0.5, 0.0)) + np.array(at(qn_, wb_ - 0.5, 0.0))) / 2 if cnt == 1 else np.array(at(qm_, wb_ - 0.5, 0.0))
        nm_ = -np.array([(qm_[2] + qn_[2]) / 2, 0, (qm_[3] + qn_[3]) / 2]); nm_ /= np.linalg.norm(nm_)
        ENCORE_CLOCK.update(centre=(float(cm_[0]), ytw - 1.6, float(cm_[2])), normal=tuple(float(v) for v in nm_))
    up = p['upper']
    up_back = up['o0'] + up['N'] * up['D']
    up_top = up['y0'] + (up['N'] - 1) * up['R']
    # GS37 (photos: grey buildings beside the north board; hills showed through there): a grey block with window
    # bands behind each north-corner tier, from the tier top to the board top
    nc_ = p['ncorn']; ttop_ = nc_['y0'] + (nc_['N'] - 1) * nc_['R']
    tback_ = nc_['o0'] + nc_['N'] * nc_['D']
    tb_ = 45.5      # GS62 (user: the north screen went behind these buildings): back where they were, behind the board line
    ytop_ = p['nb_y0'] + p['nb_h'] - 3.0   # GS43 (user photos 136/137): grey buildings beside the board ends, near its top
    # GS63: under the board ends (no corner seats there now) -- the grey concourse building behind the lower bowl
    nb_ = p['ncorn_b']; nbt_ = nb_['y0'] + (nb_['N'] - 1) * nb_['R']; nbb_ = nb_['o0'] + nb_['N'] * nb_['D']
    for (i0, cnt) in runs(ntier_b):
        flat(parts['concrete'], L0, i0, cnt, nbb_, nbb_ + 1.5, nbt_)                        # walkway behind the top row
        band(parts['concrete'], L0, i0, cnt, nbb_ + 1.5, nbt_, p['nb_y0'] - 0.3)            # concourse wall up to the board
        band(parts['glass'], L0, i0, cnt, nbb_ + 1.45, nbt_ + 0.6, p['nb_y0'] - 0.8)
    for (i0, cnt) in runs(ntier):
        # GS69 (user: floating walls beside the north board): the grey buildings and their end walls are gone;
        # just the concourse deck behind the corner tier and a low back wall
        flat(parts['concrete'], L0, i0, cnt, tback_, tb_, ttop_)
        band(parts['concrete'], L0, i0, cnt, tb_, ttop_, ttop_ + 1.1, both=True)
    # (GS23 light-rig masts and corner club building removed in GS24: they read as boxes beside the board)
    # GS25 (photos 51/53/71): Encore Terrace -- a glass club building over the south-west corner, between the
    # banner building and the upper deck: concrete base, two glazed floors, a glass terrace rail and a roof canopy
    eb = sc_top - 3.0             # GS46 (photos 149-151): glass floors at board-top height, name band at banner height
    for (i0, cnt) in runs(encore):
        o_ = sc_back + 0.6
        band(parts['concrete'], L0, i0, cnt, ca, lower_top, lower_top + 1.5)
        band(parts['led'], L0, i0, cnt, ca, lower_top + 1.5, lower_top + 2.5, led=1)
        # GS28 (user: reads as a big dark slab at night): lit interiors, an LED sign band, white frame lines
        # GS45 (Encore photos): dark slab edge, glass floor, out-of-town scores ribbon, glass floor, a tall pale
        # name band with a dark screen, and an open lattice canopy on posts above
        for y0_, y1_, kind in ((eb - 2.2, eb - 1.0, 'led'), (eb - 1.0, eb, 'dark'), (eb, eb + 3.4, 'glass'), (eb + 3.4, eb + 4.6, 'led'),
                               (eb + 4.6, eb + 8.0, 'glass'), (eb + 8.0, eb + 8.6, 'dark'),
                               (eb + 8.6, eb + 12.6, 'white')):
            band(parts[kind], L0, i0, cnt, o_, y0_, y1_, led=2 if kind == 'led' else None)
        qa, qb = L0[(i0 + cnt - 2) % n], L0[(i0 + cnt) % n]
        pa_, pb_ = np.array(at(qa, o_ - 0.08, 0.0)), np.array(at(qb, o_ - 0.08, 0.0))
        # GS50 (south-corner photos): the Encore sign starts near the board-side end of the band and its screen ad
        # sits right after it (both were spread along the band)
        bl_ = polyline(L0, i0, cnt, o_ - 0.12, 0.0)
        if bl_[0][0] > bl_[-1][0]:
            bl_ = bl_[::-1]                                    # board-side (smaller x) end first = left from the field
        Lb = arclen(bl_)
        hn = 2.9; wn = hn * 4.43; had = 2.6; wad = had * 3.3     # GS55: sign + screen fill the shorter band
        s0 = 0.6
        # GS51 (user: the building and the sign are one surface): the sign art covers the whole name band; its own
        # grey fills the band either side (columns at s 0 / s0 / s0 + wn / end, u non-uniform: atlas pads are plain grey)
        cols = [np.array(trim(bl_, x_, Lb - x_)[0], float) for x_ in (0.0, s0, s0 + wn)] + [np.array(bl_[-1], float)]
        su0, sv0, su1, sv1 = GA.strips('encore_name')[0][2]
        uu = [su0 + (su1 - su0) * f for f in (0.0, GA.ENCORE_PAD[0], 1.0 - GA.ENCORE_PAD[1], 1.0)]
        nin_b = [np.array([-c_[0], 0, -c_[2]]) / np.hypot(c_[0], c_[2]) for c_ in cols]
        cols = [c_ + n_ * 0.05 for c_, n_ in zip(cols, nin_b)]
        yb0, yb1 = eb + 8.0, eb + 12.6
        parts['art_encore'].grid([[(c_[0], yb1, c_[2]) for c_ in cols], [(c_[0], yb0, c_[2]) for c_ in cols]],
                                 lambda i, j: nin_b[j], [[(u_, sv0) for u_ in uu], [(u_, sv1) for u_ in uu]])
        al = trim(bl_, s0 + wn + 1.0, Lb - (s0 + wn + 1.0 + wad))
        ea, eb_ = np.array(al[0], float), np.array(al[-1], float)
        mid_ = (ea + eb_) / 2
        nin_ = np.array([-mid_[0], 0, -mid_[2]]); nin_ /= np.linalg.norm(nin_)      # toward the field centre
        dv = (eb_ - ea) / np.linalg.norm(eb_ - ea)
        ea, eb_ = ea + nin_ * 0.35, eb_ + nin_ * 0.35
        fa_, fb_ = ea - dv * 0.3 - nin_ * 0.05, eb_ + dv * 0.3 - nin_ * 0.05
        fy0, fy1 = eb + 10.6 - had / 2 - 0.3, eb + 10.6 + had / 2 + 0.3
        parts['dark'].quad((fa_[0], fy0, fa_[2]), (fb_[0], fy0, fb_[2]), (fb_[0], fy1, fb_[2]), (fa_[0], fy1, fa_[2]),
                           n=nin_)                                   # the screen frame
        GA.sign_along(parts['art_encore'], 'encore_ad', [ea, eb_], eb + 10.6 - had / 2, eb + 10.6 + had / 2)
        print('GS50 encore band', round(Lb, 1), 'name', round(wn, 1), 'ad', round(wad, 1))
        for gy0, gy1 in ((eb, eb + 3.4), (eb + 4.6, eb + 8.0)):     # GS50: thin dark frames (photos)
            mullions(parts['steel'], L0, i0, cnt, o_ - 0.1, gy0, gy1, every=2.5, w=0.12, frame_w=0.25)
        # GS50 (south-corner photos): white terrace balustrade in front of the glass, just above the LED ribbon
        band(parts['white'], L0, i0, cnt, o_ - 0.45, eb + 5.55, eb + 5.75, both=True)
        mullions(parts['white'], L0, i0, cnt, o_ - 0.45, eb + 4.6, eb + 5.55, every=1.2, w=0.1, frame_w=0.15)
        flat(parts['concrete'], L0, i0, cnt, ca, o_ + 16.0, eb + 12.6)
        # GS44 (photos): a pale louvered roof canopy over the whole building, cantilevered toward the field
        for of_ in np.arange(o_ + 0.5, o_ + 16.0, 1.6):          # canopy slats (GS50: back to GS48 -- the photos show a near-solid roof)
            band(parts['white'], L0, i0, cnt, of_, eb + 15.6, eb + 16.0, both=True)
        band(parts['white'], L0, i0, cnt, o_ + 0.3, eb + 12.6, eb + 13.6, both=True)   # glass rail
        for j in range(0, cnt + 1, 2):
            q = L0[(i0 + j) % n]; c = np.array(at(q, o_ + 1.0, 0.0))
            box(parts['steel'], (c[0], eb + 14.3, c[2]), (0.15, 1.7, 0.15))
        band(parts['concrete'], L0, i0, cnt, o_ + 16.0, 0.0, eb + 12.6, facing='out')
        for e, sgn in ((i0, -1), ((i0 + cnt) % n, 1)):
            q = L0[e % n]; tang = np.array([-q[3], 0, q[2]]) * sgn
            parts['concrete'].quad(at(q, o_, eb), at(q, o_ + 16.0, eb), at(q, o_ + 16.0, eb + 12.6), at(q, o_, eb + 12.6),
                                   n=tang, both=True)
    # GS59 (clear photos): a white two-level box on top of the east upper deck near its south end
    upb_ = up['o0'] + up['N'] * up['D']; upt_ = up['y0'] + (up['N'] - 1) * up['R'] + p['rim_h']
    xb_ = -(p['wall_x'] + upb_ - 3.0)
    box(parts['white'], (xb_, upt_ + 3.2, -38.0), (3.0, 3.2, 6.5))
    parts['glass'].quad((xb_ + 3.02, upt_ + 1.2, -44.0), (xb_ + 3.02, upt_ + 1.2, -32.0), (xb_ + 3.02, upt_ + 5.4, -32.0),
                        (xb_ + 3.02, upt_ + 5.4, -44.0), n=np.array([1.0, 0, 0]))
    # GS33 (virtual venue): press boxes on top of the upper decks at the 50 -- one on the west (x+), two on the east
    upb = up['o0'] + up['N'] * up['D']; upt = up['y0'] + (up['N'] - 1) * up['R'] + p['rim_h']
    for sx, zs_ in ((1, (0.0,)), (-1, (-6.0, 6.0))):
        xc = sx * (p['wall_x'] + upb - 1.5)
        for zc in zs_:
            box(parts['concrete'], (xc, upt + 2.6, zc), (2.0, 2.6, 2.6))
            xf_ = xc - sx * 2.02
            parts['glass'].quad((xf_, upt + 1.4, zc - 2.3), (xf_, upt + 1.4, zc + 2.3), (xf_, upt + 4.0, zc + 2.3),
                                (xf_, upt + 4.0, zc - 2.3), n=np.array([-sx, 0, 0.0]))
    # light truss over each sideline upper deck: box beam on raked arms from the deck rim, lamp strip on its face
    to, ty, th, td = p['truss_off'], p['truss_y'], p['truss_h'], p['truss_d']
    for (i0, cnt) in SIDE_RUNS:
        band(parts['steel'], L0, i0, cnt, to, ty - th / 2, ty + th / 2)                       # face (behind the lamps)
        band(parts['steel'], L0, i0, cnt, to + td, ty - th / 2, ty + th / 2, facing='out')    # back
        flat(parts['steel'], L0, i0, cnt, to, to + td, ty + th / 2)                            # top
        flat(parts['steel'], L0, i0, cnt, to, to + td, ty - th / 2, up=False)                  # bottom
        band(parts['lamps'], L0, i0, cnt, to - 0.08, ty - th / 2 + 0.15, ty + th / 2 - 0.15)  # lamp strip
        LAMP_ROWS.append({'line': [list(map(float, q_)) for q_ in polyline(L0, i0, cnt, to - 0.35, ty)],
                          'inward': [[-L0[(i0 + j) % n][2], 0.0, -L0[(i0 + j) % n][3]] for j in range(cnt + 1)],
                          'h': th - 0.5})
        for e, sgn in ((i0, -1), ((i0 + cnt) % n, 1)):                                          # truss end caps
            q = L0[e % n]; tang = np.array([-q[3], 0, q[2]]) * sgn
            parts['steel'].quad(at(q, to, ty - th / 2), at(q, to + td, ty - th / 2), at(q, to + td, ty + th / 2),
                                at(q, to, ty + th / 2), n=tang)
        for s_ in range(0, cnt + 1, p['arm_every']):
            q = L0[(i0 + s_) % n]
            beam(parts['steel'], np.array(at(q, up_back + 0.2, up_top + p['rim_h'])), np.array(at(q, to + td * 0.5, ty)), 0.22)

    # corners: concourse fascia between the lower bowl and the upper deck (glass band in the middle)
    # GS4b (photos 2, 16): the corners are open multi-level steel frames, glazing set back behind them
    yb_ = up['y0'] - up['R'] - p['deck_front_drop']
    lv = [lower_top + 2.5, lower_top + 8.5, yb_]
    # GS31: no south concourse frames behind Encore (they overlapped it: z-fighting in the south-west corner)
    for south, mask in ((False, ntier),):
        nc = p['ncorn'] if mask is not wrap else up
        # (GS24: the north corner concourse follows the second tier)       # GS19: wrapped corners sit under the full upper deck
        ytop = lower_top + 9.6 if south else nc['y0'] - nc['R'] - p['deck_front_drop']   # GS17: under the corner tier
        for (i0, cnt) in runs(mask):
            band(parts['concrete'], L0, i0, cnt, ca, lower_top, lower_top + 1.5)
            band(parts['led'], L0, i0, cnt, ca, lower_top + 1.5, lower_top + 2.5, led=1)
            if mask is wrap:          # GS24: suites wrap the corners like the sidelines (thin glass), not one dark box
                band(parts['concrete'], L0, i0, cnt, ca + 3.0, lower_top + 2.5, p['suite_bands'][0][0])
                for y0_, y1_, kind in p['suite_bands']:
                    band(parts[kind], L0, i0, cnt, ca + 3.0, y0_, y1_, led=(3 if y0_ < 20 else 0) if kind == 'led' else None)
                band(parts['concrete'], L0, i0, cnt, ca + 3.0, p['suite_bands'][-1][1], ytop)
            else:
                band(parts['glass'], L0, i0, cnt, ca + 3.0, lower_top + 2.5, ytop if not south else lower_top + 8.1)   # GS31: patterned glass, not flat dark
            for yl in lv[:2]:
                flat(parts['concrete'], L0, i0, cnt, ca, ca + 3.0, yl)
                flat(parts['concrete'], L0, i0, cnt, ca, ca + 3.0, yl - 0.4, up=False)
                band(parts['steel'], L0, i0, cnt, ca - 0.05, yl - 0.4, yl + 0.35)
            band(parts['steel'], L0, i0, cnt, ca - 0.05, ytop - 0.7, ytop)
            for j in range(0, cnt + 1, 1 if not south else 2):
                q = L0[(i0 + j) % n]
                c = np.array(at(q, ca + 0.3, 0.0))
                box(parts['steel'], (c[0], (lower_top + ytop) / 2, c[2]), (0.35, (ytop - lower_top) / 2, 0.35))
            if south:
                # open roof terrace with a rail, and a steel catwalk bridge further out (photo 49)
                flat(parts['concrete'], L0, i0, cnt, ca, ca + 3.0, ytop)
                band(parts['concrete'], L0, i0, cnt, ca, ytop, ytop + 1.1)
                flat(parts['concrete'], L0, i0, cnt, ca + 9.0, ca + 11.5, lower_top + 14.0)
                flat(parts['concrete'], L0, i0, cnt, ca + 9.0, ca + 11.5, lower_top + 13.6, up=False)
                band(parts['concrete'], L0, i0, cnt, ca + 9.0, lower_top + 14.0, lower_top + 15.1)
            else:
                flat(parts['concrete'], L0, i0, cnt, ca, nc['o0'], ytop, up=False)
    # GS38 (photos 128/129/49): the south-east corner is an open steel walkway structure -- three open deck levels
    # on columns (the top one level with the upper-deck rim) linking the upper deck to the banner tower; sky between
    for (i0, cnt) in runs([z == 'south_corner' and not w and not e for z, w, e in zip(Z, wrap, encore)]):
        band(parts['concrete'], L0, i0, cnt, ca, lower_top, lower_top + 1.5)
        band(parts['led'], L0, i0, cnt, ca, lower_top + 1.5, lower_top + 2.5, led=1)
        dk0, dk1 = sc_back + 1.5, sc_back + 9.5          # GS41: standalone 3-level steel walkway behind the landing
        for yd in (sc_top - 4.0, sc_top + 1.5, p['sb_y0'] + p['sb_h'] + 0.5):   # GS42: lower; top level ~ board top
            flat(parts['concrete'], L0, i0, cnt, dk0, dk1, yd)
            flat(parts['dark'], L0, i0, cnt, dk0, dk1, yd - 0.6, up=False)
            band(parts['dark'], L0, i0, cnt, dk0 - 0.05, yd - 0.6, yd)
            band(parts['white'], L0, i0, cnt, dk0 - 0.1, yd + 0.95, yd + 1.1, both=True)     # rail
        ytt = p['sb_y0'] + p['sb_h'] + 0.5
        for j in range(0, cnt + 1, 2):
            q = L0[(i0 + j) % n]
            for o_ in (dk0 + 0.4, dk1 - 0.4):
                c = np.array(at(q, o_, 0.0))
                box(parts['dark'], (c[0], (lower_top + 1.5 + ytt) / 2, c[2]), (0.3, (ytt - lower_top - 1.5) / 2, 0.3))

    # north end: concourse wall behind the lower bowl, the big curved board above it, outer wall
    for (i0, cnt) in runs([z == 'north' and not g and not c for z, g, c in zip(Z, GATE, ntier)]):
        band(parts['concrete'], L0, i0, cnt, ca, lower_top, lower_top + 2.5)
        band(parts['concrete'], L0, i0, cnt, ca + 0.4, 0.0, lower_top + 2.5, facing='out')
    nb = loop(p['nb_off'])
    north_pts = sorted([q for q in nb if q[1] > 0], key=lambda q: math.atan2(q[1], q[0]))
    cum = [0.0]
    for i in range(1, len(north_pts)):
        cum.append(cum[-1] + math.hypot(north_pts[i][0] - north_pts[i - 1][0], north_pts[i][1] - north_pts[i - 1][1]))
    mid = min(range(len(north_pts)), key=lambda i: abs(north_pts[i][0]))
    sel = [q for q, s in zip(north_pts, cum) if abs(s - cum[mid]) <= p['nb_len'] / 2]
    # GS43 (photos: a long, gently curved ribbon, not wrapped round the corners): shallow arc, radius 160 m
    zc_, Rb_, hwb_ = p['wall_z'] + p['nb_off'], 160.0, p['nb_len'] / 2 - 1.0
    sel = []
    for x_ in np.linspace(hwb_, -hwb_, 25):
        nx_, nz_ = x_ / Rb_, 1.0; ln_ = math.hypot(nx_, nz_)
        sel.append((float(x_), float(zc_ - x_ * x_ / (2 * Rb_)), nx_ / ln_, nz_ / ln_))
    y0, y1, d = p['nb_y0'], p['nb_y0'] + p['nb_h'], p['nb_depth']
    scr_lo = [(q[0], y0, q[1]) for q in sel]; scr_hi = [(q[0], y1, q[1]) for q in sel]
    # GS4c (user: "the video doesn't quite fit"): black only behind the video; the rest of the board is navy
    # LED panels (the north_board_left/right art goes there in GS5).  The centre of the north end is straight.
    arc = [0.0]
    for i in range(1, len(sel)):
        arc.append(arc[-1] + math.hypot(sel[i][0] - sel[i - 1][0], sel[i][1] - sel[i - 1][1]))
    s_mid = np.interp(0.0, [q[0] for q in sel], arc) if sel[0][0] < sel[-1][0] else \
        np.interp(0.0, [q[0] for q in sel[::-1]], arc[::-1])

    def at_arc(s_):
        return tuple(np.interp(s_, arc, [q[k] for q in sel]) for k in range(4))
    hs = p['nb_screen_w'] / 2
    pieces = [('ribbon', [q for q, s_ in zip(sel, arc) if s_ < s_mid - hs] + [at_arc(s_mid - hs)]),
              ('dark', [at_arc(s_mid - hs)] + [q for q, s_ in zip(sel, arc) if s_mid - hs < s_ < s_mid + hs] + [at_arc(s_mid + hs)]),   # GS72: follow the arc -- the 2-point chord sat 2.6 m in FRONT of the video marker and hid it
              ('ribbon', [at_arc(s_mid + hs)] + [q for q, s_ in zip(sel, arc) if s_ > s_mid + hs])]
    fwd = 0.25                    # GS10: board face 25 cm proud of the tower bands it shares a loop offset with (z-fight)
    for part_, pts_ in pieces:
        lo_ = [(q[0] - q[2] * fwd, y0, q[1] - q[3] * fwd) for q in pts_]
        hi_ = [(q[0] - q[2] * fwd, y1, q[1] - q[3] * fwd) for q in pts_]
        parts[part_].grid([lo_, hi_], lambda i, j, pts_=pts_: np.array([-pts_[j][2], 0, -pts_[j][3]]))
    bk_lo = [(q[0] + q[2] * d, y0 - 1.2, q[1] + q[3] * d) for q in sel]
    bk_hi = [(q[0] + q[2] * d, y1 + 1.2, q[1] + q[3] * d) for q in sel]
    parts['dark'].grid([bk_lo, bk_hi], lambda i, j: np.array([sel[j][2], 0, sel[j][3]]))      # GS11: black board box
    parts['dark'].grid([scr_hi, bk_hi], lambda i, j: np.array([0, 1.0, 0]))
    parts['dark'].grid([bk_lo, scr_lo], lambda i, j: np.array([0, -1.0, 0]))
    for e in (0, -1):            # end caps
        q = sel[e]; o = 1 if e == 0 else -1
        a_ = np.array([q[0], y0 - 1.2, q[1]]); b_ = np.array([q[0] + q[2] * d, y0 - 1.2, q[1] + q[3] * d])
        tang = np.array([sel[1][0] - sel[0][0], 0, sel[1][1] - sel[0][1]]) if e == 0 else np.array([sel[-1][0] - sel[-2][0], 0, sel[-1][1] - sel[-2][1]])
        parts['dark'].quad(a_, b_, b_ + [0, y1 - y0 + 2.4, 0], a_ + [0, y1 - y0 + 2.4, 0], n=-tang if e == 0 else tang)
    for q in sel[::3]:
        box(parts['steel'], (q[0] + q[2] * d * 0.5, (y0 - 1.2) / 2, q[1] + q[3] * d * 0.5), (0.8, (y0 - 1.2) / 2, 0.8))
    # north-corner towers on the north segments the board doesn't span (closes the gap to the upper-deck ends)
    on_board = set()
    for q in sel:
        on_board.add(min(range(n), key=lambda i: (nb[i][0] - q[0]) ** 2 + (nb[i][1] - q[1]) ** 2))
    tower = [Z[i] == 'north' and not (i in on_board and (i + 1) % n in on_board) for i in range(n)]
    # GS4 (aerials 15/16): behind the board a curved, glass-fronted building from the plaza up to the board top
    board_mask = [i in on_board and (i + 1) % n in on_board for i in range(n)]
    gb0, gb1 = p['nb_off'] + d + 0.5, p['nb_off'] + d + 14.0
    # GS69 (user: floating walls at the north board ends): the old building behind the board followed the stand
    # loop, not the board, so its end walls and roof stuck out beside the board -- removed (GS67 glazed wall stays)
    ty_, td_ = p['tower_y'], p['tower_d']
    for (i0, cnt) in runs([False] * n):            # GS11: towers replaced by the wrapped upper deck
        band(parts['concrete'], L0, i0, cnt, ca, lower_top + 2.5, lower_top + 6.0)
        band(parts['glass'], L0, i0, cnt, ca, lower_top + 6.0, lower_top + 12.0)
        band(parts['concrete'], L0, i0, cnt, ca, lower_top + 12.0, lower_top + 13.5)
        band(parts['glass'], L0, i0, cnt, ca, lower_top + 13.5, ty_ - 3.0)
        band(parts['concrete'], L0, i0, cnt, ca, ty_ - 3.0, ty_)
        flat(parts['concrete'], L0, i0, cnt, ca, ca + td_, ty_)
        band(parts['concrete'], L0, i0, cnt, ca + td_, 0.0, ty_, facing='out')
        for e, sgn in ((i0, -1), ((i0 + cnt) % n, 1)):
            q = L0[e % n]; tang = np.array([-q[3], 0, q[2]]) * sgn
            parts['concrete'].quad(at(q, ca, 0.0), at(q, ca + td_, 0.0), at(q, ca + td_, ty_), at(q, ca, ty_), n=tang, both=True)
    # GS4b (photo 4): two small scoreboards flanking the red club seats on the west sideline; Federals' live-digit
    # boards are moved onto these faces by the writer (CLUB_BOARDS)
    xf = p['wall_x'] + p['suite_off'] - 0.9
    # GS49 (user: hide the leftover board on the west suites): the video club board (k0 + its frame) goes out of
    # sight; the score / clock board moves to the Encore corner, where the real stadium has its clock (photos)
    CLUB_BOARDS['club_board_n'] = {'centre': (0.0, -1.0e5, 0.0), 'normal': (-1.0, 0.0, 0.0), 'width': p['club_board_w']}
    SCREENS['club_board_n_screen'] = (0.0, -1.0e5, 0.0)
    cw = p['club_board_w'] * 0.5
    nrm = np.array(ENCORE_CLOCK['normal']); nrm /= np.linalg.norm(nrm)
    CLUB_BOARDS['club_board_s'] = {'centre': ENCORE_CLOCK['centre'], 'normal': tuple(nrm), 'width': cw}
    cxyz = np.array(ENCORE_CLOCK['centre'])
    box(parts['dark'], tuple(cxyz - nrm * 0.5), (cw / 2 + 0.25, cw * 0.37 + 0.25, 0.35),
        axes=(np.array([nrm[2], 0, -nrm[0]]), nrm))                                      # dark backing
    SCREENS['club_board_s_screen'] = tuple(cxyz + nrm * 0.25)
    # GS10 (user photos 30/31): static side panels next to the video (cut from the photos) on curved UV grids,
    # and the LED stats ribbon along the whole board bottom
    led_h, art_off = 1.4, fwd + 0.07
    # GS11 (user: "dynamic info or ads -- out-of-town scores go stale"): next to the video on each side a LIVE
    # scoreboard (Federals' two score/clock boards, moved here by the writer: CLUB_BOARDS 'nb_score_*'), then two
    # static ad columns cut from the user's photos out to the board ends
    gap = 0.3          # GS15 (in-game shot): the video spans ~58 m (0.245 m/unit across, like the south board), so the
                       # live boards went back to the club boards and the ads fill the board outside the video
    for side, cells in (('left', (0, 1)), ('right', (2, 3))):
        if side == 'left':
            a_, b_ = arc[0] + gap, s_mid - hs - gap
        else:
            a_, b_ = s_mid + hs + gap, arc[-1] - gap
        cw = (b_ - a_ - gap) / 2
        for k, cell in enumerate(cells):
            c0_ = a_ + k * (cw + gap); c1_ = c0_ + cw
            ss = np.linspace(c0_, c1_, 6)
            pts_ = [at_arc(v) for v in ss]
            u0, v0, u1, v1 = GA.board_uv(cell)
            lo_ = [(q[0] - q[2] * art_off, y0 + led_h, q[1] - q[3] * art_off) for q in pts_]
            hi_ = [(q[0] - q[2] * art_off, y1 - 0.05, q[1] - q[3] * art_off) for q in pts_]
            us = u0 + (ss - c0_) / cw * (u1 - u0)
            parts['art_board'].grid([lo_, hi_], lambda i, j, pts_=pts_: np.array([-pts_[j][2], 0, -pts_[j][3]]),
                                    [[(u, v1) for u in us], [(u, v0) for u in us]])
            BOARD_ART[cell] = (c0_, c1_)
    ss = np.linspace(arc[0], arc[-1], 40)
    pts_ = [at_arc(v) for v in ss]
    lo_ = [(q[0] - q[2] * art_off, y0, q[1] - q[3] * art_off) for q in pts_]
    hi_ = [(q[0] - q[2] * art_off, y0 + led_h, q[1] - q[3] * art_off) for q in pts_]
    u_ = (ss - ss[0]) / (LED_TILE * led_h)
    sv0, sv1 = 2 / LED_STRIPS + 0.02, 3 / LED_STRIPS - 0.02
    parts['led'].grid([lo_, hi_], lambda i, j, pts_=pts_: np.array([-pts_[j][2], 0, -pts_[j][3]]),
                      [[(u, sv1) for u in u_], [(u, sv0) for u in u_]])
    # GS4d: dark recessed level under the board, sponsor strip and two clocks hung in front of it
    for (i0, cnt) in runs([b and not t for b, t in zip(board_mask, ntier)]):
        # GS11 (photos 33-35): an open steel gantry under the board (you see through it), not a dark wall
        # GS26 (photo 73): the walkway deck runs from the stands back under the board, light concrete, with a rail
        flat(parts['concrete'], L0, i0, cnt, ca, p['nb_off'] + p['nb_depth'] + 14.0, lower_top + 2.5)
        flat(parts['concrete'], L0, i0, cnt, ca, p['nb_off'] + p['nb_depth'] + 14.0, lower_top + 2.0, up=False)
        band(parts['white'], L0, i0, cnt, p['nb_off'] + p['nb_depth'] + 14.0, lower_top + 2.5, lower_top + 3.6, both=True)
        # GS15 (in-game shot: hills showed through the gantry): the glass building's inner face behind it
        pass   # GS25 (drone photo): open behind the gantry -- the plaza shows through (GS15 glass face removed)
        band(parts['led'], L0, i0, cnt, p['nb_off'] + 0.2, y0 - 2.6, y0 - 1.2, led=0)   # GS35: ribbon board under the board
        for j in range(0, cnt + 1, 2):
            q = L0[(i0 + j) % n]; c = np.array(at(q, p['nb_off'] + 0.8, 0.0))
            box(parts['steel'], (c[0], (lower_top + 2.5 + y0 - 1.2) / 2, c[2]), (0.3, (y0 - 1.2 - lower_top - 2.5) / 2, 0.3))
    za = p['wall_z'] + p['nb_off'] - 0.6
    # (GS44 tried hanging it from the board; the 1 pm field photo shows a gap with the walkway fans between: kept low)
    ah, (ay0, ay1) = p['ad_hw'], p['ad_y']
    box(parts['steel'], (0.0, (ay0 + ay1) / 2, za + 0.25), (ah, (ay1 - ay0) / 2, 0.2))
    GA.sign_quads(parts['art_ads'], 'north_ads', (0.0, (ay0 + ay1) / 2), 2 * ah, za, 'south')
    p_clock_y = p['clock_y']
    for cx_ in p['clocks_x']:
        box(parts['dark'], (cx_, p_clock_y, za + 0.3), (1.25, 0.6, 0.3))
        box(parts['steel'], (cx_, (p_clock_y + ay0) / 2, za + 0.4), (0.08, (ay0 - p_clock_y) / 2, 0.08))
    yc = (y0 + y1) / 2
    # GS67 (holes under the north board): a glazed concourse building behind the board line, from the ground to
    # the board bottom, across the whole board (the gateway looks into it, as in the field photos)
    zg_ = p['wall_z'] + p['nb_off'] + p['nb_depth'] + 0.5; hwg_ = p['nb_len'] / 2 + 6.0
    gl_ = [(x_, zg_ - x_ * x_ / 320.0) for x_ in np.linspace(-hwg_, hwg_, 25)]
    parts['concrete'].grid([[(x_, p['nb_y0'] + 0.2, z_) for x_, z_ in gl_], [(x_, 0.0, z_) for x_, z_ in gl_]], lambda i, j: np.array([0, 0, -1.0]))
    for yw in np.arange(2.0, p['nb_y0'] - 2.0, 4.5):
        parts['glass'].grid([[(x_, yw + 2.2, z_ - 0.05) for x_, z_ in gl_], [(x_, yw, z_ - 0.05) for x_, z_ in gl_]], lambda i, j: np.array([0, 0, -1.0]))
    zf = p['wall_z'] + p['nb_off'] - 1.6      # GS72: clear of the curved face across the whole 32 m video   # GS27: 0.75 m proud of the board face (north video never showed)
    SCREENS.update({'north_left': (20.0, yc, zf), 'north_right': (-20.0, yc, zf), 'north_centre': (0.0, yc + 1.3, zf)})   # GS76: video sat ~1.3 m low

    # south centre (GS4d, photos 2/4): board right behind the short tier, banner building on top of it
    zs = -(p['wall_z'] + p['sb_off'])
    hw, sy0, sy1 = p['sb_w'] / 2, p['sb_y0'], p['sb_y0'] + p['sb_h']
    sw = p['sb_screen_w'] / 2                    # GS4c: black screen only behind the video, navy panels beside it
    parts['dark'].quad((-sw, sy0, zs), (sw, sy0, zs), (sw, sy1, zs), (-sw, sy1, zs), n=np.array([0, 0, 1.0]))
    for a_, b_ in ((-hw, -sw), (sw, hw)):
        parts['ribbon'].quad((a_, sy0, zs), (b_, sy0, zs), (b_, sy1, zs), (a_, sy1, zs), n=np.array([0, 0, 1.0]))
    # GS15 (photo 48): an ad column either side of the south video, cut from the photo (tex 19 cells 4/5)
    cw = (sy1 - sy0) * 0.72
    for cell, x_in, sg in ():                            # GS41 (user): the video fills the whole board, no fixed ads
        xa, xb = x_in + sg * 0.2, x_in + sg * (0.2 + cw)
        u0, v0, u1, v1 = GA.board_uv(cell)
        L_, R_ = min(xa, xb), max(xa, xb)
        parts['art_board'].quad((L_, sy1 - 0.1, zs + 0.06), (R_, sy1 - 0.1, zs + 0.06), (R_, sy0 + 0.1, zs + 0.06),
                                (L_, sy0 + 0.1, zs + 0.06), n=np.array([0, 0, 1.0]),
                                uv=((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
    bd = p['bldg_d']
    sx = [abs(seg_mid(L0, i)[0]) for i in range(n) if Z[i] != 'side' and seg_mid(L0, i)[1] < 0 and not south_s[i]]
    bx = min(min(sx) - 3.0, hw) if sx else hw            # base below the corner seats' top only inside the tier
    top0 = sy1 + 0.4
    zb = zs - 0.3                                        # building front
    box(parts['concrete'], (0, (0.0 + lower_top + 0.3) / 2, zb - bd / 2), (bx, (lower_top + 0.3) / 2, bd / 2))
    box(parts['concrete'], (0, (lower_top + 0.3 + top0) / 2, zb - bd / 2), (hw, (top0 - lower_top - 0.3) / 2, bd / 2))
    (px0, px1), (by0, by1) = p['pylon_x'], p['beam_y']
    box(parts['steel'], (0, (top0 + by1) / 2, zs - 3.0 - (bd - 3) / 2), (px0, (by1 - top0) / 2, (bd - 3) / 2))  # GS37: grey panel behind banners (photo)
    box(parts['dark'], (0, (by0 + by1) / 2, zs - 0.6 - 1.2), (px0, (by1 - by0) / 2, 1.2))                      # GS37: charcoal sign beam
    # GS35 (photo 105): each pylon is two plain stepped blocks -- the inner one up to the beam top, the outer one a
    # metre lower and set back; no slots, caps or flags on them (they read as crosses)
    pi = px0 + (px1 - px0) / 2
    for sg in (-1, 1):
        box(parts['concrete'], (sg * (px0 + pi) / 2, (top0 + by1 - 0.2) / 2, zs - 0.8 - 2.5),
            ((pi - px0) / 2, (by1 - 0.2 - top0) / 2, 2.5))
        box(parts['concrete'], (sg * (pi + px1) / 2, (top0 + by1 - 1.2) / 2, zs - 1.4 - 2.5),
            ((px1 - pi) / 2, (by1 - 1.2 - top0) / 2, 2.5))
    # flagpoles behind the beam (one with the flag), as in the photos
    for fx, flag in ():                                  # GS78 (user): flagpoles on the south building removed
        box(parts['white'], (fx, by1 + 4.5, zs - 4.0), (0.08, 4.5, 0.08))
        if flag:
            parts['ribbon'].quad((fx, by1 + 9.0, zs - 4.0), (fx + 2.2, by1 + 9.0, zs - 4.0), (fx + 2.2, by1 + 7.7, zs - 4.0),
                                 (fx, by1 + 7.7, zs - 4.0), n=np.array([0, 0, 1.0]), both=True)
    BANNERS.clear()
    bwid, bht, pitch = p['banner_w'], p['banner_h'], p['banner_pitch']
    for q in range(6):                                   # banner 1 (2001) on the left as seen from the field
        cx_ = (q - 2.5) * pitch                          # facing south, left is east = -x
        yb0 = top0 + 0.25                               # GS35: hang from the beam into the dark bay
        box(parts['steel'], (cx_, (yb0 + bht + by0) / 2, zs - 1.15), (bwid / 2, (by0 - yb0 - bht) / 2, 0.1))
        zq = zs - 1.0
        u0, v0, u1, v1 = GA.banner_uv(q + 1)            # GS5: the user's banner art (tex 80 atlas)
        parts['art_banner'].quad((cx_ - bwid / 2, yb0 + bht, zq), (cx_ + bwid / 2, yb0 + bht, zq),
                                 (cx_ + bwid / 2, yb0, zq), (cx_ - bwid / 2, yb0, zq), n=np.array([0, 0, 1.0]),
                                 uv=((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
        BANNERS.append({'index': q + 1, 'centre': (cx_, yb0 + bht / 2, zq), 'w': bwid, 'h': bht})
    SCREENS['south'] = (-0.2, (sy0 + sy1) / 2, zs + 0.4)   # GS95: measured from the GS94 shot against the banners -- marker -1.0 put the video centre at -0.8 m, 51 m wide   # GS94 (user screenshot): still ~1 m of black on the left at -0.5   # GS90 (user screenshot): video sat ~0.5 m right of the black panel
    # GS5 signs (user art, photos 4/12): Gillette standing on the beam, spaced white STADIUM on its face
    hg = 10.0 / GA.aspect('gillette')
    GA.sign_cutout(parts['art_gillette'], 'gillette', (0.0, by1 + hg / 2 + 0.05), 10.0, zs - 1.2, 'north', cols=12)   # GS45
    GA.sign_quads(parts['art_stadium'], 'stadium_white', (0.0, (by0 + by1) / 2), 12.5, zs - 0.55, 'north')   # GS37: cut-out was garbled
    # north board top, either side of the lighthouse (photos 1/5); the glass building's outer face (optional)
    y1n = p['nb_y0'] + p['nb_h']; zt = p['wall_z'] + p['nb_off'] - 0.1
    # GS6 (photos 1/13): each word ~11.5 m, flush either side of the lighthouse as seen from the field
    hg = 16.0 / GA.aspect('gillette'); hs = 15.0 / GA.aspect('stadium')   # GS47: night photo -- ~40 % bigger
    lift = p['nb_sign_lift']                     # GS6b (user): the words stand on a frame above the board
    GA.sign_cutout(parts['art_gillette'], 'gillette_blue', (11.2, y1n + lift + hg / 2), 16.0, zt, 'south', cols=14)   # GS23 cut to the letters
    GA.sign_cutout(parts['art_stadium'], 'stadium', (-12.6, y1n + lift + hs / 2 + 0.2), 15.0, zt, 'south')
    for cx_, w_ in ((11.2, 16.0), (-12.6, 15.0)):
        for dx in (-0.35, -0.12, 0.12, 0.35):
            box(parts['steel'], (cx_ + dx * w_, y1n + lift / 2, zt + 0.4), (0.1, lift / 2, 0.1))
        box(parts['steel'], (cx_, y1n + lift - 0.1, zt + 0.4), (w_ * 0.4, 0.08, 0.08))
    # GS6: outside the north end, on the glass building's roof edge: Gillette over a navy STADIUM plate, both sides
    gbz = p['wall_z'] + p['nb_off'] + p['nb_depth'] + 14.0 + 0.4
    roof = y1n - 10.0          # GS18: on the facade below the board top (their backs showed above the board in game)
    pw, ph = p['ext_plate']
    for sx in (p['lh_x'] - p['ext_sign_x'], p['lh_x'] + p['ext_sign_x']):
        box(parts['ribbon'], (sx, roof + ph / 2, gbz - 0.15), (pw / 2, ph / 2, 0.15))
        GA.sign_quads(parts['art_stadium'], 'stadium_white', (sx, roof + ph / 2), p['ext_stadium_w'], gbz + 0.02, 'north')
        hg = p['ext_gillette_w'] / GA.aspect('gillette')
        GA.sign_quads(parts['art_gillette'], 'gillette', (sx, roof + ph + hg / 2 + 0.05), p['ext_gillette_w'], gbz - 0.1, 'north')

    # lighthouse (GS6): chamfered-square tower with glazed chamfers, glass band, balcony, glass cab, flat roof
    lx, lz, H = p['lh_x'], p['lh_z'], p['lh_h']
    a0, c0, tp = p['lh_a0'], p['lh_c0'], p['lh_taper']
    a1, c1 = a0 * tp, c0 * tp
    yb, yg, yc = p['lh_body_top'], p['lh_band_top'], p['lh_cab_top']
    # GS6b (user: wider at the base then tapering; terrace wider than the cap; the ladder panels):
    chamfer_prism(parts['lighthouse'], parts['ribbon'], lx, lz, 0.0, yb, a0, c0, a1, c1)     # navy ladder frames
    ladders(parts['white'], lx, lz, 3.0, yb - 1.0, a0, c0, a1, c1, 0.0, yb)                  # pale window panels
    chamfer_prism(parts['lamps'], parts['lamps'], lx, lz, yb, yg, a1, c1, a1, c1)            # GS18: bright glazed band
    ta, tc = a1 * 1.18, c1 * 1.18                                                             # terrace, widest
    chamfer_prism(parts['white'], parts['white'], lx, lz, yg, yg + 0.45, ta, tc, ta, tc, caps=True)
    chamfer_prism(parts['glass'], parts['glass'], lx, lz, yg + 0.45, yg + 1.5, ta - 0.05, tc - 0.02, ta - 0.05, tc - 0.02)
    chamfer_prism(parts['lamps'], parts['lamps'], lx, lz, yg + 0.45, yc, a1 * 0.86, c1 * 0.86, a1 * 0.86, c1 * 0.86)   # glass cab (bright)
    chamfer_prism(parts['white'], parts['white'], lx, lz, yc, H, a1 * 0.95, c1 * 0.95, a1 * 0.95, c1 * 0.95, caps=True)  # roof cap (pale)
    # GS71 (user screenshot: thin see-through slit under the club where tiers / stair gaps meet): at every radial
    # line where the overhang changes (different tier rake, or a tier next to a gap), close the side of the void
    # between the lower bowl and the soffits
    def _sy(td, o_):
        t_, dr_ = td; yb_ = t_['y0'] - t_['R'] - dr_; bk_ = t_['o0'] + t_['N'] * t_['D']
        return yb_ + (o_ - t_['o0']) / (bk_ - t_['o0']) * (t_['N'] - 1) * t_['R']
    for e in range(n):
        a_, b_ = SOFF.get((e - 1) % n), SOFF.get(e)
        if a_ is b_ or (a_ and b_ and a_[0] == b_[0] and a_[1] == b_[1]):
            continue
        q = L0[e]; tg = np.array([-q[3], 0, q[2]])
        tds = [x for x in (a_, b_) if x]
        o_lo = min(x[0]['o0'] for x in tds)
        o_hi = max(ca, max(x[0]['o0'] + x[0]['N'] * x[0]['D'] for x in tds) + 0.5)   # GS74: to the tier back (void behind the soffit wall showed through a gap)
        os_ = np.linspace(o_lo, o_hi, 8)
        for k_ in range(7):
            ys = []
            for o_ in (os_[k_], os_[k_ + 1]):
                vals = [_sy(x, o_) for x in tds if o_ >= x[0]['o0'] - 1e-6]
                lo_ = lower_top if len(vals) < len(tds) or len(tds) == 1 else min(vals)
                hi_ = max(vals) if vals else lower_top
                ys.append((max(lo_, lower_top) if len(tds) == 1 else lo_, hi_))
            if ys[0][1] - ys[0][0] < 0.02 and ys[1][1] - ys[1][0] < 0.02:
                continue
            enc_ = q[0] > 0 and q[1] < 0 and any(x[0] is p['scorn'] or x[0] is p.get('scorn_w') for x in tds)
            (parts['dark'] if enc_ else parts['concrete']).quad(at(q, os_[k_], ys[0][0]), at(q, os_[k_ + 1], ys[1][0]),
                                   at(q, os_[k_ + 1], ys[1][1]), at(q, os_[k_], ys[0][1]), n=tg, both=True)
    if not globals().get('NO_FIX'): fix_coplanar(parts)
    return parts


def stats(parts):
    return {k: (len(prt.T), len(prt.P)) for k, prt in parts.items()}


if __name__ == '__main__':
    ps = build()
    tv = 0
    for k, (t, v) in stats(ps).items():
        tv += v
        print(f'{k:11s} {t:6d} triangles {v:6d} vertices')
    print('total vertices', tv, '| seat rows', len(SEAT_SPANS), '| lamp rows', len(LAMP_ROWS),
          '| seats', sum(r['seats'] for r in SEAT_SPANS), '| sections', SECTION_COUNTER[0])
