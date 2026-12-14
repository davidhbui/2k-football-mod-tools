"""Cleveland 1993 surroundings for Landmark Coliseum's exterior SCNE (Lake Erie north, downtown south-east).

Game frame: +x = north, +z = east, y up, centimetres, origin = field centre.
Real positions (lat/lon) are converted to metres east/north of the field centre and then pulled in radially
(full size inside 250 m, half rate beyond) with every object scaled by the same factor, so each building keeps
the angle it fills as seen from the field.
"""
import math, os
import numpy as np

LAT0, LON0 = 41.50611, -81.69944          # Cleveland Municipal Stadium, field centre
M_LAT, M_LON = 111_000.0, 83_300.0
R_IN, R_OUT = 217.0, 760.0                # exterior ground ring (m, compressed space)


def en(lat, lon):
    return ((lon - LON0) * M_LON, (lat - LAT0) * M_LAT)


def squeeze(d):
    return d if d < 250 else 250 + 0.5 * (d - 250)


def place(E, N):
    """real metres -> (x_cm, z_cm, scale)"""
    d = math.hypot(E, N)
    s = squeeze(d) / d if d > 1e-6 else 1.0
    return N * s * 100.0, E * s * 100.0, s


# ------------------------------------------------------------------ mesh builder
class Mesh:
    def __init__(self):
        self.P, self.N, self.UV, self.tris = [], [], [], {}
        self.seq, self.key = [], 0.0        # draw order: Landmark's exterior is painted in draw order (no depth test)

    face_keys = False

    def _add(self, role, tris):
        self.tris.setdefault(role, []).extend(tris)
        key = self.key
        if self.face_keys:                  # buildings: paint each face by its own distance (far first)
            P = np.array([self.P[i] for t in tris for i in t])
            key = float(np.hypot(P[:, 0].mean(), P[:, 2].mean()))
        for t in tris:
            self.seq.append((key, len(self.seq), role, t))

    def ordered(self):
        """[(role, [tris])] far -> near, consecutive runs of one role merged."""
        out = []
        for key, _, role, t in sorted(self.seq, key=lambda q: (-q[0], q[1])):
            if out and out[-1][0] == role:
                out[-1][1].append(t)
            else:
                out.append((role, [t]))
        return out

    def nv(self):
        return len(self.P)

    def quad(self, role, a, b, c, d, uv=((0, 1), (1, 1), (1, 0), (0, 0)), n=None):
        """a,b,c,d counter-clockwise seen from the front."""
        a, b, c, d = map(lambda v: np.asarray(v, float), (a, b, c, d))
        g = np.cross(b - a, d - a); g = g / (np.linalg.norm(g) + 1e-9)
        if n is None:
            n = g
        elif np.dot(g, n) < 0:                 # wind to match the requested facing
            a, b, c, d = a, d, c, b
            uv = (uv[0], uv[3], uv[2], uv[1])
        n = np.asarray(n, float)
        i = self.nv()
        for p, t in zip((a, b, c, d), uv):
            self.P.append(p); self.N.append(n); self.UV.append(t)
        self._add(role, [(i, i + 1, i + 2), (i, i + 2, i + 3)])

    def tri(self, role, a, b, c, uv=((0, 1), (1, 1), (0.5, 0))):
        a, b, c = map(np.asarray, (a, b, c))
        n = np.cross(b - a, c - a); n = n / (np.linalg.norm(n) + 1e-9)
        i = self.nv()
        for p, t in zip((a, b, c), uv):
            self.P.append(p); self.N.append(n); self.UV.append(t)
        self._add(role, [(i, i + 1, i + 2)])

    def poly(self, role, pts, y, uvscale, up=True):
        pts = [tuple(p) for p in pts]
        T = earcut(pts)
        i = self.nv()
        for x, z in pts:
            self.P.append(np.array([x, y, z])); self.N.append(np.array([0.0, 1.0, 0.0]))
            self.UV.append((z / uvscale, x / uvscale))
        for a, b, c in T:
            # CCW seen from above (+y): in (x,z) with y up, front = cross((b-a),(c-a)).y > 0
            pa, pb, pc = (np.array([pts[k][0], 0, pts[k][1]]) for k in (a, b, c))
            if np.cross(pb - pa, pc - pa)[1] < 0:
                b, c = c, b
            self._add(role, [(i + a, i + b, i + c)])


