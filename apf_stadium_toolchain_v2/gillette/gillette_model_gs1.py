"""GS1: coarse Gillette Stadium (2023+) blockout, procedural.

Frame (toolchain convention): metres, Y up, field centre at the origin, +z = north end (lighthouse, big board),
+x = west sideline.  Game = model x 100 (cm), unmirrored.  Front faces are CCW seen from outside (right-handed).

GS1 is a pipeline test: flat colours, no seat rows, no real lighting.  Proportions are first guesses from public
figures (board 370 x 60 ft, lighthouse 218 ft, OSM footprint) and get replaced from reference photos in GS2+.
Every part is a list of triangles with its own vertices (welded by the writer's packer per draw).
"""
from __future__ import annotations

import math
import numpy as np

# ---- dimensions (metres) -------------------------------------------------------------------------------
P = {
    # rounded-rectangle loop of the field wall (half extents, corner radius)
    'wall_x': 41.0, 'wall_z': 63.0, 'wall_r': 15.0, 'wall_h': 1.4,
    # lower bowl: rises from the wall top outward
    'lower_run': 24.0, 'lower_top': 15.0,
    # sideline middle tier (club + two suite levels), only along the straight sidelines
    'mid_z': 52.0, 'mid_off': 24.0, 'mid_y0': 15.0, 'mid_y1': 31.0, 'mid_bands': [(15.0, 19.0, 'glass'), (19.0, 20.5, 'concrete'),
                                                                                  (20.5, 24.5, 'glass'), (24.5, 26.0, 'concrete'),
                                                                                  (26.0, 30.0, 'glass'), (30.0, 31.0, 'concrete')],
    # upper deck (sidelines + south end); none over the north end
    'upper_off0': 26.0, 'upper_off1': 50.0, 'upper_y0_side': 31.0, 'upper_y1_side': 47.0,
    'upper_y0_end': 20.0, 'upper_y1_end': 38.0,
    # sideline canopies
    'canopy_z': 58.0, 'canopy_off0': 38.0, 'canopy_off1': 54.0, 'canopy_y': 52.0, 'canopy_t': 1.2,
    # north video board (curved, follows the loop): 370 x 60 ft
    'nb_len': 112.8, 'nb_h': 18.3, 'nb_off': 34.0, 'nb_y0': 22.0, 'nb_depth': 2.5,
    # south board on the south upper deck rim
    'sb_w': 50.0, 'sb_h': 12.6, 'sb_y0': 40.0,
    # lighthouse (OSM: x -1.0, z 136.5), 218 ft
    'lh_x': -1.0, 'lh_z': 136.5, 'lh_h': 66.4, 'lh_r0': 5.0, 'lh_r1': 3.4, 'lh_gallery_y': 54.0,
    # outer facade
    'facade_off': 52.0,
    'seg': 6.0,         # target segment length along the straights (m)
    'arc_k': 10,        # segments per corner arc (same at every offset, so rings line up)
}

COLORS = {          # sRGB, first guesses (navy / red / silver palette); seat colours to confirm from photos
    'concrete': '#bdb8ad', 'seat_lower': '#2a3a5c', 'seat_upper': '#2a3a5c', 'glass': '#1f2d3a', 'dark': '#14171b',
    'white': '#e8e8e4', 'wall': '#1b2a4a', 'steel': '#8c949a', 'lighthouse': '#dcdad2', 'lantern': '#2c3e4e',
}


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
        if n is not None and fn @ np.asarray(n, float) < 0:       # make it face n (CCW front)
            b, c = c, b
            uv = (uv[0], uv[2], uv[1])
            fn = -fn
        i = len(self.P)
        self.P += [a, b, c]
        self.N += [fn] * 3
        self.UV += [np.asarray(u, float) for u in uv]
        self.T.append((i, i + 1, i + 2))

    def quad(self, a, b, c, d, n=None, both=False):
        """a-b-c-d around the quad; faces n (or its own winding).  both=True also emits the back face."""
        for nn in ([n] if not both else [n, -np.asarray(n, float)]):
            self.tri(a, b, c, nn, ((0, 0), (1, 0), (1, 1)))
            self.tri(a, c, d, nn, ((0, 0), (1, 1), (0, 1)))

    def arrays(self):
        if not self.T:
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3), int)
        return np.array(self.P), np.array(self.N), np.array(self.UV), np.array(self.T, int)


