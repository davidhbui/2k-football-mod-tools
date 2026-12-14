"""Procedural Cleveland Municipal Stadium (1931-1996), football configuration - v7.

Game frame: centimetres, Y up, field long axis = Z, CCW front faces.
Local origin = field centre; shifted by FIELD_X to line up with the host field.

v7 plan is traced from the 1980 stadium diagram (Andrew G. Clem) at 0.527 m/px
(320 ft foul lines): a wide oval double-deck grandstand wrapping the west end and
both sidelines, huge dirt/grass apron between the field and the stands, and the
open single-deck bleachers straight across the east end (the Dawg Pound), with the
scoreboard above them. Roof carried on columns through the upper deck, lower
columns under the upper-deck overhang, lattice light banks on the roof edge.
"""
from __future__ import annotations

import math
import os
import numpy as np

FIELD_X = float(os.environ.get('CLE_FIELD_X', '1225'))   # host field centre x (Firebird 1225, War Memorial 0)

# stand-front outline traced from the diagram, pixel coords (x right, y down), west end at the bottom
OUTLINE_PX = [(137, 110), (126, 120), (117, 132), (111, 145), (107, 160), (104, 174), (103, 188), (102, 201),
              (102, 215), (103, 227), (104, 240), (105, 252), (107, 264), (110, 277), (113, 289), (118, 300),
              (124, 312), (130, 323), (136, 332), (143, 343), (150, 354), (159, 364), (168, 374), (178, 385),
              (189, 396), (203, 402), (216, 408), (231, 412), (246, 414), (261, 413), (276, 410), (290, 404),
              (303, 398), (315, 389), (325, 377), (335, 367), (344, 356), (352, 346), (359, 334), (365, 323),
              (371, 312), (378, 302), (382, 290), (386, 278), (390, 266), (394, 253), (397, 240), (399, 226),
              (400, 213), (400, 199), (399, 184), (397, 169), (394, 154), (386, 140), (378, 128), (368, 117), (357, 108)]
PX_M = 52.7                 # cm per diagram pixel
CENTRE_PX = (251.0, 234.0)  # football field centre in the diagram

PARAMS = dict(
    PIECES=28,         # grandstand front polyline pieces (vertex budget)
    ZE=7450.0,         # bleacher front at the centre line (z); curve clears Firebird's warning track
    BL_PIECES=10, BL_TAN=0.2, BL_MID=0.6,   # curved bleacher front (Bezier from the grandstand ends)
    # lower deck
    L_ROWS=34, L_TREAD=78.0, L_RISE=28.0, L_FRONT=150.0, L_AISLES=(20,),   # WM47: cross aisle back at the columns (photo)      # cross aisle behind the 10 box rows
    BOX_ROWS=10, BOX_Z=-4300.0,
    EXT_ROWS=8, EXT_RISE=14.0,    # WM34: field-level seat section in front of the west curve (wall pushed toward the field)   # red box seats: first rows, only on the west curve (sections 12-32 of the chart)
    # upper deck (overhangs the back half of the lower deck)
    U_FRONT_D=1300.0, U_FRONT_Y=1520.0, U_FASCIA=130.0,   # WM65: front 3 m further out; WM83: thinner concrete (deck top unchanged, box level 1.2 m higher)
    LUX_D=350.0, LUX_H=220.0,     # WM65: single row of luxury boxes hung under the upper-deck front
    U_ROWS=36, U_TREAD=80.0,   # WM67: 6 more rows (taller, deeper upper deck)
    U_RISE=48.0, U_AISLES=(9,),    # WM22: steeper, taller upper deck running up under the roof                     # lower red section / aisle / upper section
    PRESS_W=3200.0, PRESS_D=380.0, PRESS_H=330.0,                            # press box on the upper-deck front (curve centre)
    # back wall / roof
    EXT_D=4400.0, BASE_H=1500.0,
    ROOF_FRONT_D=1000.0, ROOF_TOP_FRONT=3800.0, ROOF_TOP_BACK=3950.0,   # WM66: +3 m with the upper deck   # WM22: roof reaches past the upper-deck front
    ROOF_UNDER=3670.0, ROOF_BACK_D=4500.0, ROOF_FASCIA=180.0,
    COL_ROOF_D=1650.0, COL_LOWER_D=1750.0, COL_SPACING=900.0, COL_SIZE=35.0,
    # bleachers
    B_ROWS=40, B_TREAD=78.0, B_RISE=28.0, B_FRONT=150.0, B_AISLES=(10,), B_JUMP=0.0,     # WM52: no wall behind the walkway (seats flush with it)   # same step profile as the lower deck -> seamless
    B_WALK=600.0, B_WALL=400.0,
    B_GAP=300.0,                 # WM48: aerial photo -- the bleachers stand free, ~10 m clear of both grandstand ends   # concourse behind the bleachers and its back wall
    SB_X=0.0,                     # WM21: scoreboard centred on the field (user photo: cola left, board centre, sign right)
    SEAT_W=50.0,
    GROUND_SAMPLES=180,
)

MATERIALS = {
    "concrete": 32, "concrete_light": 26, "roof": 9, "padwall": 9,
    "metal": 40, "glass": 18, "seat_red": 37, "seat_blue": 37,
    "dirt": 4, "lights": 62, "scoreboard": 77, "ads": 61, "lamps": 62, "column": 32, "screen": 25, "seat_yellow": 37, "steps": 26,
}
PREVIEW_COLORS = {
    "concrete": (0.62, 0.62, 0.60), "concrete_light": (0.80, 0.72, 0.55),
    "roof": (0.28, 0.29, 0.30), "padwall": (0.15, 0.25, 0.55),
    "metal": (0.55, 0.57, 0.60), "glass": (0.20, 0.28, 0.38),
    "seat_red": (0.62, 0.12, 0.12), "seat_blue": (0.18, 0.30, 0.62),
    "dirt": (0.55, 0.40, 0.26), "lights": (1.0, 0.97, 0.80), "lamps": (1.0, 0.98, 0.90),
    "scoreboard": (0.05, 0.05, 0.05), "ads": (0.85, 0.15, 0.12), "column": (0.66, 0.68, 0.70),
    "screen": (0.52, 0.55, 0.57),
    "seat_yellow": (0.80, 0.66, 0.22),
    "steps": (0.66, 0.66, 0.64),
}


class Mesh:
    def __init__(self):
        self.P, self.N, self.UV, self.T = [], [], [], []

    def quad(self, a, b, c, d, hint, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
        a, b, c, d = (np.asarray(v, float) for v in (a, b, c, d))
        n = np.cross(b - a, d - a)
        if np.linalg.norm(n) < 1e-9:
            n = np.cross(c - b, d - b)
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            return
        n = n / ln
        verts = [a, b, c, d]
        uvs = list(uv)
        if np.dot(n, hint) < 0:
            verts = [a, d, c, b]
            uvs = [uv[0], uv[3], uv[2], uv[1]]
            n = -n
        base = len(self.P)
        self.P += verts
        self.N += [n] * 4
        self.UV += uvs
        self.T += [(base, base + 1, base + 2), (base, base + 2, base + 3)]

    def tri_fan(self, pts, hint, uvscale=400.0):
        pts = [np.asarray(p, float) for p in pts]
        c = np.mean(pts, axis=0)
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            n = np.cross(b - c, a - c)
            if np.linalg.norm(n) < 1e-9:
                continue
            n /= np.linalg.norm(n)
            tri = [c, b, a] if np.dot(n, hint) >= 0 else [c, a, b]
            n = n if np.dot(n, hint) >= 0 else -n
            base = len(self.P)
            self.P += tri
            self.N += [n] * 3
            self.UV += [(p[0] / uvscale, p[2] / uvscale) for p in tri]
            self.T.append((base, base + 1, base + 2))

    def box(self, lo, hi, uvscale=400.0, skip_bottom=True):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        def u(a, b): return (a / uvscale, b / uvscale)
        self.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1),
                  (u(x0, y0), u(x1, y0), u(x1, y1), u(x0, y1)))
        self.quad((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (0, 0, -1),
                  (u(x0, y0), u(x1, y0), u(x1, y1), u(x0, y1)))
        self.quad((x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0), (1, 0, 0),
                  (u(z0, y0), u(z1, y0), u(z1, y1), u(z0, y1)))
        self.quad((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), (-1, 0, 0),
                  (u(z0, y0), u(z1, y0), u(z1, y1), u(z0, y1)))
        self.quad((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1), (0, 1, 0),
                  (u(x0, z0), u(x1, z0), u(x1, z1), u(x0, z1)))
        if not skip_bottom:
            self.quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0))

    def oriented_box(self, centre, fwd, width, depth, y0, y1, uvscale=400.0):
        """Box whose depth axis is `fwd` (horizontal unit vector)."""
        f = np.array([fwd[0], 0.0, fwd[1]])
        f /= np.linalg.norm(f)
        s = np.array([-f[2], 0.0, f[0]])
        c = np.array([centre[0], 0.0, centre[1]])
        corners = [c + s * sx * width / 2 + f * fz * depth / 2 for sx, fz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            a, b = corners[i], corners[(i + 1) % 4]
            mid = (a + b) / 2 - c
            L = np.linalg.norm(b - a)
            self.quad(a + [0, y0, 0], b + [0, y0, 0], b + [0, y1, 0], a + [0, y1, 0], mid,
                      ((0, y0 / uvscale), (L / uvscale, y0 / uvscale), (L / uvscale, y1 / uvscale), (0, y1 / uvscale)))
        top = [p + [0, y1, 0] for p in corners]
        self.quad(*top, (0, 1, 0))

    def arrays(self, dx=0.0):
        P = np.array(self.P, float).reshape(-1, 3)
        P[:, 0] += dx
        return P, np.array(self.N, float).reshape(-1, 3), np.array(self.UV, float).reshape(-1, 2), np.array(self.T, int).reshape(-1, 3)


# ------------------------------------------------------------- plan path --

def outline_cm():
    """Traced stand-front outline in model cm (x across, z along the field; +z = bleachers)."""
    cx, cy = CENTRE_PX
    pts = np.array([((px - cx) * PX_M, (cy - py) * PX_M) for px, py in OUTLINE_PX])
    # light smoothing (keeps the end points) to remove dugout / bullpen notches
    sm = pts.copy()
    for _ in range(3):
        sm[1:-1] = 0.25 * sm[:-2] + 0.5 * sm[1:-1] + 0.25 * sm[2:]
    return sm


def grandstand_path(p):
    """Front line resampled into PIECES equal-length pieces: list of [(point2, normal2), (point2, normal2)]."""
    pts = outline_cm()
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = p["PIECES"]
    ts = np.linspace(0, s[-1], n + 1)
    P = np.stack([np.interp(ts, s, pts[:, 0]), np.interp(ts, s, pts[:, 1])], 1)
    normals = []
    for i in range(len(P)):
        a, b = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]
        t = (b - a) / np.linalg.norm(b - a)
        nn = np.array([-t[1], t[0]])
        if np.dot(nn, P[i]) < 0:          # away from the field centre
            nn = -nn
        normals.append(nn)
    return [[(tuple(P[i]), tuple(normals[i])), (tuple(P[i + 1]), tuple(normals[i + 1]))] for i in range(n)]