def earcut(pts):
    """Ear clipping for a simple polygon (list of (x, z)); returns index triangles."""
    P = np.array(pts, float)
    n = len(P)
    area = 0.5 * sum(P[i, 0] * P[(i + 1) % n, 1] - P[(i + 1) % n, 0] * P[i, 1] for i in range(n))
    idx = list(range(n)) if area > 0 else list(range(n))[::-1]
    out = []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= -1e-9 and cross(b, c, p) >= -1e-9 and cross(c, a, p) >= -1e-9

    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        m = len(idx)
        for k in range(m):
            ia, ib, ic = idx[k - 1], idx[k], idx[(k + 1) % m]
            a, b, c = P[ia], P[ib], P[ic]
            cr = cross(a, b, c)
            if cr <= 1e-9:
                if abs(cr) <= 1e-9 and np.dot(b - a, c - b) > 0:   # collinear: drop the middle point
                    idx.pop(k); break
                continue
            if any(inside(P[j], a, b, c) for j in idx if j not in (ia, ib, ic)):
                continue
            out.append((ia, ib, ic)); idx.pop(k); break
        else:
            raise RuntimeError('earcut stuck')
    out.append(tuple(idx))
    return out


def box(M, role, cx, cz, w, d, y0, y1, tile, rot=0.0, roof='roof', sides=(1, 1, 1, 1)):
    """Axis box footprint w (along z/east) x d (along x/north), walls with tiled UVs (tile=(tw,th) cm)."""
    c, s = math.cos(rot), math.sin(rot)
    hw, hd = w / 2, d / 2
    # corners in (x, z): order counter-clockwise seen from above
    loc = [(-hd, -hw), (-hd, hw), (hd, hw), (hd, -hw)]
    cs = [(cx + x * c - z * s, cz + x * s + z * c) for x, z in loc]
    tw, th = tile
    for k in range(4):
        if not sides[k]:
            continue
        (x0, z0), (x1, z1) = cs[k], cs[(k + 1) % 4]
        # walls whose outside faces away from the stadium are never seen from the bowl: skip them
        nx, nz = -(z1 - z0), (x1 - x0)                 # outward normal (CCW corners seen from above)
        mx, mz = (x0 + x1) / 2, (z0 + z1) / 2
        if CULL and (nx * -mx + nz * -mz) / (math.hypot(nx, nz) * math.hypot(mx, mz) + 1e-9) < -0.15:
            continue
        L = math.hypot(x1 - x0, z1 - z0)
        u1, v1 = L / tw, (y1 - y0) / th
        # wall seen from outside: bottom-left -> bottom-right -> top-right -> top-left
        M.quad(role, (x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0),
               uv=((0, v1), (u1, v1), (u1, 0), (0, 0)))
    if roof:
        r = ROOF_UV
        M.quad(roof, (cs[0][0], y1, cs[0][1]), (cs[3][0], y1, cs[3][1]), (cs[2][0], y1, cs[2][1]),
               (cs[1][0], y1, cs[1][1]), uv=((r[0], r[3]), (r[2], r[3]), (r[2], r[1]), (r[0], r[1])), n=(0, 1, 0))
    return cs


def pyramid(M, role, cx, cz, w, d, y0, y1, rot=0.0):
    c, s = math.cos(rot), math.sin(rot)
    hw, hd = w / 2, d / 2
    loc = [(-hd, -hw), (-hd, hw), (hd, hw), (hd, -hw)]
    cs = [(cx + x * c - z * s, cz + x * s + z * c) for x, z in loc]
    top = (cx, y1, cz)
    for k in range(4):
        (x0, z0), (x1, z1) = cs[k], cs[(k + 1) % 4]
        M.tri(role, (x0, y0, z0), (x1, y0, z1), top, uv=((0, 1), (1, 1), (0.5, 0.9)))


CULL = True
ROOF_UV = (0.14, 0.14, 0.36, 0.36)     # a plain roof block inside the land texture