# ---- the loop ----------------------------------------------------------------------------------------------
def loop(off, seg=None, p=P):
    """Points of the rounded rectangle offset outward by `off`: list of (x, z, nx, nz) (n = outward normal),
    anticlockwise seen from above (+y), closed (last != first)."""
    X, Z, R = p['wall_x'] - p['wall_r'], p['wall_z'] - p['wall_r'], p['wall_r'] + off
    seg = seg or p['seg']
    pts = []
    corners = [(X, Z, 0.0), (-X, Z, 90.0), (-X, -Z, 180.0), (X, -Z, 270.0)]
    # straight sides between corners; go anticlockwise: +x side (z from -Z to Z), north, -x side, south
    def straight(x0, z0, x1, z1, nx, nz):
        L = math.hypot(x1 - x0, z1 - z0)
        k = max(1, int(round(L / seg)))
        for i in range(k):
            t = i / k
            pts.append((x0 + (x1 - x0) * t, z0 + (z1 - z0) * t, nx, nz))
    def arc(cx, cz, a0):
        k = p['arc_k'] if seg == p['seg'] else max(2, int(round(R * math.pi / 2 / seg)))
        for i in range(k):
            a = math.radians(a0 + 90.0 * i / k)
            pts.append((cx + R * math.cos(a), cz + R * math.sin(a), math.cos(a), math.sin(a)))
    straight(X + R, -Z, X + R, Z, 1, 0); arc(X, Z, 0.0)
    straight(X, Z + R, -X, Z + R, 0, 1); arc(-X, Z, 90.0)
    straight(-X - R, Z, -X - R, -Z, -1, 0); arc(-X, -Z, 180.0)
    straight(-X, -Z - R, X, -Z - R, 0, -1); arc(X, -Z, 270.0)
    return pts


def ring(part, off0, y0, off1, y1, keep=None, up=True, p=P):
    """Surface between loop(off0) at height y0 and loop(off1) at height y1, facing up (toward the field side
    above) or down.  keep(x, z) filters segments by the inner loop point."""
    a, b = loop(off0, p=p), loop(off1, p=p)
    assert len(a) == len(b)
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        if keep and not (keep(a[i][0], a[i][1]) and keep(a[j][0], a[j][1])):
            continue
        q0 = (a[i][0], y0, a[i][1]); q1 = (a[j][0], y0, a[j][1])
        r0 = (b[i][0], y1, b[i][1]); r1 = (b[j][0], y1, b[j][1])
        # normal: up and toward the field (inward) for seating slopes
        nx, nz = a[i][2], a[i][3]
        rise, run = y1 - y0, off1 - off0
        n_ = np.array([-nx * rise, run, -nz * rise]); n_ /= np.linalg.norm(n_)
        part.quad(q0, q1, r1, r0, n_ if up else -n_)


def wall_band(part, off, y0, y1, keep=None, facing='in', p=P, both=False):
    """Vertical band on loop(off) from y0 to y1, facing the field ('in') or away ('out')."""
    a = loop(off, p=p)
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        if keep and not (keep(a[i][0], a[i][1]) and keep(a[j][0], a[j][1])):
            continue
        s = -1 if facing == 'in' else 1
        nrm = np.array([s * a[i][2], 0, s * a[i][3]])
        part.quad((a[i][0], y0, a[i][1]), (a[j][0], y0, a[j][1]), (a[j][0], y1, a[j][1]), (a[i][0], y1, a[i][1]), nrm, both=both)