def at(pt, n, d):
    return np.array([pt[0] + n[0] * d, pt[1] + n[1] * d])


def front_wall(mesh, plist, ytop, hint_fn, h=102.0, t=15.0):
    """WM86: the padded front wall carried up by the rail height (solid blue), with a cap and a back face."""
    sweep(mesh, plist, [((0, ytop), (0, ytop + h), "in"), ((0, ytop + h), (t, ytop + h), "up"),
                        ((t, ytop + h), (t, ytop), "out")], hint_fn)


def front_rail(mesh, plist, d, ytop, hint_fn, spacing=600.0):
    """WM84: blue rail on a front wall like the upper-deck parapet -- one tube on top (ytop+95..102) and posts."""
    sweep(mesh, plist, [((d, ytop + 95), (d, ytop + 102), "in"), ((d, ytop + 102), (d + 7, ytop + 102), "up")], hint_fn)
    for (pa, na), (pb, nb) in plist:
        A, B = at(pa, na, d + 3), at(pb, nb, d + 3)
        L = float(np.linalg.norm(B - A)); n = max(1, int(np.ceil(L / spacing)))
        for k in range(n):
            t = (k + 0.5) / n
            nn = np.array(na) * (1 - t) + np.array(nb) * t; nn /= np.linalg.norm(nn)
            mesh.oriented_box(A + (B - A) * t, nn, 6, 6, ytop, ytop + 102)


def sweep(mesh, pieces, profile_edges, hint_fn, uv_mode="world", seat=False, mesh_fn=None):
    """profile_edges: list of ((d0,y0),(d1,y1),kind). kind picks the facing hint.
    mesh_fn(mid_xz, edge) -> Mesh overrides `mesh` per piece and profile edge (WM20 seat colours)."""
    pieces = merge_straight(pieces)
    for piece in pieces:
        (p0, n0), (p1, n1) = piece
        mid_xz = (np.array(p0) + np.array(p1)) / 2
        for (d0, y0), (d1, y1), kind in profile_edges:
            a2, b2 = at(p0, n0, d0), at(p1, n1, d0)
            c2, e2 = at(p1, n1, d1), at(p0, n0, d1)
            A = (a2[0], y0, a2[1]); B = (b2[0], y0, b2[1])
            C = (c2[0], y1, c2[1]); D = (e2[0], y1, e2[1])
            nmid = np.array([(n0[0] + n1[0]) / 2, 0.0, (n0[1] + n1[1]) / 2])
            hint = hint_fn(kind, nmid)
            if mesh_fn is not None:
                mesh = mesh_fn(mid_xz, ((d0, y0), (d1, y1), kind))
            if seat:
                # WM19: Landmark's layout -- one texture repeat per seat along the row; seat back v 0 (top) .. 0.5
                # (bottom), seat pan v 0.5 (back edge) .. 1 (front edge).  Rows are cut into sections with an
                # aisle at the start of each, so the grey steps show between sections.
                v0, v1 = (0.0, 0.5) if kind == "seatback" else (0.5, 1.0)
                uv_q = ((0, v1), (1, v1), (1, v0), (0, v0))          # A,B: bottom (back) / front (pan) edge
                spans, L = seat_spans(p0, n0, p1, n1, d0, y0 - 42.0)
                for t0, t1 in spans:
                    def pt(t, d):
                        p_ = np.array(p0) * (1 - t) + np.array(p1) * t
                        n_ = np.array(n0) * (1 - t) + np.array(n1) * t
                        n_ /= np.linalg.norm(n_)
                        return at(p_, n_, d)
                    a_, b_, c_, e_ = pt(t0, d0), pt(t1, d0), pt(t1, d1), pt(t0, d1)
                    u1 = max(1.0, round(np.linalg.norm(b_ - a_) / PARAMS["SEAT_W"]))
                    uv = tuple((u * u1, v) for u, v in uv_q)
                    mesh.quad((a_[0], y0, a_[1]), (b_[0], y0, b_[1]), (c_[0], y1, c_[1]), (e_[0], y1, e_[1]), hint, uv)
                continue
            elif kind.startswith("slope"):
                tread = float(kind.split(":")[1])
                L = np.linalg.norm(b2 - a2)
                yat = lambda d: y0 + (y1 - y0) * (d - d0) / (d1 - d0)
                def ptq(t, d):
                    p_ = np.array(p0) * (1 - t) + np.array(p1) * t
                    n_ = np.array(n0) * (1 - t) + np.array(n1) * t
                    return at(p_, n_ / np.linalg.norm(n_), d)
                # depth cuts at tunnels on this piece whose rows lie on this slope
                tns = [tn for tn in TUNNELS.get(_pkey(p0), []) if d0 - 1 <= tn["d0"] and tn["d1"] <= d1 + 1
                       and y0 - 60 <= tn.get("y_ref", tn["y_lo"]) <= y1 + 60]
                cuts = sorted({d0, d1} | {tn["d0"] for tn in tns} | {tn["d1"] for tn in tns})
                for da, db in zip(cuts[:-1], cuts[1:]):
                    holes = []
                    for tn in tns:
                        if tn["d0"] - 1 <= da and db <= tn["d1"] + 1:
                            Lr = np.linalg.norm(at(p1, n1, da) - at(p0, n0, da))
                            hw = TUNNEL_W / 2 / Lr
                            holes.append((tn["tc"] - hw, tn["tc"] + hw))
                    spans_, cur = [], 0.0
                    for ha, hb in sorted(holes):
                        if ha > cur: spans_.append((cur, ha))
                        cur = max(cur, hb)
                    if cur < 1.0: spans_.append((cur, 1.0))
                    va, vb = (da - d0) / tread / 4.0, (db - d0) / tread / 4.0      # 4 step stripes per texture tile
                    for ta, tb in spans_:
                        a_, b_, c_, e_ = ptq(ta, da), ptq(tb, da), ptq(tb, db), ptq(ta, db)
                        mesh.quad((a_[0], yat(da), a_[1]), (b_[0], yat(da), b_[1]), (c_[0], yat(db), c_[1]),
                                  (e_[0], yat(db), e_[1]), hint,
                                  ((ta * L / 3000, va), (tb * L / 3000, va), (tb * L / 3000, vb), (ta * L / 3000, vb)))
                continue
            else:
                s0 = 0.0
                L = np.linalg.norm(b2 - a2)
                prof = math.hypot(d1 - d0, y1 - y0)
                # WM28: the steps are cut out where a bleacher tunnel trench runs (tread / riser inside its depth)
                holes = []
                for tn in TUNNELS.get(_pkey(p0), []):
                    if not (tn["y_lo"] - 2 <= y0 <= tn["y_hi"] + tn["rise"] + 2):
                        continue                          # WM32: other deck at the same depth
                    inside = (kind == "up" and tn["d0"] - 1 <= d0 < tn["d1"] - 1) or (kind == "in" and tn["d0"] + 1 < d0 < tn["d1"] - 1) \
                        or (kind == "in" and tn.get("open_front") and abs(d0 - tn["d0"]) <= 2)   # WM51: through the wall
                    if inside:
                        Lr = np.linalg.norm(at(p1, n1, d0) - at(p0, n0, d0))
                        hw = TUNNEL_W / 2 / Lr
                        holes.append((tn["tc"] - hw, tn["tc"] + hw))
                if holes:
                    spans_, cur = [], 0.0
                    for ha, hb in sorted(holes):
                        if ha > cur: spans_.append((cur, ha))
                        cur = max(cur, hb)
                    if cur < 1.0: spans_.append((cur, 1.0))
                    def ptq(t, d):
                        p_ = np.array(p0) * (1 - t) + np.array(p1) * t
                        n_ = np.array(n0) * (1 - t) + np.array(n1) * t
                        return at(p_, n_ / np.linalg.norm(n_), d)
                    for ta, tb in spans_:
                        a_, b_, c_, e_ = ptq(ta, d0), ptq(tb, d0), ptq(tb, d1), ptq(ta, d1)
                        mesh.quad((a_[0], y0, a_[1]), (b_[0], y0, b_[1]), (c_[0], y1, c_[1]), (e_[0], y1, e_[1]), hint,
                                  ((ta * L / 400, 0), (tb * L / 400, 0), (tb * L / 400, prof / 400), (ta * L / 400, prof / 400)))
                    continue
                uv = ((0, 0), (L / 400, 0), (L / 400, prof / 400), (0, prof / 400))
            mesh.quad(A, B, C, D, hint, uv)


TUNNELS = {}          # WM26: (round x, round z) of a bleacher piece start -> list of tunnel dicts (filled in build)
TUNNEL_W = 300.0      # inner width of a bleacher tunnel (cm)
TUNNEL_WALL = 25.0
SIGN_H = 120.0        # WM82: continuous sign band under the box balcony (cm)
BALC_D = 180.0        # WM82: balcony depth in front of the box windows
SIGN_SLOT = 520.0     # WM82: one atlas slot per 5.2 m of band
TUNNEL_ROWS = (10, 16)   # WM51: first 7 rows of the main section, opening off the walkway
L_TUNNEL_ROWS = 8       # WM47: lower-deck tunnels (shallower rake -> more rows for the same height)
U_TUNNEL_ROWS = 6       # WM32: upper-deck tunnels cut through the 6 rows above the cross aisle   # bleacher rows (0 = front) the tunnel cuts through; portal faces the field


END_AISLE_EXT = set()  # WM87: same, but only for the extension rows (depth < 0)
END_AISLE = set()     # WM56: _pkey of piece END points whose last section gets a closing aisle (bleacher right end)


def _pkey(p0):
    return (int(round(p0[0])), int(round(p0[1])))


def piece_sections(p0, n0, p1, n1):
    """Seat sections on a piece, from its front-row length, so all rows (and decks) share the aisle positions."""
    L0 = np.linalg.norm(at(p1, n1, 0.0) - at(p0, n0, 0.0))
    return max(1, int(round(L0 / SECTION_W)))


def seat_spans(p0, n0, p1, n1, d, y=None):
    """t-intervals along a (merged) piece at depth d that carry seats: sections with an aisle at the start of
    each, minus the bleacher tunnel holes.  Shared by the seat sweep and the crowd."""
    L = np.linalg.norm(at(p1, n1, d) - at(p0, n0, d))
    nsec = piece_sections(p0, n0, p1, n1)          # WM30: same section count on every row -> straight aisles
    spans = []
    for k in range(nsec):
        t0 = k / nsec + min(AISLE_W / L, 0.4 / nsec)
        t1 = (k + 1) / nsec
        if k == nsec - 1 and (_pkey(p1) in END_AISLE or (d < 0 and _pkey(p1) in END_AISLE_EXT)):
            t1 -= min(AISLE_W / L, 0.4 / nsec)          # WM56: closing aisle at the end of the run
        cuts = [(t0, t1)]
        for tn in TUNNELS.get(_pkey(p0), []):
            if y is not None and not (tn["y_lo"] - 5 <= y <= tn["y_hi"] + 5):
                continue
            if tn["d0"] - 30 <= d <= tn["d1"] + 30 and t0 < tn["tc"] < t1:
                hw = (TUNNEL_W / 2 + TUNNEL_WALL + 10) / L
                new = []
                for a_, b_ in cuts:
                    if b_ <= tn["tc"] - hw or a_ >= tn["tc"] + hw:
                        new.append((a_, b_))
                    else:
                        if a_ < tn["tc"] - hw: new.append((a_, tn["tc"] - hw))
                        if b_ > tn["tc"] + hw: new.append((tn["tc"] + hw, b_))
                cuts = new
        spans += [c for c in cuts if c[1] - c[0] > 1e-4]
    return spans, L