# ------------------------------------------------------------------ the city
# (name, lat, lon, height m, footprint E-W m, N-S m, role, kind)
BUILDINGS = [
    ('Key Tower', 41.50111, -81.69389, 289, 46, 46, 'stone_b', 'key'),
    ('Terminal Tower', 41.49806, -81.69389, 216, 34, 34, 'stone_a', 'terminal'),
    ('200 Public Square', 41.50000, -81.69167, 201, 62, 36, 'glass_b', 'bp'),
    ('Erieview Tower', 41.50528, -81.68861, 161, 30, 64, 'glass_a', 'slab'),
    ('One Cleveland Center', 41.50361, -81.68917, 137, 40, 40, 'office_b', 'chisel'),
    ('Fifth Third Center', 41.50139, -81.68972, 136, 36, 36, 'glass_b', 'stepped'),
    ('Justice Center', 41.50222, -81.69667, 128, 44, 30, 'office_d', 'box'),
    ('Celebrezze Federal Building', 41.50472, -81.69194, 128, 70, 26, 'office_a', 'box'),
    ('National City Center', 41.49900, -81.68930, 125, 40, 40, 'office_a', 'box'),
    ('Ameritrust Tower', 41.49960, -81.68830, 119, 34, 34, 'office_a', 'box'),
    ('Ohio Bell Building', 41.49820, -81.69030, 111, 30, 30, 'stone_a', 'deco'),
    ('Eaton Center', 41.50200, -81.68800, 108, 40, 34, 'glass_a', 'box'),
    ('Marriott Key Center', 41.50160, -81.69440, 103, 34, 22, 'stone_b', 'box'),
    ('800 Superior', 41.50120, -81.69050, 94, 30, 30, 'office_b', 'box'),
    ('55 Public Square', 41.49990, -81.69500, 91, 34, 24, 'office_b', 'box'),
    ('Centennial', 41.49920, -81.68780, 88, 70, 60, 'stone_a', 'box'),
    ('North Point Tower', 41.50480, -81.68950, 87, 40, 30, 'glass_b', 'box'),
    ('Standard Building', 41.50050, -81.69550, 86, 30, 24, 'office_c', 'box'),
    ('1100 Superior', 41.50170, -81.68880, 85, 34, 30, 'office_a', 'box'),
    ('Landmark Office Towers', 41.49750, -81.69500, 79, 60, 30, 'stone_a', 'box'),
    ('AECOM Building', 41.50300, -81.69070, 77, 30, 26, 'office_d', 'box'),
    ('Ameritech Center', 41.50400, -81.68780, 77, 50, 40, 'office_c', 'box'),
    ('Bond Court Westin', 41.50300, -81.69000, 68, 30, 24, 'office_d', 'box'),
    ('Guardian Building', 41.49920, -81.69150, 67, 40, 30, 'stone_a', 'box'),
    ('Rockefeller Building', 41.49850, -81.69900, 65, 30, 26, 'office_c', 'box'),
    ('Federal Reserve Bank', 41.50100, -81.69200, 62, 60, 40, 'stone_b', 'box'),
    ('Cleveland City Hall', 41.50470, -81.69350, 40, 100, 55, 'stone_a', 'box'),
    ('County Courthouse', 41.50430, -81.69650, 38, 100, 50, 'stone_b', 'box'),
    ('Public Auditorium', 41.50450, -81.69520, 30, 110, 70, 'stone_a', 'box'),
    ('Reserve Square', 41.50250, -81.68400, 81, 40, 24, 'office_d', 'box'),
    # Warehouse District / Flats edge (low brick)
    ('Warehouse 1', 41.50020, -81.70050, 30, 50, 30, 'office_c', 'box'),
    ('Warehouse 2', 41.50120, -81.70250, 26, 60, 34, 'office_c', 'box'),
    ('Warehouse 3', 41.49900, -81.70200, 34, 40, 40, 'office_c', 'box'),
]

TILE = {  # facade texture tile (cm, real size): 4 bays x 4 floors
    'stone_a': (1400, 1500), 'stone_b': (1400, 1500), 'glass_a': (1200, 1500), 'glass_b': (1200, 1500),
    'office_a': (1400, 1500), 'office_b': (1400, 1500), 'office_c': (1400, 1500), 'office_d': (1400, 1500),
}

Y0 = 110.0   # ground ring height (Landmark's own ring sits at 112)