def box(part, c, half, both=False):
    cx, cy, cz = c; hx, hy, hz = half
    v = lambda sx, sy, sz: (cx + sx * hx, cy + sy * hy, cz + sz * hz)
    faces = [((1, 0, 0), [v(1, -1, -1), v(1, -1, 1), v(1, 1, 1), v(1, 1, -1)]),
             ((-1, 0, 0), [v(-1, -1, 1), v(-1, -1, -1), v(-1, 1, -1), v(-1, 1, 1)]),
             ((0, 1, 0), [v(-1, 1, -1), v(1, 1, -1), v(1, 1, 1), v(-1, 1, 1)]),
             ((0, -1, 0), [v(-1, -1, 1), v(1, -1, 1), v(1, -1, -1), v(-1, -1, -1)]),
             ((0, 0, 1), [v(1, -1, 1), v(-1, -1, 1), v(-1, 1, 1), v(1, 1, 1)]),
             ((0, 0, -1), [v(-1, -1, -1), v(1, -1, -1), v(1, 1, -1), v(-1, 1, -1)])]
    for n, q in faces:
        part.quad(*q, n=np.array(n, float), both=both)


def frustum(part, cx, cz, y0, y1, r0, r1, k=8, cap=True):
    for i in range(k):
        a0, a1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
        p0 = (cx + r0 * math.cos(a0), y0, cz + r0 * math.sin(a0)); p1 = (cx + r0 * math.cos(a1), y0, cz + r0 * math.sin(a1))
        q0 = (cx + r1 * math.cos(a0), y1, cz + r1 * math.sin(a0)); q1 = (cx + r1 * math.cos(a1), y1, cz + r1 * math.sin(a1))
        am = (a0 + a1) / 2
        part.quad(p0, p1, q1, q0, np.array([math.cos(am), 0.3 * (r0 - r1) / max(y1 - y0, 1e-6), math.sin(am)]))
        if cap and r1 > 0.01:
            part.tri((cx, y1, cz), q0, q1, (0, 1, 0))