def merge_straight(pieces):
    """Join consecutive pieces that lie on one straight line (same normal) into one long quad."""
    out = []
    for (p0, n0), (p1, n1) in pieces:
        if out and tuple(n0) == tuple(n1) == tuple(out[-1][1][1]) and tuple(out[-1][1][0]) == tuple(p0):
            out[-1] = [out[-1][0], (p1, n1)]
        else:
            out.append([(p0, n0), (p1, n1)])
    return out


def hint_fn(kind, n):
    return {
        "up": np.array([0, 1.0, 0]), "down": np.array([0, -1.0, 0]),
        "in": -n, "out": n, "seatback": -n, "seatpan": np.array([0, 1.0, 0]),
    }[kind.split(":")[0] if not kind.startswith("slope") else "up"]


def stepped_edges(d_start, y_start, rows, tread, rise, aisle_after=(), aisle_w=200.0, front_walk=0, aisle_jump=0.0):
    """Stepped deck profile.  Returns (edges, seat_edges, d_end, y_top, row_table); row_table lists
    (k, d_tread_start, y, seat) per row and the cross aisles (seat=False) -- the crowd uses it too."""
    edges, seat_edges, table = [], [], []
    d, y = d_start, y_start
    for k in range(rows):
        edges.append(((d, y), (d + tread, y), "up"))
        # seat card: back 45 cm tall set 25 cm in front of the next riser
        sd = d + tread - 25.0
        if k < front_walk:                                # WM44: flat walkway behind the front wall, no seats
            table.append((k, d, y, False))
        else:
            seat_edges.append(((sd, y + 42.0), (sd, y + 92.0), "seatback"))   # WM46: back stands ON the pan (Landmark)
            if not NO_SEATPAN:
                seat_edges.append(((sd - 40.0, y + 42.0), (sd, y + 42.0), "seatpan"))
            table.append((k, d, y, True))
        d += tread
        if k in aisle_after:                              # WM20: cross aisle (flat walkway, no seats)
            edges.append(((d, y), (d + aisle_w, y), "up"))
            table.append((k, d, y, False))
            d += aisle_w
        if k < rows - 1:
            r_ = rise + (aisle_jump if k in aisle_after else 0.0)     # WM49: wall at the back of the cross aisle
            edges.append(((d, y), (d, y + r_), "in"))
            y += r_
    return edges, seat_edges, d, y, table


def slope_edges(table, tread, rise, aisle_w=200.0):
    """WM40, Landmark-style flat base: every run of seat rows becomes ONE sloped edge through the tread
    mid-points (seats keep their heights); cross aisles stay flat with a short face at each end.
    Returns (slopes, others): slopes are ((d0,y0),(d1,y1),"slope:<tread>") for the step-texture material."""
    slopes, others = [], []
    runs, cur, aisles = [], [], []
    lead = []
    while table and not table[0][3]:                      # WM44: front walkway (flat at the front-row height)
        lead.append(table[0]); table = table[1:]
    if lead:
        ya = lead[0][2]
        others.append(((lead[0][1], ya), (table[0][1], ya), "up"))
        others.append(((table[0][1], ya), (table[0][1], table[0][2] - rise / 2), "in"))
    for r in table:
        if r[3]:
            cur.append(r)
        else:
            if cur: runs.append(cur); cur = []
            aisles.append(r)
    if cur: runs.append(cur)
    for i, run in enumerate(runs):
        d0, y0 = run[0][1], run[0][2] - rise / 2
        d1, y1 = run[-1][1] + tread, run[-1][2] + rise / 2
        slopes.append(((d0, y0), (d1, y1), "slope:%g" % tread))
        if i < len(aisles):
            ka, da, ya, _ = aisles[i]
            others.append(((d1, y1), (d1, ya), "out"))                       # back of the run down to the aisle
            others.append(((da, ya), (da + aisle_w, ya), "up"))              # flat cross aisle
            others.append(((da + aisle_w, ya), (da + aisle_w, runs[i + 1][0][2] - rise / 2), "in"))
    lr = runs[-1][-1]
    others.append(((lr[1] + tread, lr[2] + rise / 2), (lr[1] + tread, lr[2]), "out"))
    return slopes, others


def table_y(table, d, y_before):
    """Floor height at depth d from a row table."""
    y = y_before
    for _, d0, yy, _ in table:
        if d0 <= d:
            y = yy
    return y


def deck_tables(p):
    """Row tables of the three decks (lower, upper, bleachers) with WM20 cross aisles."""
    _, _, l_end, l_top, lt = stepped_edges(0.0, p["L_FRONT"], p["L_ROWS"], p["L_TREAD"], p["L_RISE"], p["L_AISLES"], front_walk=1)
    _, _, u_end, u_top, ut = stepped_edges(p["U_FRONT_D"], p["U_FRONT_Y"] + p["U_FASCIA"], p["U_ROWS"], p["U_TREAD"],
                                           p["U_RISE"], p["U_AISLES"], front_walk=1)
    _, _, b_end, b_top, bt = stepped_edges(0.0, p["B_FRONT"], p["B_ROWS"], p["B_TREAD"], p["B_RISE"], p["B_AISLES"], front_walk=1, aisle_jump=p["B_JUMP"])
    return dict(lower=(lt, l_end, l_top), upper=(ut, u_end, u_top), bleach=(bt, b_end, b_top))


def lower_deck_y(p, d):
    lt, l_end, l_top = deck_tables(p)["lower"]
    return table_y(lt, d, p["L_FRONT"])


def upper_deck_y(p, d):
    ut, u_end, u_top = deck_tables(p)["upper"]
    return table_y(ut, d, p["U_FRONT_Y"] + p["U_FASCIA"])


def underside_y(p, d):
    t = (d - p["U_FRONT_D"]) / (p["EXT_D"] - p["U_FRONT_D"])
    return p["U_FRONT_Y"] + t * (p["ROOF_UNDER"] - 450.0 - p["U_FRONT_Y"])


def roof_top_y(p, d):
    t = (d - p["ROOF_FRONT_D"]) / (p["ROOF_BACK_D"] - p["ROOF_FRONT_D"])
    return p["ROOF_TOP_FRONT"] + t * (p["ROOF_TOP_BACK"] - p["ROOF_TOP_FRONT"])


def bleacher_path(p, gap=0.0):
    """Curved Dawg Pound front from the west-side grandstand end (L) across the east end to the other end (R).

    Two cubic Bezier halves meet at the centre line; the end tangents follow the grandstand
    outline so the bleacher rows carry straight on from the lower-deck rows.
    """
    g = grandstand_path(p)
    L, nL = np.array(g[0][0][0]), np.array(g[0][0][1])
    R, nR = np.array(g[-1][1][0]), np.array(g[-1][1][1])

    def tang(n):
        t = np.array([n[1], -n[0]])
        return t if t[0] > 0 else -t

    def bez(P0, P1, P2, P3, s):
        s = s[:, None]
        return (1 - s) ** 3 * P0 + 3 * (1 - s) ** 2 * s * P1 + 3 * (1 - s) * s ** 2 * P2 + s ** 3 * P3

    C = np.array([0.0, p["ZE"]])
    kL, kR = np.linalg.norm(C - L), np.linalg.norm(R - C)
    s = np.linspace(0, 1, 200)
    pts = np.vstack([bez(L, L + tang(nL) * kL * p["BL_TAN"], C - np.array([1.0, 0]) * kL * p["BL_MID"], C, s),
                     bez(C, C + np.array([1.0, 0]) * kR * p["BL_MID"], R - tang(nR) * kR * p["BL_TAN"], R, s)[1:]])
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    acc = np.concatenate([[0], np.cumsum(seg)])
    ts = np.linspace(gap, acc[-1] - gap, p["BL_PIECES"] + 1)   # WM48: gap > 0 trims both ends (free-standing)
    P = np.stack([np.interp(ts, acc, pts[:, 0]), np.interp(ts, acc, pts[:, 1])], 1)
    normals = []
    for i in range(len(P)):
        a, b = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]
        t = (b - a) / np.linalg.norm(b - a)
        nn = np.array([-t[1], t[0]])
        if nn[1] < 0:
            nn = -nn
        normals.append(nn)
    normals[0], normals[-1] = nL, nR          # ends parallel to the grandstand end walls (WM50: also when trimmed)
    if gap <= 0:
        P[0], P[-1] = L, R
    return [[(tuple(P[i]), tuple(normals[i])), (tuple(P[i + 1]), tuple(normals[i + 1]))] for i in range(len(P) - 1)]


# ---------------------------------------------------------------- build --

NO_SEATPAN = os.environ.get("CLE_NO_SEATPAN") == "1"
SECTION_W = float(os.environ.get("CLE_SECTION_W", "1150"))   # seat section length between aisles (cm)
AISLE_W = 120.0
INSIDE_ONLY = os.environ.get("CLE_INSIDE_ONLY") == "1"   # drop what the game camera never sees


def prism(mesh, poly, y0, y1, uvscale=400.0):
    """Vertical faces + top of a convex-ish 2-D polygon (x, z) extruded from y0 to y1."""
    poly = [np.array(q, float) for q in poly]
    c = np.mean(poly, axis=0)
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        mid = (a + b) / 2 - c
        L = np.linalg.norm(b - a)
        mesh.quad((a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1]), np.array([mid[0], 0, mid[1]]),
                  ((0, y0 / uvscale), (L / uvscale, y0 / uvscale), (L / uvscale, y1 / uvscale), (0, y1 / uvscale)))
    if len(poly) == 4:
        mesh.quad(*[(q[0], y1, q[1]) for q in poly], np.array([0, 1.0, 0]),
                  tuple((q[0] / uvscale, q[1] / uvscale) for q in poly))