def building(M, b):
    name, lat, lon, h, w, d, role, kind = b
    E, N = en(lat, lon)
    x, z, s = place(E, N)
    M.key = math.hypot(x, z)
    W, D, H = w * 100 * s, d * 100 * s, h * 100 * s
    tw, th = TILE[role]; tile = (tw * s, th * s)
    y = Y0 - 50
    if kind == 'terminal':
        # podium, shaft, two setbacks, lantern, pyramid roof with spire
        box(M, 'stone_a', x, z, 90 * 100 * s, 60 * 100 * s, y, y + 50 * 100 * s, tile)
        box(M, role, x, z, W, D, y, y + 150 * 100 * s, tile)
        box(M, role, x, z, W * 0.8, D * 0.8, y + 150 * 100 * s, y + 178 * 100 * s, tile)
        box(M, role, x, z, W * 0.6, D * 0.6, y + 178 * 100 * s, y + 196 * 100 * s, tile)
        box(M, role, x, z, W * 0.38, D * 0.38, y + 196 * 100 * s, y + 206 * 100 * s, tile, roof=None)
        pyramid(M, role, x, z, W * 0.38, D * 0.38, y + 206 * 100 * s, y + H)
    elif kind == 'key':
        box(M, role, x, z, W, D, y, y + 200 * 100 * s, tile)
        box(M, role, x, z, W * 0.82, D * 0.82, y + 200 * 100 * s, y + 228 * 100 * s, tile)
        box(M, role, x, z, W * 0.64, D * 0.64, y + 228 * 100 * s, y + 240 * 100 * s, tile, roof=None)
        pyramid(M, role, x, z, W * 0.64, D * 0.64, y + 240 * 100 * s, y + 262 * 100 * s)
        pyramid(M, 'office_b', x, z, 2.5 * 100 * s, 2.5 * 100 * s, y + 262 * 100 * s, y + H)
    elif kind == 'bp':
        # 200 Public Square: tall slab with a stepped notch at the top
        box(M, role, x, z, W, D, y, y + 180 * 100 * s, tile)
        box(M, role, x, z - W * 0.15, W * 0.7, D, y + 180 * 100 * s, y + H, tile)
    elif kind == 'chisel':
        box(M, role, x, z, W, D, y, y + 115 * 100 * s, tile, roof=None)
        # chisel: sloped roof plane rising to the north-east corner
        c = [(x - D / 2, z - W / 2), (x - D / 2, z + W / 2), (x + D / 2, z + W / 2), (x + D / 2, z - W / 2)]
        yt = y + 115 * 100 * s
        M.quad(role, (c[0][0], yt, c[0][1]), (c[3][0], yt, c[3][1]), (c[2][0], y + H, c[2][1]), (c[1][0], yt, c[1][1]),
               uv=((0, 1), (1, 1), (1, 0), (0, 0)))
    elif kind == 'stepped':
        box(M, role, x, z, W, D, y, y + H * 0.82, tile)
        box(M, role, x, z, W * 0.6, D * 0.6, y + H * 0.82, y + H, tile)
    elif kind == 'deco':
        box(M, role, x, z, W, D, y, y + H * 0.7, tile)
        box(M, role, x, z, W * 0.7, D * 0.7, y + H * 0.7, y + H * 0.9, tile)
        box(M, role, x, z, W * 0.45, D * 0.45, y + H * 0.9, y + H, tile)
    elif kind == 'slab':
        box(M, role, x, z, W, D, y, y + H, tile)
    else:
        box(M, role, x, z, W, D, y, y + H, tile, roof='roof' if h >= 100 else None)


# ------------------------------------------------------------------ shoreline and ground
# real shoreline from west to east as (E, N) metres: harbour docks, E 9th pier, Burke Lakefront Airport fill
SHORE = [(-2500, 80), (-1500, 130), (-800, 175), (-300, 150), (0, 140), (300, 150), (500, 115), (800, 80),
         (1200, 85), (2000, 140), (4000, 300)]   # WM81: the lake laps the stadium's north wall (1936 aerial)   # WM72: lake right along the stadium and the downtown edge (1936/1990s aerials)


def shore_compressed(step=90.0):
    pts = []
    for (e0, n0), (e1, n1) in zip(SHORE, SHORE[1:]):
        L = math.hypot(e1 - e0, n1 - n0); k = max(1, int(L / step))
        for t in np.linspace(0, 1, k, endpoint=False):
            pts.append(place(e0 + (e1 - e0) * t, n0 + (n1 - n0) * t)[:2])
    pts.append(place(*SHORE[-1])[:2])
    return [(x / 100, z / 100) for x, z, in pts]       # metres, (x=north, z=east)


_OUT_R = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'stadium_outline_r.npy'))   # m per 5 deg