# ---- build ---------------------------------------------------------------------------------------------
def build(p=P):
    parts = {k: Part(k) for k in ('wall', 'seat_lower', 'seat_upper', 'concrete', 'glass', 'dark', 'white', 'steel',
                                  'lighthouse', 'lantern')}
    side = lambda x, z: abs(z) <= p['mid_z'] and abs(x) > p['wall_x'] - 1
    no_north = lambda x, z: not (z > p['wall_z'] - p['wall_r'] - 1)
    # field wall (pads) + its top cap
    wall_band(parts['wall'], 0.0, 0.0, p['wall_h'])
    ring(parts['concrete'], 0.0, p['wall_h'], 0.6, p['wall_h'])
    # lower bowl (seat-coloured slope) all round
    ring(parts['seat_lower'], 0.6, p['wall_h'], p['lower_run'], p['lower_top'])
    # back of the lower bowl: concourse fascia on the ends / corners (the sidelines get the club + suites)
    wall_band(parts['dark'], p['lower_run'], p['lower_top'], p['lower_top'] + 4.0, keep=lambda x, z: not side(x, z))
    # sideline middle tier bands (club + suites)
    for y0, y1, kind in p['mid_bands']:
        wall_band(parts['glass' if kind == 'glass' else 'concrete'], p['mid_off'], y0, y1, keep=side)
    # suite floors as a flat ring under the upper deck on the sides (so the deck reads as overhanging)
    ring(parts['concrete'], p['mid_off'], p['mid_y1'], p['upper_off0'], p['mid_y1'], keep=side)
    # upper deck: sidelines high, south end lower, nothing at the north end
    def upper_keep(x, z):
        return no_north(x, z)
    a = loop(p['upper_off0']); b = loop(p['upper_off1'])
    for i in range(len(a)):
        j = (i + 1) % len(a)
        if not (upper_keep(a[i][0], a[i][1]) and upper_keep(a[j][0], a[j][1])):
            continue
        def ys(q):
            s = 1.0 if abs(q[1]) <= p['mid_z'] else max(0.0, 1.0 - (abs(q[1]) - p['mid_z']) / 25.0)
            y0 = p['upper_y0_end'] + (p['upper_y0_side'] - p['upper_y0_end']) * s
            y1 = p['upper_y1_end'] + (p['upper_y1_side'] - p['upper_y1_end']) * s
            return y0, y1
        (y0i, y1i), (y0j, y1j) = ys(a[i]), ys(a[j])
        q0 = (a[i][0], y0i, a[i][1]); q1 = (a[j][0], y0j, a[j][1])
        r0 = (b[i][0], y1i, b[i][1]); r1 = (b[j][0], y1j, b[j][1])
        nrm = np.array([-a[i][2] * (y1i - y0i), p['upper_off1'] - p['upper_off0'], -a[i][3] * (y1i - y0i)])
        parts['seat_upper'].quad(q0, q1, r1, r0, nrm / np.linalg.norm(nrm))
        # deck front fascia (vertical, facing the field) from the tier below up to the deck front
        lo = p['mid_y1'] if abs(a[i][1]) <= p['mid_z'] and abs(a[i][0]) > p['wall_x'] else p['lower_top'] + 4.0
        if y0i > lo + 0.2:
            parts['concrete'].quad((a[i][0], lo, a[i][1]), (a[j][0], lo, a[j][1]), (a[j][0], y0j, a[j][1]), (a[i][0], y0i, a[i][1]),
                                   np.array([-a[i][2], 0, -a[i][3]]))
        # rear wall of the upper deck (outer facade), facing out
        parts['concrete'].quad((b[i][0], 0.0, b[i][1]), (b[j][0], 0.0, b[j][1]), (b[j][0], y1j + 2.0, b[j][1]), (b[i][0], y1i + 2.0, b[i][1]),
                               np.array([b[i][2], 0, b[i][3]]))
        # rim cap
        parts['concrete'].quad((b[i][0], y1i + 2.0, b[i][1]), (b[j][0], y1j + 2.0, b[j][1]), (b[j][0], y1j, b[j][1]), (b[i][0], y1i, b[i][1]),
                               np.array([-a[i][2], 0.2, -a[i][3]]))
    # north end: outer wall behind the lower bowl (no upper deck), facing out and in
    north = lambda x, z: not no_north(x, z)
    wall_band(parts['concrete'], p['lower_run'], 0.0, p['lower_top'] + 4.0, keep=north, facing='out')
    # sideline canopies (double-sided white slabs) on both sides
    for sx in (1, -1):
        x0 = sx * (p['wall_x'] + p['canopy_off0']); x1 = sx * (p['wall_x'] + p['canopy_off1'])
        z0, z1, y = -p['canopy_z'], p['canopy_z'], p['canopy_y']
        parts['white'].quad((x0, y, z0), (x0, y, z1), (x1, y + 2.0, z1), (x1, y + 2.0, z0), np.array([0, 1, 0.0]), both=True)
        # canopy front edge beam
        parts['steel'].quad((x0, y - 1.5, z0), (x0, y - 1.5, z1), (x0, y, z1), (x0, y, z0), np.array([-sx, 0, 0.0]))
        # support masts at the back
        for zz in np.linspace(z0, z1, 6):
            box(parts['steel'], (x1, (y + 2.0) / 2, zz), (0.6, (y + 2.0) / 2, 0.6))
    # north video board: curved panel on loop(nb_off) around the north arc, centred on x = 0
    nb = loop(p['nb_off'], seg=3.0)
    north_pts = [q for q in nb if q[1] > 0]
    # order by angle from +x through +z to -x and take the run whose arc length ~ nb_len around x = 0
    north_pts.sort(key=lambda q: math.atan2(q[1], q[0]))          # from the +x side through +z to the -x side
    cum = [0.0]
    for i in range(1, len(north_pts)):
        cum.append(cum[-1] + math.hypot(north_pts[i][0] - north_pts[i - 1][0], north_pts[i][1] - north_pts[i - 1][1]))
    mid = min(range(len(north_pts)), key=lambda i: abs(north_pts[i][0]))
    sel = [q for q, s in zip(north_pts, cum) if abs(s - cum[mid]) <= p['nb_len'] / 2]
    y0, y1, d = p['nb_y0'], p['nb_y0'] + p['nb_h'], p['nb_depth']
    for i in range(len(sel) - 1):
        a_, b_ = sel[i], sel[i + 1]
        n_in = np.array([-a_[2], 0, -a_[3]])
        parts['dark'].quad((a_[0], y0, a_[1]), (b_[0], y0, b_[1]), (b_[0], y1, b_[1]), (a_[0], y1, a_[1]), n_in)       # screen
        ao = (a_[0] + a_[2] * d, a_[1] + a_[3] * d); bo = (b_[0] + b_[2] * d, b_[1] + b_[3] * d)
        parts['steel'].quad((ao[0], y0 - 1, ao[1]), (bo[0], y0 - 1, bo[1]), (bo[0], y1 + 1, bo[1]), (ao[0], y1 + 1, ao[1]), -n_in)  # back
        parts['steel'].quad((a_[0], y1, a_[1]), (b_[0], y1, b_[1]), (bo[0], y1 + 1, bo[1]), (ao[0], y1 + 1, ao[1]), np.array([0, 1, 0.0]))  # top
        parts['steel'].quad((ao[0], y0 - 1, ao[1]), (bo[0], y0 - 1, bo[1]), (b_[0], y0, b_[1]), (a_[0], y0, a_[1]), np.array([0, -1, 0.0]))  # bottom
    # supports under the board down to the plaza
    for q in sel[::4]:
        box(parts['steel'], (q[0] + q[2] * d * 0.5, y0 / 2, q[1] + q[3] * d * 0.5), (0.7, y0 / 2, 0.7))
    # south board on the south upper-deck rim
    zs = -(p['wall_z'] + p['upper_off1']) - 0.5
    hw, sy0, sy1 = p['sb_w'] / 2, p['sb_y0'], p['sb_y0'] + p['sb_h']
    parts['dark'].quad((-hw, sy0, zs), (hw, sy0, zs), (hw, sy1, zs), (-hw, sy1, zs), np.array([0, 0, 1.0]))
    box(parts['steel'], (0, (sy0 + sy1) / 2, zs - 1.3), (hw + 0.8, (sy1 - sy0) / 2 + 0.8, 1.2))
    # lighthouse: tapered octagonal shaft, gallery, lantern, cap
    lx, lz, H = p['lh_x'], p['lh_z'], p['lh_h']
    g = p['lh_gallery_y']
    frustum(parts['lighthouse'], lx, lz, 0.0, g, p['lh_r0'], p['lh_r1'], k=8, cap=False)
    frustum(parts['white'], lx, lz, g, g + 1.0, p['lh_r1'] + 2.2, p['lh_r1'] + 2.2, k=12, cap=True)   # gallery deck
    frustum(parts['lantern'], lx, lz, g + 1.0, g + 7.5, p['lh_r1'] + 0.8, p['lh_r1'] + 0.8, k=12, cap=False)
    frustum(parts['dark'], lx, lz, g + 7.5, H, p['lh_r1'] + 1.4, 0.05, k=12, cap=False)
    # screen centres for the game-drawn video screens (cm handled by the writer): 40 cm in front of each face
    yc = (y0 + y1) / 2
    zn = p['wall_z'] + p['nb_off'] - 0.4
    SCREENS.update({'north_left': (20.0, yc, zn), 'north_right': (-20.0, yc, zn),
                    'south': (0.0, (sy0 + sy1) / 2, zs + 0.4)})
    return parts


SCREENS = {}


def stats(parts):
    out = {}
    for k, prt in parts.items():
        Pp, N, UV, T = prt.arrays()
        out[k] = (len(T), len(Pp))
    return out


if __name__ == '__main__':
    ps = build()
    for k, (t, v) in stats(ps).items():
        print(f'{k:12s} {t:6d} triangles {v:6d} vertices')