def build(p=PARAMS):
    parts = {k: Mesh() for k in PREVIEW_COLORS}
    pieces = grandstand_path(p)
    ZE = p["ZE"]

    # ---- WM32: tunnels shared by the bleachers and the upper deck (Landmark-style trenches)
    TUNNELS.clear()
    END_AISLE.clear(); END_AISLE_EXT.clear()

    def register_tunnels(path, rows, k0, k1, rise, side_rule, deck=None, floor_y=None):
        td0, td1 = rows[k0][1], rows[k1][1] + (rows[1][1] - rows[0][1])
        for (q0, m0), (q1, m1) in merge_straight(path):
            dm = (td0 + td1) / 2
            Lm = np.linalg.norm(at(q1, m1, dm) - at(q0, m0, dm))
            nsec = piece_sections(q0, m0, q1, m1)
            for k in range(nsec):
                t0 = k / nsec + min(AISLE_W / Lm, 0.4 / nsec)
                t1 = (k + 1) / nsec
                edge = (TUNNEL_W / 2 + TUNNEL_WALL) / Lm
                if side_rule == "away":
                    mid = at(np.array(q0) * (1 - (t0 + t1) / 2) + np.array(q1) * (t0 + t1) / 2, np.array(m0), dm)
                    x_t0 = at(np.array(q0) * (1 - t0) + np.array(q1) * t0, np.array(m0), dm)[0]
                    tc = t0 + edge if abs(x_t0) > abs(mid[0]) else t1 - edge
                else:                                            # "aisle": right beside every aisle
                    tc = t0 + edge
                TUNNELS.setdefault(_pkey(q0), []).append(dict(tc=tc, d0=td0, d1=td1, p0=q0, n0=m0, p1=q1, n1=m1,
                    y_lo=rows[k0][2] if floor_y is None else floor_y, y_ref=rows[k0][2], y_hi=rows[k1][2], rise=rise,
                    open_front=floor_y is not None, deck=deck or ("bleach" if side_rule == "away" else "upper")))

    def build_tunnels(select):
        for lst in TUNNELS.values():
            for tn in lst:
                if not select(tn):
                    continue
                td0, td1, y_lo, y_hi, rise = tn["d0"], tn["d1"], tn["y_lo"], tn["y_hi"], tn["rise"]
                q0, m0, q1, m1, tc = np.array(tn["p0"]), np.array(tn["n0"]), np.array(tn["p1"]), np.array(tn["n1"]), tn["tc"]
                pq = q0 * (1 - tc) + q1 * tc; nq = m0 * (1 - tc) + m1 * tc; nq /= np.linalg.norm(nq)
                tdir = (q1 - q0) / np.linalg.norm(q1 - q0)
                f3 = np.array([-nq[0], 0.0, -nq[1]])
                s3 = np.array([tdir[0], 0.0, tdir[1]])
                base = lambda d, off: np.array([*(at(pq, nq, d) + tdir * off)])
                P3 = lambda d, off, y: np.array([base(d, off)[0], y, base(d, off)[1]])
                hw = TUNNEL_W / 2
                # WM28, Landmark-style trench: flat concrete floor at the lower row's level, grey concrete side walls
                # rising with the rake (rail on top), a concrete back face with the dark tunnel mouth facing the field
                top0, top1 = tn.get("y_ref", y_lo) + 95.0, y_hi + rise + 95.0   # wall tops follow the seat rake
                C_ = parts["concrete"]
                C_.quad(P3(td0, -hw, y_lo), P3(td0, hw, y_lo), P3(td1, hw, y_lo), P3(td1, -hw, y_lo), (0, 1, 0),
                        ((0, td0 / 300), (1, td0 / 300), (1, td1 / 300), (0, td1 / 300)))
                for side in (-1, 1):
                    wi, wo = side * hw, side * (hw + TUNNEL_WALL)
                    C_.quad(P3(td0, wi, y_lo), P3(td1, wi, y_lo), P3(td1, wi, top1), P3(td0, wi, top0), s3 * -side,
                            ((td0 / 300, y_lo / 300), (td1 / 300, y_lo / 300), (td1 / 300, top1 / 300), (td0 / 300, top0 / 300)))
                    C_.quad(P3(td0, wo, y_lo - 30), P3(td1, wo, y_hi - 30), P3(td1, wo, top1), P3(td0, wo, top0), s3 * side,
                            ((td0 / 300, y_lo / 300), (td1 / 300, y_hi / 300), (td1 / 300, top1 / 300), (td0 / 300, top0 / 300)))
                    C_.quad(P3(td0, wi, top0), P3(td1, wi, top1), P3(td1, wo, top1), P3(td0, wo, top0), (0, 1, 0))
                    C_.quad(P3(td0, wi, y_lo - 30), P3(td0, wo, y_lo - 30), P3(td0, wo, top0), P3(td0, wi, top0), f3)
                    # hand rail along the wall top + posts
                    ro = side * (hw + TUNNEL_WALL / 2)
                    parts["metal"].quad(P3(td0, ro, top0 + 85), P3(td1, ro, top1 + 85), P3(td1, ro, top1 + 95), P3(td0, ro, top0 + 95), s3 * -side)
                    for q in np.linspace(0.05, 0.95, 4):
                        dq = td0 + (td1 - td0) * q; yq = top0 + (top1 - top0) * q
                        c_ = base(dq, ro)
                        parts["metal"].oriented_box((c_[0], c_[1]), (f3[0], f3[2]), 6, 6, yq, yq + 95)
                # WM31: back parapet closing the trench between the side walls (Landmark), up to the wall tops
                hwo = hw + TUNNEL_WALL
                C_.quad(P3(td1, -hwo, y_hi + rise - 5), P3(td1, hwo, y_hi + rise - 5), P3(td1, hwo, top1), P3(td1, -hwo, top1), f3)
                C_.quad(P3(td1 + TUNNEL_WALL, hwo, y_hi + rise - 5), P3(td1 + TUNNEL_WALL, -hwo, y_hi + rise - 5),
                        P3(td1 + TUNNEL_WALL, -hwo, top1), P3(td1 + TUNNEL_WALL, hwo, top1), -f3)
                C_.quad(P3(td1, -hwo, top1), P3(td1, hwo, top1), P3(td1 + TUNNEL_WALL, hwo, top1), P3(td1 + TUNNEL_WALL, -hwo, top1), (0, 1, 0))
                # back face (concrete) with the dark mouth
                yb_top = y_hi + rise
                mouth = min(yb_top - 20.0, y_lo + 240.0)
                C_.quad(P3(td1, -hw, mouth), P3(td1, hw, mouth), P3(td1, hw, yb_top), P3(td1, -hw, yb_top), f3)
                parts["scoreboard"].quad(P3(td1 - 2, -hw + 15, y_lo), P3(td1 - 2, hw - 15, y_lo), P3(td1 - 2, hw - 15, mouth),
                                         P3(td1 - 2, -hw + 15, mouth), f3)
                for side in (-1, 1):
                    C_.quad(P3(td1 - 1, side * hw, y_lo), P3(td1 - 1, side * (hw - 15), y_lo), P3(td1 - 1, side * (hw - 15), mouth),
                            P3(td1 - 1, side * hw, mouth), f3)

    # ---- lower deck
    expcs = ext_pieces(p)
    exk = {(round(pc[0][0][0]), round(pc[0][0][1])) for pc in expcs}
    non_ext = [pc for pc in pieces if (round(pc[0][0][0]), round(pc[0][0][1])) not in exk]
    sweep(parts["padwall"], non_ext, [((0, 0), (0, p["L_FRONT"]), "in")], hint_fn)
    front_wall(parts["padwall"], non_ext, p["L_FRONT"], hint_fn)                    # WM86 (was WM84 rail)
    # WM34: field-level extension on the west curve (model photo): shallow red rows down to a new padded wall
    xd0, xy0, xe, xse, xtab = ext_geometry(p)
    sweep(parts["padwall"], expcs, [((xd0, 0), (xd0, xy0 + 90), "in"), ((xd0, xy0 + 90), (xd0 + 25, xy0 + 90), "up")], hint_fn)
    _sl, _ot = slope_edges(xtab, p["L_TREAD"], p["EXT_RISE"])
    sweep(parts["steps"], expcs, _sl, hint_fn)
    sweep(parts["concrete"], expcs, [((xd0 + 25, xy0), (xd0 + 25, xy0 + 90), "out")], hint_fn)
    END_AISLE_EXT.add(_pkey(expcs[-1][1][0]))   # WM87: closing aisle where the extension meets the deck wall
    sweep(parts["seat_red"], expcs, xse, hint_fn, seat=True)
    for (pt_, nn_), inward in ((expcs[0][0], expcs[0][1][0]), (expcs[-1][1], expcs[-1][0][0])):
        face = np.array(pt_) - np.array(inward); face /= np.linalg.norm(face)
        A2, B2 = at(pt_, nn_, xd0) + face * 1.0, at(pt_, nn_, 0.0) + face * 1.0
        parts["padwall"].quad((A2[0], 0, A2[1]), (B2[0], 0, B2[1]), (B2[0], p["L_FRONT"] + 90, B2[1]), (A2[0], xy0 + 90, A2[1]),
                              np.array([face[0], 0, face[1]]))
    le, ls, l_end, l_top, ltab = stepped_edges(0.0, p["L_FRONT"], p["L_ROWS"], p["L_TREAD"], p["L_RISE"], p["L_AISLES"], front_walk=1)
    _sl, _ot = slope_edges(ltab, p["L_TREAD"], p["L_RISE"])
    # WM47 (photo): lower deck like the upper deck -- red in front of the cross aisle, tunnels off the aisle
    # beside every aisle, yellow from the tunnel rows back
    rows_l = [r for r in ltab if r[3]]
    kl = next(i for i, r in enumerate(rows_l) if r[0] == p["L_AISLES"][0] + 1)
    register_tunnels(pieces, rows_l, kl, kl + L_TUNNEL_ROWS - 1, p["L_RISE"], "aisle", deck="lower")
    sweep(parts["steps"], pieces, _sl, hint_fn); sweep(parts["concrete"], pieces, _ot, hint_fn)
    d_yel_l = rows_l[kl][1] - 30.0
    sweep(None, pieces, ls, hint_fn, seat=True,
          mesh_fn=lambda m, e: parts["seat_yellow"] if e[0][0] >= d_yel_l else parts["seat_red"])
    build_tunnels(lambda tn: tn["deck"] == "lower")
    sweep(parts["concrete"], pieces, [((l_end, l_top), (l_end, underside_y(p, l_end)), "in")], hint_fn)

    # ---- upper deck
    ud, uy = p["U_FRONT_D"], p["U_FRONT_Y"]
    # WM20: the upper-deck front is a blue fascia band (photos: blue band with sponsor panels), not concrete
    # WM65 (photo): grey concrete fascia on the upper-deck front over a blue rail; below it a single row of
    # luxury boxes (dark window band with concrete mullions, concrete floor and back wall); signs and bunting
    # hang from the rail in front of the windows
    lh, ld = p["LUX_H"], p["LUX_D"]
    # WM82 (photo, upper-deck front from top to bottom): a concrete beam with a slight lip and the parapet above
    # it (blue rail on top); the box level -- a single row of black seats on a balcony behind a blue rail, the
    # dark box windows set back behind them; under the balcony a continuous sign band (message board + sponsor
    # boards) with a concrete soffit and back.
    sb0 = uy - lh - SIGN_H                   # sign band bottom
    wd = ud + BALC_D                         # box windows set back behind the balcony
    sweep(parts["concrete"], pieces, [((ud - 10, uy), (ud - 10, uy + 50), "in"),             # beam with lip
                                      ((ud - 10, uy), (ud, uy), "down"),
                                      ((ud - 10, uy + 50), (ud, uy + 50), "up"),
                                      ((ud, uy + 50), (ud, uy + p["U_FASCIA"]), "in")], hint_fn)   # parapet
    sweep(parts["roof"], pieces, [((wd, uy - lh), (wd, uy), "in")], hint_fn)                  # box windows
    sweep(parts["concrete"], pieces, [((ud, uy - lh), (ud + ld, uy - lh), "up"),               # balcony + box floor
                                      ((ud, uy), (wd, uy), "down"),                            # balcony ceiling
                                      ((ud, sb0), (ud + ld, sb0), "down"),                     # soffit under the signs
                                      ((ud + ld, sb0), (ud + ld, underside_y(p, ud + ld)), "out")], hint_fn)
    # black seats: one continuous row (pan + back) on the balcony
    sd = ud + 55
    sweep(parts["roof"], pieces, [((sd, uy - lh + 20), (sd, uy - lh + 46), "in"),
                                  ((sd, uy - lh + 46), (sd + 50, uy - lh + 46), "up"),
                                  ((sd + 50, uy - lh + 46), (sd + 60, uy - lh + 100), "in"),
                                  ((sd + 60, uy - lh + 100), (sd + 70, uy - lh + 100), "up"),
                                  ((sd + 70, uy - lh + 100), (sd + 70, uy - lh + 20), "out")], hint_fn)
    # blue rails: balcony front and parapet top (top tube + mid rail)
    for ry in (uy - lh + 100, uy - lh + 55):
        sweep(parts["padwall"], pieces, [((ud + 4, ry), (ud + 4, ry + 7), "in"), ((ud + 4, ry + 7), (ud + 11, ry + 7), "up")], hint_fn)
    pt_y = uy + p["U_FASCIA"]
    # WM88: half-height concrete wall on the parapet (rail posts stand on it)
    sweep(parts["concrete"], pieces, [((ud, pt_y), (ud, pt_y + 51), "in"), ((ud, pt_y + 51), (ud + 18, pt_y + 51), "up"),
                                      ((ud + 18, pt_y + 51), (ud + 18, pt_y), "out")], hint_fn)
    sweep(parts["padwall"], pieces, [((ud + 6, pt_y + 95), (ud + 6, pt_y + 102), "in"), ((ud + 6, pt_y + 102), (ud + 13, pt_y + 102), "up")], hint_fn)
    LUX = dict(ud=ud, uy=uy, lh=lh, ld=ld)
    upper = []
    ue, us, u_end, u_top, utab = stepped_edges(ud, uy + p["U_FASCIA"], p["U_ROWS"], p["U_TREAD"], p["U_RISE"], p["U_AISLES"], front_walk=1)
    _usl, _uot = slope_edges(utab, p["U_TREAD"], p["U_RISE"])
    upper += _uot
    if u_end < p["EXT_D"]:
        upper.append(((u_end, u_top), (p["EXT_D"], u_top), "up"))
    # WM32: upper-deck tunnels off the cross aisle, one beside every aisle (aerial photo)
    rows_u = [r for r in utab if r[3]]
    ka = next(i for i, r in enumerate(rows_u) if r[0] == p["U_AISLES"][0] + 1)   # WM45: by row number
    register_tunnels(pieces, rows_u, ka, ka + U_TUNNEL_ROWS - 1, p["U_RISE"], "aisle")
    sweep(parts["steps"], pieces, _usl, hint_fn)
    sweep(parts["concrete"], pieces, upper, hint_fn)
    # WM33: upper section (from the tunnel rows up) in yellow, red below the cross aisle (photos)
    d_yel = rows_u[ka][1] - 30.0
    sweep(None, pieces, us, hint_fn, seat=True,
          mesh_fn=lambda m, e: parts["seat_yellow"] if e[0][0] >= d_yel else parts["seat_red"])
    build_tunnels(lambda tn: tn["deck"] == "upper")
    sweep(parts["concrete"], pieces, [((ud, uy), (p["EXT_D"], underside_y(p, p["EXT_D"])), "down")], hint_fn)

    # ---- roof: dark sloped roof with a front fascia; seen from below and from the field
    rf, rb = p["ROOF_FRONT_D"], p["ROOF_BACK_D"]
    # WM68: the roof's front face is the textured grey-green plate band (ads atlas), built with the roof steel below
    sweep(parts["roof"], pieces, [((rf, p["ROOF_TOP_FRONT"]), (rb, p["ROOF_TOP_BACK"]), "up")], hint_fn)
    sweep(parts["concrete"], pieces, [((rf, p["ROOF_UNDER"]), (rb, p["ROOF_UNDER"]), "down")], hint_fn)
    # back wall behind the top rows, up to the roof
    ex = p["EXT_D"]
    sweep(parts["concrete"], pieces, [((ex, u_top), (ex, p["ROOF_UNDER"]), "in")], hint_fn)
    if not INSIDE_ONLY:
        sweep(parts["concrete_light"], pieces, [((ex, 0), (ex, p["BASE_H"]), "out")], hint_fn)
        sweep(parts["concrete"], pieces, [((ex, p["BASE_H"]), (ex, p["ROOF_UNDER"]), "out")], hint_fn)

    # ---- columns: lower row under the upper-deck overhang, upper row carrying the roof
    def along(spacing):
        pts, carry = [], spacing / 2
        for (p0, n0), (p1, n1) in pieces:
            a, b = np.array(p0), np.array(p1)
            L = np.linalg.norm(b - a)
            t = carry
            while t < L:
                f = t / L
                nn = np.array(n0) * (1 - f) + np.array(n1) * f
                nn /= np.linalg.norm(nn)
                pts.append((a + (b - a) * f, nn, (b - a) / L))
                t += spacing
            carry = t - L
        return pts

    cs = p["COL_SIZE"]
    ru = p["ROOF_UNDER"]

    def along_even(depth, spacing, inset=0.0):
        """WM64: points spaced evenly along the line at `depth`, the first and last right at the two ends
        (pulled in by `inset` cm).  Returns (front point, unit normal) pairs for at(pt, nn, d)."""
        V = [pieces[0][0]] + [pc[1] for pc in pieces]
        Q = np.array([at(v[0], v[1], depth) for v in V])
        seg = np.linalg.norm(np.diff(Q, axis=0), axis=1); acc = np.concatenate([[0.0], np.cumsum(seg)])
        L = acc[-1] - 2 * inset
        n = max(2, int(round(L / spacing)) + 1)
        out = []
        for k in range(n):
            sk = inset + L * k / (n - 1)
            i = int(np.clip(np.searchsorted(acc, sk, side='right') - 1, 0, len(seg) - 1))
            f = (sk - acc[i]) / seg[i]
            a, b = np.array(V[i][0]), np.array(V[i + 1][0])
            nn = np.array(V[i][1]) * (1 - f) + np.array(V[i + 1][1]) * f
            out.append((a + (b - a) * f, nn / np.linalg.norm(nn)))
        return out

    def beam3(mesh, p0, p1, w=20.0):
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        d = p1 - p0; d /= np.linalg.norm(d)
        ref = np.array([0.0, 1.0, 0.0]) if abs(d[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        a = np.cross(d, ref); a /= np.linalg.norm(a); b = np.cross(d, a); h = w / 2
        ring = [a * h + b * h, -a * h + b * h, -a * h - b * h, a * h - b * h]
        for k in range(4):
            r0, r1 = ring[k], ring[(k + 1) % 4]
            mesh.quad(p0 + r0, p0 + r1, p1 + r1, p1 + r0, (r0 + r1))

    def flat(mesh, p0, p1, w, nrm):
        """thin flat steel member from p0 to p1 lying in the plane with normal nrm, drawn on both faces."""
        p0, p1, nrm = np.asarray(p0, float), np.asarray(p1, float), np.asarray(nrm, float)
        d = p1 - p0; e = np.cross(d, nrm); e = e / np.linalg.norm(e) * w / 2
        mesh.quad(p0 - e, p1 - e, p1 + e, p0 + e, nrm)
        mesh.quad(p0 + e, p1 + e, p1 - e, p0 - e, -nrm)

    P3 = lambda pt, nn, d, y: np.array([at(pt, nn, d)[0], y, at(pt, nn, d)[1]])
    cd = p["COL_ROOF_D"]
    # WM64 (photo): slim columns evenly spaced from one grandstand end to the other, one right at each end
    cols = along_even(cd, p["COL_SPACING"], inset=cs / 2 + 10)
    for pt, nn in cols:
        c = at(pt, nn, cd)
        parts["column"].oriented_box(c, nn, cs, cs, upper_deck_y(p, cd), ru)
        c = at(pt, nn, p["COL_LOWER_D"])
        parts["column"].oriented_box(c, nn, cs, cs, lower_deck_y(p, p["COL_LOWER_D"]), underside_y(p, p["COL_LOWER_D"]))
        # main truss over each column (flat steel members in the truss plane, both faces): top chord under the
        # roof, bottom chord dropping to the column head, posts and alternating diagonals
        side = np.array([-nn[1], 0.0, nn[0]])
        bot = lambda d: ru - (60.0 + 150.0 * (d - rf) / (cd - rf)) if d <= cd else ru - (210.0 - 90.0 * (d - cd) / (rb - cd))
        ds = np.linspace(rf + 30, rb - 40, 7)
        flat(parts["metal"], P3(pt, nn, ds[0], ru - 12), P3(pt, nn, ds[-1], ru - 12), 22, side)
        for k, d0 in enumerate(ds):
            flat(parts["metal"], P3(pt, nn, d0, bot(d0)), P3(pt, nn, d0, ru - 12), 12, side)
            if k + 1 < len(ds):
                d1 = ds[k + 1]
                flat(parts["metal"], P3(pt, nn, d0, bot(d0)), P3(pt, nn, d1, bot(d1)), 18, side)
                lo, hi = (d0, d1) if k % 2 == 0 else (d1, d0)
                flat(parts["metal"], P3(pt, nn, lo, bot(lo)), P3(pt, nn, hi, ru - 12), 10, side)
    # a lighter rafter half-way between the columns
    rafters = along_even(cd, p["COL_SPACING"] / 2.0, inset=cs / 2 + 10)
    for k, (pt, nn) in enumerate(rafters):
        if k % 2 == 0:
            continue
        c = at(pt, nn, (rf + rb) / 2)
        parts["metal"].oriented_box(c, nn, 16, rb - rf - 60, ru - 70, ru - 8)
    # purlins along the roof
    for dd in (rf + 300, rf + 1500, rb - 400):
        sweep(parts["metal"], pieces, [((dd - 10, ru - 40), (dd + 10, ru - 40), "down"),
                                       ((dd + 10, ru - 40), (dd + 10, ru - 8), "in")], hint_fn)
    # WM68 (photo): riveted grey-green plate with a zig-zag along the roof's front edge, 8 m panels (ads atlas)
    import sb_texture as sbt_b
    rv0, rv1 = sbt_b.ROOFBAND[0] / 1024.0, (sbt_b.ROOFBAND[1] - 0.5) / 1024.0
    band = along_even(rf - 2, 800.0)
    by0, by1 = ru - 150, p["ROOF_TOP_FRONT"] + 10
    for (pa, na), (pb, nb) in zip(band[:-1], band[1:]):
        A2, B2 = at(pa, na, rf - 2), at(pb, nb, rf - 2)
        nm = (np.array(na) + np.array(nb)) / 2
        parts["ads"].quad((A2[0], by0, A2[1]), (B2[0], by0, B2[1]), (B2[0], by1, B2[1]), (A2[0], by1, A2[1]),
                          (-nm[0], 0, -nm[1]), ((0.0, rv1), (1.0, rv1), (1.0, rv0), (0.0, rv0)))
    # WM82: box mullions at the set-back windows, balcony and parapet rail posts, and one continuous sign band
    import sb_texture as sbt_
    ud_, uy_, lh_ = LUX["ud"], LUX["uy"], LUX["lh"]
    wd_ = ud_ + BALC_D
    for pt, nn in along_even(wd_, 300.0):
        parts["concrete"].oriented_box(at(pt, nn, wd_ - 8), nn, 22, 14, uy_ - lh_, uy_)
        parts["padwall"].oriented_box(at(pt, nn, ud_ + 8), nn, 6, 6, uy_ - lh_, uy_ - lh_ + 107)
    for pt, nn in along_even(ud_ + 10, 600.0):
        parts["padwall"].oriented_box(at(pt, nn, ud_ + 10), nn, 6, 6, uy_ + p["U_FASCIA"] + 51, uy_ + p["U_FASCIA"] + 102)
    va0, va1 = sbt_.FASCIA[0] / 1024.0, (sbt_.FASCIA[1] - 0.5) / 1024.0
    sb0_, sb1_ = uy_ - lh_ - SIGN_H, uy_ - lh_
    band = along_even(ud_ - 2, SIGN_SLOT)
    seq = sbt_.FASCIA_SEQ                       # atlas slots (u0, u1) in order around the stadium
    for k, ((pa, na), (pb, nb)) in enumerate(zip(band[:-1], band[1:])):
        A2, B2 = at(pa, na, ud_ - 2), at(pb, nb, ud_ - 2)
        nm = (np.array(na) + np.array(nb)) / 2
        u0, u1 = seq[k % len(seq)]
        parts["ads"].quad((A2[0], sb0_, A2[1]), (B2[0], sb0_, B2[1]), (B2[0], sb1_, B2[1]), (A2[0], sb1_, A2[1]),
                          (-nm[0], 0, -nm[1]), ((u0, va1), (u1, va1), (u1, va0), (u0, va0)))
    sweep(parts["metal"], pieces, [((rb - 30, p["ROOF_TOP_BACK"]), (rb - 30, p["ROOF_TOP_BACK"] + 150), "in"),
                                   ((rb + 10, p["ROOF_TOP_BACK"]), (rb + 10, p["ROOF_TOP_BACK"] + 150), "out")], hint_fn)
    # WM25: no press box (the 1980s end-zone photo shows an unbroken upper deck at the curve)

    # ---- grandstand ends at the bleacher corners (WM23, from the end-on photo): no solid wall.  The roof end
    # shows as a dark band; the back of the upper deck is closed by a see-through steel mesh screen whose front
    # is cut away in a big quarter-ellipse arch (seats visible through it); the deck itself shows its stepped
    # end profile; behind the lower deck the concourse wall; a tan masonry block closes the very back.
    rf, rb, ru = p["ROOF_FRONT_D"], p["ROOF_BACK_D"], p["ROOF_UNDER"]
    ud, uf = p["U_FRONT_D"], p["U_FRONT_Y"] + p["U_FASCIA"]
    ex = p["EXT_D"]
    A_D = (ex - ud) * 0.78                         # arch: centred on (ud, ru), reaching 78 % back and down to the fascia
    A_Y = ru - uf

    def arch_y(d):
        q = (d - ud) / A_D
        return ru - A_Y * math.sqrt(max(0.0, 1.0 - q * q)) if q < 1.0 else ru

    def slab(mesh, A2, B2, ya0, ya1, yb0, yb1, face, uvs=400.0):
        """quad between depth points A2 (heights ya0..ya1) and B2 (yb0..yb1)."""
        if max(ya1 - ya0, yb1 - yb0) <= 1.0:
            return
        L = np.linalg.norm(B2 - A2)
        mesh.quad((A2[0], ya0, A2[1]), (B2[0], yb0, B2[1]), (B2[0], yb1, B2[1]), (A2[0], ya1, A2[1]),
                  np.array([face[0], 0, face[1]]),
                  ((0, ya0 / uvs), (L / uvs, yb0 / uvs), (L / uvs, yb1 / uvs), (0, ya1 / uvs)))

    for (pt, nn), inward in ((pieces[0][0], pieces[0][1][0]), (pieces[-1][1], pieces[-1][0][0])):
        face = np.array(pt) - np.array(inward)            # faces the bleachers
        face = face / np.linalg.norm(face)
        P_ = lambda d: at(pt, nn, d) + face * 2.0
        # roof end band (dark), full roof depth
        dsr = np.linspace(rf, rb, 12)
        for d0, d1 in zip(dsr[:-1], dsr[1:]):
            slab(parts["roof"], P_(d0), P_(d1), ru - 60, roof_top_y(p, d0), ru - 60, roof_top_y(p, d1), face)
        # upper deck: stepped end profile from the underside up to the seat line
        dsu = np.linspace(ud, ex, 28)
        for d0, d1 in zip(dsu[:-1], dsu[1:]):
            dm = (d0 + d1) / 2
            top = upper_deck_y(p, dm) + 60 if dm > ud + 30 else uf
            slab(parts["concrete"], P_(d0), P_(d1), underside_y(p, d0), top, underside_y(p, d1), top, face)
        # WM65: end of the luxury-box row
        slab(parts["concrete"], P_(ud), P_(ud + p["LUX_D"]), uy - p["LUX_H"] - SIGN_H, uy, uy - p["LUX_H"] - SIGN_H, uy, face)   # WM82: down past the sign band
        # WM43 (end-on photo): the opening is a big arch that starts at the TOP of the front post (roof level) and
        # sweeps back and DOWN onto the seat rake -- concave toward the seats.  Behind/above the curve the end is
        # closed by a solid grey wall up to the roof; in front of it the end is open.  Front post full height.
        K_D = (ex - ud) * 0.62                     # curve would reach the deck front level 62 % of the way back
        K_Y = ru - uf

        def knee_y(d):                             # ellipse centred at (deck front, fascia top)
            q = (d - ud) / K_D
            return uf + K_Y * math.sqrt(max(0.0, 1.0 - q * q)) if q < 1.0 else uf

        dsk = np.linspace(ud, ex, 30)
        for d0, d1 in zip(dsk[:-1], dsk[1:]):
            s0, s1 = upper_deck_y(p, d0) + 60, upper_deck_y(p, d1) + 60
            y0, y1 = max(knee_y(d0), s0), max(knee_y(d1), s1)
            Pa2, Pb2 = P_(d0) + face * 6, P_(d1) + face * 6
            slab(parts["concrete"], Pa2, Pb2, y0, ru, y1, ru, face)                 # solid end wall
            if knee_y(d0) > s0 and knee_y(d1) > s1:                                  # steel rib on the curve
                Pa3, Pb3 = P_(d0) + face * 12, P_(d1) + face * 12
                ya, yb = knee_y(d0), knee_y(d1)
                parts["metal"].quad((Pa3[0], ya - 20, Pa3[1]), (Pb3[0], yb - 20, Pb3[1]), (Pb3[0], yb + 20, Pb3[1]),
                                    (Pa3[0], ya + 20, Pa3[1]), np.array([face[0], 0, face[1]]))
        # WM64: no separate front post -- the first/last roof column stands at each end
        # WM57: lower deck end -- solid concrete from the ground up to the seat line, front wall to the back
        dse = np.linspace(0.0, l_end, 36)
        for d0, d1 in zip(dse[:-1], dse[1:]):
            dm = (d0 + d1) / 2
            top = lower_deck_y(p, dm) + 60 if dm > 30 else p["L_FRONT"]
            slab(parts["concrete"], P_(d0), P_(d1), 0.0, top, 0.0, top, face)
        # behind the lower deck: concourse wall from the ground up to the deck underside
        dsl = np.linspace(l_end, ex, 8)
        for d0, d1 in zip(dsl[:-1], dsl[1:]):
            slab(parts["concrete"], P_(d0), P_(d1), 0.0, underside_y(p, d0), 0.0, underside_y(p, d1), face)
        # tan masonry block closing the back (ground to above the roof edge)
        Pm = at(pt, nn, ex - 120) + face * 150
        parts["concrete_light"].oriented_box((Pm[0], Pm[1]), (nn[0], nn[1]), 420, 300, 0.0, roof_top_y(p, rb) + 120)

    # ---- east bleachers (Dawg Pound): open single deck on a curved front that continues the bowl
    bl_full = bleacher_path(p)
    bl = bleacher_path(p, p["B_GAP"])            # WM48: seating block trimmed clear of the grandstand
    END_AISLE.add(_pkey(bl[-1][1][0]))
    sweep(parts["padwall"], bl, [((0, 0), (0, p["B_FRONT"]), "in")], hint_fn)   # WM55: field wall stops at the gaps
    front_wall(parts["padwall"], bl, p["B_FRONT"], hint_fn)                         # WM86 (was WM84 rail)
    be, bs, b_end, b_top, btab = stepped_edges(0.0, p["B_FRONT"], p["B_ROWS"], p["B_TREAD"], p["B_RISE"], p["B_AISLES"], front_walk=1, aisle_jump=p["B_JUMP"])
    # WM26/WM32: bleacher tunnels (one per section, beside the aisle away from the centre line)
    rows_b = [r for r in btab if r[3]]
    walk_y = [r for r in btab if not r[3] and r[0] == p["B_AISLES"][0]][0][2]
    register_tunnels(bl, rows_b, TUNNEL_ROWS[0], TUNNEL_ROWS[1], p["B_RISE"], "away", floor_y=walk_y)
    # WM51: no tunnel at the two outer ends (user screenshot) -- drop the outermost one each side
    _bt = [(k_, tn) for k_, lst in TUNNELS.items() for tn in lst if tn["deck"] == "bleach"]
    _bx = lambda tn: at(np.array(tn["p0"]) * (1 - tn["tc"]) + np.array(tn["p1"]) * tn["tc"], np.array(tn["n0"]), tn["d0"])[0]
    for k_, tn in (min(_bt, key=lambda e: _bx(e[1])), max(_bt, key=lambda e: _bx(e[1]))):
        TUNNELS[k_].remove(tn)
    _sl, _ot = slope_edges(btab, p["B_TREAD"], p["B_RISE"])
    _wall = [e for e in _ot if e[2] == "in" and e[1][1] - e[0][1] > p["B_RISE"]]          # WM49: blue section wall
    _ot = [e for e in _ot if e not in _wall]
    sweep(parts["steps"], bl, _sl, hint_fn); sweep(parts["concrete"], bl, _ot, hint_fn)   # WM40 sloped base
    sweep(parts["padwall"], bl, _wall, hint_fn)
    sweep(parts["seat_blue"], bl, bs, hint_fn, seat=True)
    build_tunnels(lambda tn: tn["deck"] == "bleach")
    # WM48: closed concrete end walls on the cut ends (front wall .. rake .. back, down to the ground) and a
    # concrete floor in each gap between the bleachers and the grandstand, behind the field wall
    prof = [(0.0, p["B_FRONT"])] + [(r[1] + p["B_TREAD"] / 2, r[2] + p["B_RISE"] / 2) for r in btab] + [(b_end, b_top), (b_end + p["B_WALK"] + 30, b_top + 150.0)]
    for (pt_, nn_), inward in ((bl[0][0], bl[0][1][0]), (bl[-1][1], bl[-1][0][0])):
        face = np.array(pt_) - np.array(inward); face /= np.linalg.norm(face)
        for (d0, y0), (d1, y1) in zip(prof[:-1], prof[1:]):
            A2, B2 = at(pt_, nn_, d0) + face * 1.0, at(pt_, nn_, d1) + face * 1.0
            parts["concrete"].quad((A2[0], 0.0, A2[1]), (B2[0], 0.0, B2[1]), (B2[0], y1, B2[1]), (A2[0], y0, A2[1]),
                                   np.array([face[0], 0, face[1]]),
                                   ((d0 / 400, 0), (d1 / 400, 0), (d1 / 400, y1 / 400), (d0 / 400, y0 / 400)))
    for full_pt, cut in ((bl_full[0][0], bl[0][0]), (bl_full[-1][1], bl[-1][1])):
        (fp, fn), (cp, cn) = full_pt, cut
        q = [at(fp, fn, 0.0), at(cp, cn, 0.0), at(cp, cn, b_end + p["B_WALK"] + 30), at(fp, fn, b_end + p["B_WALK"] + 30)]
        parts["concrete"].quad(*[(c[0], 2.0, c[1]) for c in q], np.array([0, 1.0, 0]),
                               tuple((c[0] / 400, c[1] / 400) for c in q))
    # WM53 (photos): walkway along the top behind the last row, closed by a low back wall the boards stand on
    bw_d, bw_h = b_end + p["B_WALK"], 150.0
    sweep(parts["concrete"], bl, [((b_end, b_top), (bw_d, b_top), "up")], hint_fn)
    sweep(parts["padwall"], bl, [((bw_d, b_top), (bw_d, b_top + bw_h), "in")], hint_fn)
    sweep(parts["concrete"], bl, [((bw_d, b_top + bw_h), (bw_d + 30, b_top + bw_h), "up")], hint_fn)
    zb = ZE + b_end
    back = np.array([at(pc[0][0], pc[0][1], b_end) for pc in bl] + [at(bl[-1][1][0], bl[-1][1][1], b_end)])
    order = np.argsort(back[:, 0])

    def back_z(x):
        return float(np.interp(x, back[order, 0], back[order, 1]))

    # ---- scoreboard and advertising boards above/behind the bleachers
    sz = zb + p["B_WALK"] + 60                    # WM53: right behind the back wall
    sbx = p["SB_X"]
    sy0 = b_top + 70                              # bottom of the board just above the back wall (photo)
    for lx in (sbx - 1500, sbx + 1500):
        parts["metal"].box((lx - 40, 0, sz + 20), (lx + 40, sy0, sz + 100))
    # WM18: scoreboard face painted from the reference photos (texture 49 atlas rows 0..400 = face), 38.6 m x 15 m;
    # the game's video screen sits on its centre board.  u = 1 at -x (that side is on the RIGHT seen from the field).
    SBW, SBH = 3860.0, 1500.0
    parts["roof"].box((sbx - SBW / 2 - 100, sy0, sz), (sbx + SBW / 2 + 100, sy0 + SBH + 160, sz + 120))
    fy0, fy1, fz = sy0 + 80, sy0 + 80 + SBH, sz - 3
    VA = 400 / 1024
    parts["ads"].quad((sbx - SBW / 2, fy0, fz), (sbx + SBW / 2, fy0, fz), (sbx + SBW / 2, fy1, fz), (sbx - SBW / 2, fy1, fz),
                      (0, 0, -1), ((1, VA), (0, VA), (0, 0), (1, 0)))
    parts["scoreboard"].quad((sbx - SBW / 2, fy0, sz + 123), (sbx + SBW / 2, fy0, sz + 123), (sbx + SBW / 2, fy1, sz + 123),
                             (sbx - SBW / 2, fy1, sz + 123), (0, 0, 1))
    import sb_texture as sbt
    bx0, by0, bx1, by1 = sbt.BOARD
    board_centre = (sbx + SBW / 2 - (bx0 + bx1) / 2 * SBW, fy1 - (by0 + by1) / 2 * SBH, fz)     # u -> x is mirrored
    scoreboard = dict(board_centre=board_centre, board_w=(bx1 - bx0) * SBW, board_h=(by1 - by0) * SBH,
                      face_z=fz, inside=(sbx, (fy0 + fy1) / 2, sz + 60))
    # WM60: live-digit quads (Landmark jumbowall materials) -> world boxes (x_left, x_right, y_bottom, y_top, z) on
    # the face; the face's u runs toward -x, so image-left (as seen from the field) is the larger x
    px2x = lambda px: sbx + SBW / 2 - px / 1024.0 * SBW
    py2y = lambda py: fy1 - py / 400.0 * SBH
    scoreboard['digits'] = {m_: (px2x(b[0]), px2x(b[2]), py2y(b[3]), py2y(b[1]), fz - 3.0) for m_, b in sbt.DIGITS.items()}
    # WM20: the big cola sign north of the scoreboard (+x, raised on posts) and the pizza board south of it
    # WM53 (photo): boards ~31 m either side (~4 m clear of the scoreboard) of the scoreboard centre, on short legs off the back wall
    for cx, bw_, bh_, lift, atlas in ((sbx + 3080, 1500.0, 560.0, 250.0, sbt.AD_L), (sbx - 3080, 1500.0, 560.0, 250.0, sbt.AD_R)):
        az = back_z(cx) + p["B_WALK"] + 80
        v0, v1 = [x / 1024 for x in atlas]
        y_b = sy0 + lift
        for lx in (cx - bw_ / 2 + 120, cx + bw_ / 2 - 120):
            parts["metal"].box((lx - 25, 0, az - 25), (lx + 25, y_b, az + 25))
        parts["metal"].box((cx - bw_ / 2 - 40, y_b, az - 20), (cx + bw_ / 2 + 40, y_b + bh_ + 40, az + 80))
        parts["ads"].quad((cx - bw_ / 2, y_b, az - 23), (cx + bw_ / 2, y_b, az - 23), (cx + bw_ / 2, y_b + bh_, az - 23),
                          (cx - bw_ / 2, y_b + bh_, az - 23), (0, 0, -1), ((1, v1), (0, v1), (0, v0), (1, v0)))

    # ---- light banks on the roof front edge (lattice frame + lamp panel), facing the field
    def light_tower(base2, face, y0, height, panel_w=1400.0, panel_h=650.0):
        f = np.array([face[0], 0.0, face[1]]); f /= np.linalg.norm(f)
        s = np.array([-f[2], 0.0, f[0]])
        B = np.array([base2[0], 0.0, base2[1]])
        top = y0 + height
        for sx in (-1, 1):
            c = B + s * sx * 500
            parts["metal"].oriented_box((c[0], c[2]), face, 30, 30, y0, top)
        for yy in (y0 + height * 0.5, top):
            parts["metal"].oriented_box((B[0], B[2]), (s[0], s[2]), 25, 1030, yy - 15, yy + 15)
        pc = B + f * 10
        a = pc - s * panel_w / 2
        b = pc + s * panel_w / 2
        tilt = f * 120
        parts["lights"].quad(a + [0, top, 0], b + [0, top, 0], b + [0, top + panel_h, 0] - tilt, a + [0, top + panel_h, 0] - tilt, f,
                             ((0, 1), (2, 1), (2, 0), (0, 0)))
        parts["metal"].quad(a + [0, top, 0] - f * 30, b + [0, top, 0] - f * 30, b + [0, top + panel_h, 0] - tilt - f * 30,
                            a + [0, top + panel_h, 0] - tilt - f * 30, -f)

    # ---- 1993 light towers, WM15 (aerial photo mapped onto the field with a homography): six wide steel
    # frames on the back of the roof, each carrying a long low lamp wall.  Per sideline one near the bleacher
    # end (z ~ +56 m) and one toward the west end (z ~ -33 m); two on the west curve, ~20 deg either side of it.
    banks = []
    TILT = math.radians(7)            # WM24: rack nearly vertical (photo)

    def beam(mesh, p0, p1, w=24.0):
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        d = p1 - p0; d /= np.linalg.norm(d)
        ref = np.array([0.0, 1.0, 0.0]) if abs(d[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        a = np.cross(d, ref); a /= np.linalg.norm(a)
        b = np.cross(d, a)
        h = w / 2
        ring = [a * h + b * h, -a * h + b * h, -a * h - b * h, a * h - b * h]
        for k in range(4):
            r0, r1 = ring[k], ring[(k + 1) % 4]
            mesh.quad(p0 + r0, p0 + r1, p1 + r1, p1 + r0, (r0 + r1))

    def roof_tower(target, height=520.0, depth=420.0, bank_w=2800.0, bank_h=900.0, posts=8, rake=850.0):
        # site: grandstand front point whose direction from the field centre best matches the target, then
        # slid along the stand (arc length) so the whole frame stays on the roof at the grandstand ends
        PP = [np.array(pieces[0][0][0])] + [np.array(pc[1][0]) for pc in pieces]
        NN = [np.array(pieces[0][0][1])] + [np.array(pc[1][1]) for pc in pieces]
        S = np.concatenate([[0.0], np.cumsum([np.linalg.norm(PP[i + 1] - PP[i]) for i in range(len(PP) - 1)])])
        ang = math.atan2(target[1], target[0])
        k = min(range(len(PP)), key=lambda i: abs(math.remainder(math.atan2(PP[i][1], PP[i][0]) - ang, 2 * math.pi)))
        margin = bank_w / 2 + 400.0
        sk = float(np.clip(S[k], margin, S[-1] - margin))
        i = int(np.clip(np.searchsorted(S, sk) - 1, 0, len(PP) - 2))
        t = (sk - S[i]) / (S[i + 1] - S[i])
        pt = PP[i] * (1 - t) + PP[i + 1] * t
        nn = NN[i] * (1 - t) + NN[i + 1] * t; nn /= np.linalg.norm(nn)
        f = -np.array([nn[0], 0.0, nn[1]])                                    # toward the field
        sv = np.array([-f[2], 0.0, f[0]])
        # WM17: front legs just behind the roof's front edge (fascia), not at the back
        d_base = p["ROOF_FRONT_D"] + depth / 2 + 120.0
        b2 = at(pt, nn, d_base)
        y0 = roof_top_y(p, d_base)
        B = np.array([b2[0], y0, b2[1]])
        top = y0 + height
        # WM24 (close-up photo): a wide open steel frame of 8 x 2 posts with X-bracing between them, standing on the
        # roof; on top an almost vertical rack of 8 rows x 25 floodlights (texture 72 repainted, see-through between
        # lamps) with a steel rail behind every row; long raking struts run from the rack top back down to the roof
        # at both ends and at the third points.
        m = parts["metal"]
        rack_top = top + bank_h
        fw = bank_w * 0.96
        xs = np.linspace(-fw / 2, fw / 2, posts)
        node = lambda x, r, y: B + sv * x + f * r * depth / 2 + np.array([0.0, y - y0, 0.0])
        ybase = lambda r: roof_top_y(p, d_base - r * depth / 2) - 10.0
        for x in xs:                                                          # posts, front and back rows, to the rack top
            for r in (-1, 1):
                beam(m, node(x, r, ybase(r)), node(x, r, rack_top), 24)
            beam(m, node(x, -1, top), node(x, 1, top), 20)                    # cross ties at rack bottom and top
            beam(m, node(x, -1, rack_top - 10), node(x, 1, rack_top - 10), 20)
        for y in (y0 + 40, top, rack_top - 10):                               # girders along the frame
            for r in (-1, 1):
                beam(m, node(-fw / 2, r, y), node(fw / 2, r, y), 24)
        for q in range(posts - 1):                                            # X-bracing under the rack, both faces
            for r in (-1, 1):
                beam(m, node(xs[q], r, ybase(r)), node(xs[q + 1], r, top), 16)
                beam(m, node(xs[q + 1], r, ybase(r)), node(xs[q], r, top), 16)
        # raking struts: rack top (back row) down to the roof behind the frame
        for x in (xs[0], xs[posts // 3], xs[2 * posts // 3], xs[-1]):
            foot_d = d_base + depth / 2 + rake
            beam(m, node(x, -1, rack_top - 10), B + sv * x - f * (depth / 2 + rake) + np.array([0.0, roof_top_y(p, foot_d) - y0, 0.0]), 22)
            beam(m, node(x, -1, top), B + sv * x - f * (depth / 2 + rake * 0.55) + np.array([0.0, roof_top_y(p, d_base + depth / 2 + rake * 0.55) - y0, 0.0]), 16)
        # floodlight rack: one see-through lamp panel, nearly vertical, on the front face of the frame
        up = np.array([0.0, math.cos(TILT), 0.0]) + f * math.sin(TILT)
        face = f * math.cos(TILT) - np.array([0.0, math.sin(TILT), 0.0])
        c0 = B + np.array([0, height, 0]) + f * (depth / 2 + 35)
        a = c0 - sv * bank_w / 2; b = c0 + sv * bank_w / 2
        A, Bq, C, D = a, b, b + up * bank_h, a + up * bank_h
        parts["lamps"].quad(A, Bq, C, D, face, ((0, 1), (1, 1), (1, 0), (0, 0)))
        for rr in range(9):                                                   # steel rail behind every lamp row
            yy = rr / 8.0
            e0, e1 = A + up * bank_h * yy - face * 25, Bq + up * bank_h * yy - face * 25
            beam(m, e0 - sv * 20, e1 + sv * 20, 22)
        banks.append(dict(centre=(c0 + up * bank_h / 2 + face * 25).tolist(), right=sv.tolist(), up=up.tolist(),
                          face=face.tolist(), w=bank_w, h=bank_h))

    # ---- WM29: aisle hand rails like Landmark's -- a centre rail down every aisle (on posts, 95 cm above the steps),
    # broken at the cross aisles, in the lower deck, upper deck and bleachers; plus a rail over every tunnel mouth.
    tabs_ = deck_tables(p)
    def aisle_rails(path, table, tread):
        rows = [r for r in table if r[3]]
        runs, cur = [], []
        for r in table:                       # split the deck into runs of consecutive seat rows
            if r[3]:
                cur.append(r)
            elif cur:
                runs.append(cur); cur = []
        if cur:
            runs.append(cur)
        for (q0, m0), (q1, m1) in merge_straight(path):
            q0, m0, q1, m1 = (np.array(v, float) for v in (q0, m0, q1, m1))
            for run in runs:
                # aisle t positions per row (same rule as seat_spans); keep only aisles stable along the run
                def aisles(d):
                    L = np.linalg.norm(at(q1, m1, d) - at(q0, m0, d))
                    nsec = piece_sections(q0, m0, q1, m1)
                    return nsec, [k / nsec + min(AISLE_W / L, 0.4 / nsec) / 2 for k in range(nsec)]
                groups, gcur, gn = [], [], None
                for r in run:
                    n_, _ = aisles(r[1] + tread - 25)
                    if gn is None or n_ == gn:
                        gcur.append(r); gn = n_
                    else:
                        groups.append((gn, gcur)); gcur, gn = [r], n_
                if gcur:
                    groups.append((gn, gcur))
                for nsec_, grp in groups:
                    if len(grp) < 2:
                        continue
                    da, ya = grp[0][1] + 15, grp[0][2] + 95
                    db, yb = grp[-1][1] + tread - 15, grp[-1][2] + 95
                    end_ = _pkey(q1) in END_AISLE
                    for k in range(nsec_ + (1 if end_ else 0)):
                        def pa(t, d, y):
                            pp = q0 * (1 - t) + q1 * t; nn_ = m0 * (1 - t) + m1 * t; nn_ /= np.linalg.norm(nn_)
                            c = at(pp, nn_, d); return np.array([c[0], y, c[1]])
                        def t_at(d):
                            L_ = np.linalg.norm(at(q1, m1, d) - at(q0, m0, d))
                            if k == nsec_:                       # WM56: rail in the closing end aisle
                                return 1.0 - min(AISLE_W / L_, 0.4 / nsec_) / 2
                            return k / nsec_ + min(AISLE_W / L_, 0.4 / nsec_) / 2
                        beam(parts["metal"], pa(t_at(da), da, ya), pa(t_at(db), db, yb), 7)
                        for qq in np.linspace(0.0, 1.0, max(2, len(grp) // 5 + 1)):
                            dq = da + (db - da) * qq; yq = ya + (yb - ya) * qq
                            beam(parts["metal"], pa(t_at(dq), dq, yq - 95 + 2), pa(t_at(dq), dq, yq), 6)
    aisle_rails(pieces, tabs_["lower"][0], p["L_TREAD"])
    aisle_rails(pieces, tabs_["upper"][0], p["U_TREAD"])
    aisle_rails(bl, tabs_["bleach"][0], p["B_TREAD"])
    for lst in TUNNELS.values():                  # rail across the top of each tunnel mouth (back face)
        for tn in lst:
            q0, m0, q1, m1, tc = np.array(tn["p0"]), np.array(tn["n0"]), np.array(tn["p1"]), np.array(tn["n1"]), tn["tc"]
            pq = q0 * (1 - tc) + q1 * tc; nq = m0 * (1 - tc) + m1 * tc; nq /= np.linalg.norm(nq)
            tdir = (q1 - q0) / np.linalg.norm(q1 - q0)
            yb_ = tabs_["bleach"][0][[r for r in range(len(tabs_["bleach"][0]))][0]][2]
            rows_b2 = [r for r in tabs_["bleach"][0] if r[3]]
            ytop = rows_b2[TUNNEL_ROWS[1]][2] + p["B_RISE"] + 95       # parapet top (WM31)
            dr = tn["d1"] + TUNNEL_WALL / 2
            c0_ = at(pq, nq, dr) + tdir * (TUNNEL_W / 2 + TUNNEL_WALL / 2)
            c1_ = at(pq, nq, dr) - tdir * (TUNNEL_W / 2 + TUNNEL_WALL / 2)
            beam(parts["metal"], np.array([c0_[0], ytop + 90, c0_[1]]), np.array([c1_[0], ytop + 90, c1_[1]]), 7)
            for c_ in (c0_, c1_, (c0_ + c1_) / 2):
                beam(parts["metal"], np.array([c_[0], ytop, c_[1]]), np.array([c_[0], ytop + 90, c_[1]]), 6)

    for sx in (1.0, -1.0):
        for tx, tz in ((6500.0, 5600.0), (7000.0, -3300.0), (3400.0, -8900.0)):
            roof_tower((sx * tx, tz))

    return parts, dict(l_top=l_top, u_top=u_top, b_top=b_top, zb=zb, pieces=pieces, banks=banks, scoreboard=scoreboard)


def star_ring(mesh, inner, outer, y, hint=(0, 1, 0), samples=360, uvscale=400.0):
    """Ring surface between two star-shaped closed loops around the origin."""
    def radius(loop, ang):
        d = np.array([math.cos(ang), math.sin(ang)])
        best = None
        for i in range(len(loop)):
            a, b = np.array(loop[i]), np.array(loop[(i + 1) % len(loop)])
            e = b - a
            M = np.array([[d[0], -e[0]], [d[1], -e[1]]])
            if abs(np.linalg.det(M)) < 1e-12:
                continue
            t, s = np.linalg.solve(M, a)
            if t > 0 and -1e-9 <= s <= 1 + 1e-9:
                best = t if best is None else min(best, t)
        return best

    angs = np.linspace(0, 2 * math.pi, samples + 1)
    ri = [radius(inner, a) for a in angs]
    ro = [radius(outer, a) for a in angs]
    for k in range(samples):
        a0, a1 = angs[k], angs[k + 1]
        P = []
        for r, a in ((ri[k], a0), (ri[k + 1], a1), (ro[k + 1], a1), (ro[k], a0)):
            P.append((r * math.cos(a), y, r * math.sin(a)))
        uv = [(q[0] / uvscale, q[2] / uvscale) for q in P]
        # points are (x = r cos, z = r sin): stored as (x, y, z)
        mesh.quad(*P, np.array(hint, float), uv)


def ext_pieces(p):
    """WM34: the west-curve grandstand pieces that get the field-level seat extension (same zone as the boxes)."""
    pcs = grandstand_path(p)
    return [pc for pc in pcs if (pc[0][0][1] + pc[1][0][1]) / 2 < p["BOX_Z"]]


def ext_geometry(p):
    """(d_front, y_front, edges, seat_edges, table) of the extension rows, stepping down toward the field."""
    K, rise, tread = p["EXT_ROWS"], p["EXT_RISE"], p["L_TREAD"]
    d_front = -K * tread
    y_front = p["L_FRONT"] - K * rise
    e, se, d_end, y_top, tab = stepped_edges(d_front, y_front, K, tread, rise, front_walk=1)
    e = e + [((0.0, y_top), (0.0, p["L_FRONT"]), "in")]          # riser up to the lower deck's first tread
    return d_front, y_front, e, se, tab


def front_loop(p, ext=False):
    """Closed stand-front loop: grandstand outline plus the bleacher front line.
    ext=True: the WM34 west-curve extension's front wall instead of the lower-deck front there."""
    pieces = grandstand_path(p)
    if ext:
        d_front = ext_geometry(p)[0]
        ex = {id(pc) for pc in ext_pieces(p)}
        exk = [(pc[0][0], pc[1][0]) for pc in ext_pieces(p)]
        def pnt(i):
            q, n = (pieces[0][0] if i == 0 else pieces[i - 1][1])
            in_ext = any(np.allclose(q, a) or np.allclose(q, b) for a, b in exk)
            return tuple(at(q, n, d_front)) if in_ext else q
        loop = [pnt(i) for i in range(len(pieces) + 1)]
    else:
        loop = [pieces[0][0][0]] + [pc[1][0] for pc in pieces]
    bl = bleacher_path(p)
    loop += [pc[0][0] for pc in reversed(bl)][:-1]     # back along the bleacher front (R -> L), L already first
    return loop


def add_ground(parts, p, extra, track_hull_local):
    # apron (dirt) from the warning-track hull to the stand front line
    star_ring(parts["dirt"], track_hull_local, front_loop(p), 0.0, samples=p["GROUND_SAMPLES"])


def to_xz(loop):
    return [(x, z) for x, z in loop]