def rin(a):
    """WM81: inner edge of the surroundings = just inside the stadium's outer wall (was a flat 217 m circle).
    a = atan2(z, x) radians.  Per-5-degree max radius of the model, max-filtered over +-10 deg (bridges the
    bleacher gaps), minus 4 m so the ground tucks under the wall."""
    n = len(_OUT_R)
    k = int(((math.degrees(a) % 360) // 5)) % n
    r = max(_OUT_R[(k + d) % n] for d in range(-2, 3))
    return r - 4.0


def clip_shore():
    """Compressed shoreline clipped to rin(a) < r < R_OUT (metres), west -> east."""
    out = [p for p in shore_compressed() if rin(math.atan2(p[1], p[0])) + 3 < math.hypot(*p) < R_OUT]
    return out


def ground(M, n_arc=32):
    sh = clip_shore()
    M.key = 1e8                    # land after the water
    ang = lambda p: math.atan2(p[1], p[0])          # angle from north toward east
    # land: ring from the west end of the shore, round the south, to the east end of the shore
    aW, aE = ang(sh[0]), ang(sh[-1])                  # aW negative (west), aE positive (east)
    if aW > 0:
        aW -= 2 * math.pi
    # split into west and east halves along the south axis (angle +-pi) to keep each polygon simple
    for half in ('west', 'east'):
        if half == 'east':
            a0, a1 = aE, math.pi
            shore = [p for p in sh if p[1] >= 0]
        else:
            a0, a1 = -math.pi, aW
            shore = [p for p in sh if p[1] < 0]
        outer = [(R_OUT * math.cos(a), R_OUT * math.sin(a)) for a in np.linspace(a0, a1, max(3, int(abs(a1 - a0) / (2 * math.pi) * n_arc) + 1))]
        inner_a0 = math.atan2(shore[0][1], shore[0][0]) if half == 'east' else -math.pi
        inner_a1 = math.pi if half == 'east' else math.atan2(shore[-1][1], shore[-1][0])
        # inner arc runs at R_IN under the stand area
        if half == 'east':
            # boundary: inner arc from north-ish (angle of shore start projected) to south, outer arc back south->east shore, shore back to start
            ia = np.linspace(0.0, math.pi, 37)
            inner = [(rin(a) * math.cos(a), rin(a) * math.sin(a)) for a in ia]
            poly = [(rin(0.0), 0.0), (shore_x_at_z0(sh), 0.0)] + shore + outer + [(-R_OUT, 0.0)] + inner[::-1]
        else:
            ia = np.linspace(-math.pi, 0.0, 37)
            inner = [(rin(a) * math.cos(a), rin(a) * math.sin(a)) for a in ia]
            poly = [(-R_OUT, 0.0)] + outer[1:] + shore + [(shore_x_at_z0(sh), 0.0)] + inner[::-1]
        poly = dedupe(poly)
        M.poly('land', [(x * 100, z * 100) for x, z in poly], Y0, 20000.0)
    M.key = 1e9
    # water: full ring under everything north of the stands, a little below the land
    A = np.linspace(-math.radians(118), math.radians(118), 25)
    i0 = M.nv()
    for a in A:
        for r in (rin(a), R_OUT):
            M.P.append(np.array([r * 100 * math.cos(a), Y0 - 200, r * 100 * math.sin(a)])); M.N.append(np.array([0.0, 1, 0]))
            M.UV.append((r * 100 * math.sin(a) / 6000.0, r * 100 * math.cos(a) / 6000.0))
    for k in range(len(A) - 1):
        a, b, c, d = i0 + 2 * k, i0 + 2 * k + 1, i0 + 2 * k + 3, i0 + 2 * k + 2
        M._add('water', [(a, c, b), (a, d, c)])


def shore_x_at_z0(sh):
    for (x0, z0), (x1, z1) in zip(sh, sh[1:]):
        if z0 <= 0 <= z1 and z1 != z0:
            return x0 + (x1 - x0) * (0 - z0) / (z1 - z0)
    raise ValueError


def dedupe(poly):
    out = []
    for p in poly:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 0.5:
            out.append(p)
    if math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 0.5:
        out.pop()
    return out


# ------------------------------------------------------------------ lake features
def lake(M):
    # harbour breakwater ~ 900 m out, running east-west
    pts = [place(E, 900 + 0.12 * E)[:2] for E in np.linspace(-1150, 1250, 9)]
    M.key = 5.5e7
    pts = [p for p in pts if math.hypot(*p) < (R_OUT - 30) * 100]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        s = 0.55
        h = 300 * s
        M.quad('land', (x0 - 300, Y0 - 200, z0), (x1 - 300, Y0 - 200, z1), (x1 - 300, Y0 - 200 + h, z1), (x0 - 300, Y0 - 200 + h, z0),
               uv=((0.14, 0.36), (0.36, 0.36), (0.36, 0.14), (0.14, 0.14)), n=(-1, 0, 0))
        M.quad('land', (x0 - 300, Y0 - 200 + h, z0), (x1 - 300, Y0 - 200 + h, z1), (x1 + 300, Y0 - 200 + h, z1), (x0 + 300, Y0 - 200 + h, z0),
               uv=((0.14, 0.36), (0.36, 0.36), (0.36, 0.14), (0.14, 0.14)), n=(0, 1, 0))
    # west pierhead lighthouse (white tower, red roof)
    x, z, s = place(-1550, 330)
    M.key = math.hypot(x, z)
    box(M, 'office_b', x, z, 900 * s, 900 * s, Y0 - 200, Y0 - 200 + 1800 * s, (900 * s, 1800 * s), roof=None)
    pyramid(M, 'office_c', x, z, 900 * s, 900 * s, Y0 - 200 + 1800 * s, Y0 - 200 + 2500 * s)
    # lake freighter heading east outside the breakwater
    x, z, s = place(-250, 1150)
    M.key = math.hypot(x, z)
    L, B, Hh = 20000 * s, 2300 * s, 900 * s
    box(M, 'office_c', x, z, L, B, Y0 - 200, Y0 - 200 + Hh, (L, Hh * 4))          # red hull
    box(M, 'office_b', x, z - L * 0.42, 2000 * s, B * 0.9, Y0 - 200 + Hh, Y0 - 200 + Hh + 1100 * s, (2000 * s, 1100 * s))
    box(M, 'office_b', x, z + L * 0.44, 1200 * s, B * 0.9, Y0 - 200 + Hh, Y0 - 200 + Hh + 800 * s, (1200 * s, 800 * s))


# ------------------------------------------------------------------ distant skyline cards
CARD_SECTIONS = {'city': (0.0, 0.5), 'industry': (0.5, 1.0)}


def cards(M):
    """Cut-out silhouettes on the far ring (texture 512x128, alpha)."""
    M.key = 5e7                    # after ground and breakwater, before every building
    R = (R_OUT - 25) * 100
    def card(a0, a1, h, which, reps=1.0):
        u0, u1 = CARD_SECTIONS[which]
        segs = max(1, int(abs(a1 - a0) / math.radians(12)))
        for k in range(segs):
            b0 = a0 + (a1 - a0) * k / segs; b1 = a0 + (a1 - a0) * (k + 1) / segs
            p0 = (R * math.cos(b0), R * math.sin(b0)); p1 = (R * math.cos(b1), R * math.sin(b1))
            # faces the centre: wall from p1 to p0 seen from inside
            M.quad('card', (p1[0], Y0 - 50, p1[1]), (p0[0], Y0 - 50, p0[1]), (p0[0], Y0 - 50 + h, p0[1]), (p1[0], Y0 - 50 + h, p1[1]),
                   uv=((u1, 1), (u0, 1), (u0, 0), (u1, 0)),
                   n=(-math.cos((b0 + b1) / 2), 0.0, -math.sin((b0 + b1) / 2)))
    # angles: 0 = north, +pi/2 = east, pi = south, -pi/2 = west
    card(math.radians(95), math.radians(165), 5200, 'city')        # east / south-east: downtown behind the towers
    card(math.radians(165), math.radians(215), 3000, 'city')       # south: Tremont / south side hills
    card(math.radians(215), math.radians(285), 3600, 'industry')   # south-west / west: Flats bridges, ore docks


def build():
    M = Mesh()
    M.key = 1e9                     # water is painted first
    water_first = True
    ground(M)
    M.face_keys = True
    for b in BUILDINGS:
        building(M, b)
    lake(M)
    M.face_keys = False
    cards(M)
    return M


if __name__ == '__main__':
    M = build()
    print('vertices', M.nv(), {k: len(v) for k, v in M.tris.items()})
