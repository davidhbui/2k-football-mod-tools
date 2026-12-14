"""SF56: Chicago surroundings for Soldier Field, 1993, laid out from the user's aerial photo (from the south,
looking north: Loop skyline north with the Sears Tower to the north-west, Field Museum just north-east of the
stadium, Shedd on the lakefront, Lake Michigan and Burnham Harbor to the east, parking lots between the
stadium and the lake, rail yards and roads to the west).

Frame = the Soldier Field model: metres, +x WEST, +z NORTH, y up, origin = field centre (game = x 100).
Real positions (lat/lon) -> metres east/north of the field centre, then pulled in radially: full size inside
R_FULL, beyond that at K_FAR per metre, and every object is scaled by the same factor, so each building keeps
the angle it fills as seen from the field (the game draws the surroundings inside a limited distance).

build() -> dict with
    'ground': (V, I, UV)       a disk of radius R_GROUND carrying the painted land-use map (paint_ground())
    'b_<style>': (V, I)        building boxes grouped by facade style
    'antenna': (V, I)          masts
plus meta['buildings'] = list of (name, x, z, height_m) for the notes.
"""
import math
import numpy as np

LAT0, LON0 = 41.8623, -87.6167           # Soldier Field, field centre
M_LAT, M_LON = 111_000.0, 82_950.0
R_FULL, K_FAR = 300.0, 0.116             # real metres kept at full size, then 0.116 m per metre (Hancock ~740 m)
R_GROUND = 740.0                         # outer edge of the ground ring (Cleveland's ring reached 760 m)
R_BAND = 740.0                           # distant skyline / lake horizon band
GROUND_Y = -0.06
# SF91 (toolchain "Shadows: the rules" #1): the model frame (+z = north end) is the stadium's own frame, not the
# compass.  Measured on the user's 2019 Maxar satellite images (soldier_field_08 / _19, north-up): both sidelines and
# both end lines of the field border agree on a 3.8 deg turn (sidelines 2.5 / 5.1 deg, end lines 3.5 / 4.3 deg; the
# spread is the image's slight tilt), north end toward the WEST of true north.  STADIUM_AZ = true azimuth of the
# model's +z.  This is the one place it lives; soldier_shade imports it for the sun.
STADIUM_AZ = -3.8
_CA, _SA = math.cos(math.radians(STADIUM_AZ)), math.sin(math.radians(STADIUM_AZ))

STYLE_COLOR = {'black': '#1f2226', 'white': '#d8d5cc', 'stone': '#b8ab95', 'granite': '#a08e86', 'glass': '#5e7f8c',
               'brick': '#8a5b48', 'dark': '#3a4046', 'marble': '#e6e2d6'}


def en(lat, lon):
    return (lon - LON0) * M_LON, (lat - LAT0) * M_LAT


def to_stadium(E, N):
    """SF91: real metres (east, north) -> metres along the stadium's own axes (east' = model -x, north' = model +z)."""
    return E * _CA - N * _SA, E * _SA + N * _CA


def to_real(Es, Ns):
    """inverse of to_stadium."""
    return Es * _CA + Ns * _SA, -Es * _SA + Ns * _CA


def compass_axes():
    """SF91: unit vectors (x, z) in the model frame of true east and true north (city boxes are square to these)."""
    e = to_stadium(1.0, 0.0); n = to_stadium(0.0, 1.0)
    return (-e[0], e[1]), (-n[0], n[1])


def squeeze(d):
    return d if d < R_FULL else R_FULL + K_FAR * (d - R_FULL)


def unsqueeze(dc):
    return dc if dc < R_FULL else R_FULL + (dc - R_FULL) / K_FAR


def place(E, N):
    """real metres east/north -> (x, z, scale) in the model frame (+x west).  SF91: turned into the stadium's axes first."""
    E, N = to_stadium(E, N)
    d = math.hypot(E, N)
    s = squeeze(d) / d if d > 1e-6 else 1.0
    return -E * s, N * s, s


# ------------------------------------------------------------------------------------------- land use
def _seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    t = np.clip(((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy + 1e-9), 0, 1)
    return np.hypot(px - ax - t * vx, py - ay - t * vy)


def _poly_dist(px, py, pts):
    d = np.full(np.shape(px), 1e9)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        d = np.minimum(d, _seg_dist(px, py, ax, ay, bx, by))
    return d


LSD = [(330, -2600), (330, -700), (320, 250), (250, 430), (135, 700), (110, 1200), (95, 2700), (95, 4500)]   # 1993 Lake Shore Drive (east of the stadium, between the Field Museum and the Shedd)
RAIL = [(-250, -2600), (-250, 700), (-470, 1500), (-560, 2700), (-600, 4500)]                               # Illinois Central / Metra lines and yards
ROOSEVELT = [(-3000, 566), (-560, 566), (60, 600)]


def classify(E, N, Es=None, Ns=None):
    """real metres -> class index: 0 urban, 1 water, 2 park, 3 parking, 4 rail, 5 road, 6 plaza, 7 runway, 8 beach.
    SF91: Es / Ns = the same points along the stadium's axes; the stadium-hugging lawn and plaza use those."""
    E = np.asarray(E, float); N = np.asarray(N, float)
    if Es is None:
        Es, Ns = to_stadium(E, N)
    c = np.zeros(E.shape, int)
    # shoreline / water
    shore = np.where(N > 1500, 120.0, np.where(N > 600, 120 + (1500 - N) / 900 * 180, np.where(N > -700, 349.0, 450.0)))
    water = E > shore
    island = (E > 680) & (E < 930) & (N > -1300) & (N < 470)                  # Northerly Island / Meigs Field
    water &= ~island
    shedd_pt = (np.hypot(E - 250, N - 600) < 110)                             # Shedd Aquarium point
    water &= ~shedd_pt
    adler = (np.hypot(E - 800, N - 445) < 70)
    water &= ~adler
    c[water] = 1
    land = ~water
    beach = land & (E > shore - 25) & (E <= shore) & (N > 1500)
    c[beach] = 8
    park = land & (((E > -630) & (E < 110) & (N > 700) & (N < 2500)) |                       # Grant Park
                   ((E > -160) & (E < 330) & (N > 280) & (N < 720)) |                        # Museum Campus lawns
                   (island & ~((E > 790) & (E < 830))) | shedd_pt | adler)
    c[park] = 2
    lawn = land & (np.abs(Es) < 175) & (Ns > -330) & (Ns < 280)                # lawns and trees round the stadium (photo; stadium frame)
    c[lawn] = 2
    parking = land & (((E > 120) & (E < 315) & (N > -720) & (N < 260)) |
                      ((E > -160) & (E < 120) & (N > -640) & (N < -330)))
    c[parking] = 3
    plaza = land & (np.abs(Es) < 108) & (Ns > -150) & (Ns < 215)               # paved apron under the stadium (stadium frame)
    c[plaza] = 6
    runway = island & (E > 790) & (E < 830) & (N > -1200) & (N < 380)
    c[runway] = 7
    rail_w = np.where(N < 700, 160.0, 90.0)
    rail = land & (_poly_dist(E, N, RAIL) < rail_w / 2)
    c[rail] = 4
    road = land & ((_poly_dist(E, N, LSD) < 22) | (_poly_dist(E, N, ROOSEVELT) < 14))
    c[road] = 5
    return c


CLASS_RGB = {0: (122, 118, 110), 1: (52, 92, 118), 2: (86, 122, 68), 3: (128, 126, 120), 4: (104, 90, 76),
             5: (66, 66, 68), 6: (176, 170, 158), 7: (60, 60, 62), 8: (196, 182, 150)}


def _grid(size):
    R = R_GROUND
    j, i = np.mgrid[0:size, 0:size].astype(float)
    xc = R - (i + 0.5) / size * 2 * R
    zc = R - (j + 0.5) / size * 2 * R
    dc = np.hypot(xc, zc)
    d = np.where(dc < R_FULL, dc, R_FULL + (dc - R_FULL) / K_FAR)
    s = np.where(dc > 1e-6, d / np.maximum(dc, 1e-6), 1.0)
    Es, Ns = -xc * s, zc * s
    E, N = to_real(Es, Ns)
    return E, N, dc


def classify_grid(size=1024):
    """land-use class per pixel of paint_ground()'s image."""
    E, N, dc = _grid(size)
    return classify(E, N)


def paint_ground(size=1024, seed=1993):
    """Top view of the compressed ground disk: image row 0 = north edge (+z), column 0 = WEST edge (+x).
    Urban areas get a street grid laid out in REAL metres (so it gets denser with distance, as it looks from
    the field), parking lots get rows of cars, rail yards get tracks."""
    rng = np.random.default_rng(seed)
    R = R_GROUND
    j, i = np.mgrid[0:size, 0:size].astype(float)
    xc = R - (i + 0.5) / size * 2 * R          # +x west: column 0 is the west edge
    zc = R - (j + 0.5) / size * 2 * R
    dc = np.hypot(xc, zc)
    d = np.vectorize(unsqueeze)(dc)
    s = np.where(dc > 1e-6, d / np.maximum(dc, 1e-6), 1.0)
    Es, Ns = -xc * s, zc * s                   # stadium axes (the texel's place in the model frame, unsqueezed)
    E, N = to_real(Es, Ns)                     # SF91: real (compass) metres for everything placed by compass
    c = classify(E, N, Es, Ns)
    img = np.zeros((size, size, 3), float)
    for k, col in CLASS_RGB.items():
        img[c == k] = col
    # urban: streets every 100 m (N-S) / 200 m (E-W) in real space, varied block tones
    urb = c == 0
    sx = np.abs(((E + 50) % 100) - 50) < 7
    sz = np.abs(((N + 100) % 200) - 100) < 7
    blk = (np.floor(E / 100) * 31 + np.floor(N / 200) * 17) % 5
    tone = np.array([0.92, 1.0, 1.06, 0.86, 1.12])[blk.astype(int)]
    img[urb] *= tone[urb][:, None]
    img[urb & (sx | sz)] = (84, 84, 86)
    # parking: rows of cars (bright specks) on asphalt, aisles every 18 m
    pk = c == 3
    rows = (np.abs((N % 18) - 9) < 3)
    cars = rng.random(N.shape) < 0.35
    tint = rng.choice(np.array([[170, 40, 40], [40, 60, 140], [220, 220, 220], [30, 30, 30], [150, 150, 160]]), size=N.shape)
    m = pk & rows & cars
    img[m] = tint[m]
    # rail: tracks every 6 m
    rl = c == 4
    img[rl & (np.abs((E % 6) - 3) < 0.9)] = (58, 52, 48)
    # water: gentle variation; park: mottled; roads: dashed centre line
    wt = c == 1
    img[wt] *= (1 + 0.05 * np.sin(E / 37.0) * np.sin(N / 53.0))[wt][:, None]
    pkm = c == 2
    img[pkm] *= (1 + 0.08 * rng.standard_normal(N.shape))[pkm][:, None]
    img += rng.normal(0, 3, img.shape)
    out = np.clip(img, 0, 255).astype(np.uint8)
    out[dc > R] = (52, 92, 118)                # outside the disk (not used)
    return out


# ------------------------------------------------------------------------------------------- buildings
# (name, lat, lon, width E-W m, depth N-S m, height m, style, extras)
B = [
    # Loop and Near North skyline (1993)
    ('Sears Tower', 41.8789, -87.6359, 68, 68, 442, 'black', {'tiers': [(1.0, 1.0, 0.46), (1.0, 0.66, 0.61), (0.66, 0.66, 0.84), (0.33, 0.66, 1.0)], 'masts': [(-8, 85), (8, 85)]}),
    ('Amoco Building', 41.8853, -87.6216, 59, 59, 346, 'white', {}),
    ('John Hancock Center', 41.8988, -87.6229, 80, 50, 344, 'black', {'taper': 0.62, 'masts': [(-10, 100), (10, 100)]}),
    ('Two Prudential Plaza', 41.8847, -87.6227, 42, 42, 237, 'granite', {'spire': 66}),
    ('One Prudential Plaza', 41.8846, -87.6236, 52, 40, 183, 'stone', {}),
    ('AT&T Corporate Center', 41.8800, -87.6327, 50, 50, 270, 'granite', {'spire': 37}),
    ('311 South Wacker', 41.8774, -87.6355, 50, 50, 270, 'stone', {'crown': 23}),
    ('First National Bank', 41.8817, -87.6297, 60, 38, 259, 'stone', {}),
    ('Chicago Board of Trade', 41.8778, -87.6323, 44, 44, 184, 'stone', {}),
    ('Leo Burnett Building', 41.8868, -87.6293, 44, 44, 193, 'stone', {}),
    ('Smurfit-Stone Building', 41.8866, -87.6250, 42, 40, 177, 'glass', {}),
    ('Water Tower Place', 41.8976, -87.6230, 60, 40, 262, 'marble', {}),
    ('900 North Michigan', 41.8994, -87.6247, 50, 44, 265, 'stone', {}),
    ('Lake Point Tower', 41.8917, -87.6123, 60, 60, 197, 'dark', {}),
    ('Harbor Point', 41.8851, -87.6152, 40, 40, 221, 'dark', {}),
    ('NBC Tower', 41.8908, -87.6212, 44, 34, 191, 'stone', {}),
    ('Illinois Center 1', 41.8873, -87.6215, 50, 34, 136, 'black', {}),
    ('Illinois Center 2', 41.8878, -87.6200, 50, 34, 122, 'black', {}),
    ('Columbus Plaza', 41.8857, -87.6198, 40, 34, 172, 'glass', {}),
    ('Mercantile Exchange N', 41.8823, -87.6378, 40, 40, 168, 'stone', {}),
    ('Mercantile Exchange S', 41.8813, -87.6378, 40, 40, 168, 'stone', {}),
    ('Northwestern Atrium', 41.8829, -87.6407, 60, 50, 179, 'glass', {}),
    ('Sears/Dearborn group', 41.8810, -87.6290, 60, 50, 150, 'stone', {}),
    ('Inland Steel / Monroe', 41.8810, -87.6260, 50, 40, 140, 'dark', {}),
    ('Mather / Wacker Dr', 41.8865, -87.6330, 40, 40, 150, 'glass', {}),
    ('Civic Opera', 41.8825, -87.6375, 60, 50, 170, 'stone', {}),
    ('Federal Center', 41.8790, -87.6300, 50, 40, 160, 'black', {}),
    ('Prairie / Dearborn Park', 41.8710, -87.6290, 60, 40, 80, 'brick', {}),
    ('Printers Row', 41.8735, -87.6290, 60, 40, 70, 'brick', {}),
    ('Hilton Chicago', 41.8724, -87.6244, 80, 40, 90, 'brick', {}),
    ('Blackstone / Michigan', 41.8740, -87.6244, 40, 36, 70, 'stone', {}),
    ('Auditorium Building', 41.8760, -87.6250, 70, 60, 72, 'stone', {}),
    ('Fine Arts / Michigan', 41.8780, -87.6247, 50, 40, 85, 'stone', {}),
    ('Michigan Ave 1', 41.8800, -87.6247, 50, 40, 95, 'brick', {}),
    ('Michigan Ave 2', 41.8820, -87.6247, 50, 40, 110, 'stone', {}),
    ('Michigan Ave 3', 41.8840, -87.6247, 50, 40, 100, 'brick', {}),
    ('Michigan Ave 4', 41.8690, -87.6244, 50, 40, 60, 'brick', {}),
    ('Michigan Ave 5', 41.8705, -87.6244, 40, 40, 75, 'stone', {}),
    ('South Loop 1', 41.8680, -87.6270, 60, 40, 55, 'brick', {}),
    ('South Loop 2', 41.8700, -87.6310, 50, 50, 45, 'brick', {}),
    # Museum Campus and lakefront
    ('Field Museum', 41.8663, -87.6170, 210, 110, 28, 'marble', {'centre': (60, 50, 40)}),
    ('Shedd Aquarium', 41.8676, -87.6140, 100, 90, 20, 'marble', {'centre': (34, 34, 32)}),
    ('Adler Planetarium', 41.8663, -87.6068, 46, 46, 15, 'granite', {'centre': (22, 22, 22)}),
    ('Meigs Field terminal', 41.8590, -87.6080, 40, 20, 8, 'white', {}),
    ('McCormick Place Lakeside', 41.8517, -87.6140, 300, 200, 26, 'black', {}),
    # near south side, west of the rail yards (low)
    ('Warehouse 1', 41.8600, -87.6260, 90, 60, 18, 'brick', {}),
    ('Warehouse 2', 41.8560, -87.6270, 120, 70, 15, 'brick', {}),
    ('Warehouse 3', 41.8640, -87.6280, 80, 60, 22, 'brick', {}),
    ('Cermak / Prairie 1', 41.8540, -87.6230, 70, 50, 30, 'brick', {}),
    ('Lakeside apartments', 41.8470, -87.6200, 40, 40, 70, 'stone', {}),
]


_OUTLINE = None


OUTLINE_STEP = 0.25          # degrees per profile sample
EDGE_TUCK = 2.5              # m: the ground's inner edge sits this far inside the stadium's outer wall
GROUND_CONTACT = 1.5         # m: model parts that come down below this meet the ground


def outline():
    """SF57: Soldier Field's outer outline at ground level, as a radius profile (one value per 0.25 deg,
    a = atan2(z, x)).  Every part of the model that comes down to the ground (walls, colonnade fronts, the north
    terrace, the field wall) is drawn top-down into a 0.5 m grid, small slivers are closed (+-2 m), and along each
    ray the outermost covered point is where the stadium meets the ground.  Where the stands are raised with
    nothing under their outer rim (the south curve) the ground runs on underneath them to the next wall, so from
    outside you see ground under the stands, not a hole; from inside the bowl it stays hidden under the stands.  (Cleveland's
    WM81 rule took the per-5-degree maximum and widened it +-10 deg, which over Soldier's square north terrace
    and colonnade corners left open gaps between the stadium and the ground; Metro has no ground of its own
    there, so the gaps would show sky.)"""
    global _OUTLINE
    if _OUTLINE is None:
        from PIL import Image, ImageDraw, ImageFilter
        import soldier_model as sm
        arr = sm.build().arrays()
        S, R = 2.0, 260.0
        Npx = int(2 * R * S)
        im = Image.new('L', (Npx, Npx), 0); dr = ImageDraw.Draw(im)
        for k, (v, i) in arr.items():
            if k == 'field':
                continue
            v = np.asarray(v); I = np.asarray(i).reshape(-1, 3)
            for t in I:
                T = v[t]
                if T[:, 1].min() >= GROUND_CONTACT:
                    continue                                  # raised (stands, overhangs): the ground runs on under it
                xy = [((R + p[0]) * S, (R + p[2]) * S) for p in T]
                dr.polygon(xy, fill=255)
                for a_, b_ in ((0, 1), (1, 2), (2, 0)):        # vertical walls project to lines
                    if T[a_, 1] < GROUND_CONTACT and T[b_, 1] < GROUND_CONTACT:
                        dr.line([xy[a_], xy[b_]], fill=255, width=2)
        im = im.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
        occ = np.asarray(im) > 0
        n = int(round(360 / OUTLINE_STEP))
        rs = np.arange(0, R, 0.25)
        prof = np.zeros(n)
        for k in range(n):
            a = math.radians(k * OUTLINE_STEP)
            cx_ = ((R + rs * math.cos(a)) * S).astype(int); cz_ = ((R + rs * math.sin(a)) * S).astype(int)
            ok = (cx_ >= 0) & (cx_ < Npx) & (cz_ >= 0) & (cz_ < Npx)
            hit = np.zeros(len(rs), bool); hit[ok] = occ[cz_[ok], cx_[ok]]
            prof[k] = rs[hit].max() if hit.any() else 0.0
        _OUTLINE = prof
    return _OUTLINE


def rin(a, half_span=0.0):
    """inner edge radius at angle a (radians): the smallest outer-wall radius within +-half_span (radians) of a,
    minus EDGE_TUCK, so the straight edge between two ring vertices never leaves a gap at the wall."""
    p = outline(); n = len(p)
    k0 = int(math.floor((math.degrees(a - half_span) % 360) / OUTLINE_STEP))
    k1 = int(math.ceil((math.degrees(a + half_span) % 360) / OUTLINE_STEP))
    ks = range(k0, k1 + 1) if k1 >= k0 else list(range(k0, n)) + list(range(0, k1 + 1))
    return float(min(p[k % n] for k in ks)) - EDGE_TUCK


def ground_ring(n_half=60):
    """Two strips (north half a = 0..180 deg, south half 180..360 deg), inner = rin(a), outer = R_GROUND."""
    V, I, UV = [], [], []
    hs = math.pi / n_half
    for h in range(2):
        base = len(V)
        for k in range(n_half + 1):
            a = math.pi * (h + k / n_half)
            for r in (rin(a, hs), R_GROUND):
                x, z = r * math.cos(a), r * math.sin(a)
                V.append((x, GROUND_Y, z)); UV.append(((R_GROUND - x) / (2 * R_GROUND), (R_GROUND - z) / (2 * R_GROUND)))
        for k in range(n_half):
            a0, b0, a1, b1 = base + 2 * k, base + 2 * k + 1, base + 2 * k + 2, base + 2 * k + 3
            I += [a0, a1, b1, a0, b1, b0]
    return np.array(V, np.float32), np.array(I, np.uint32), np.array(UV, np.float32)


BAND_H = 60.0


def band(n=36):
    """Vertical ring at R_BAND, BAND_H tall: the distant skyline / lake horizon strip (u = bearing / 360 from north,
    clockwise; v 0 top, 1 bottom)."""
    V, I, UV = [], [], []
    for k in range(n + 1):
        brg = 360.0 * k / n                        # bearing from north, clockwise (east = 90)
        E, N = math.sin(math.radians(brg)), math.cos(math.radians(brg))
        x, z = -E * R_BAND, N * R_BAND
        V += [(x, BAND_H + GROUND_Y, z), (x, GROUND_Y - 2.0, z)]
        UV += [(k / n, 0.0), (k / n, 1.0)]
    for k in range(n):
        a, b, c, d = 2 * k, 2 * k + 1, 2 * k + 2, 2 * k + 3
        I += [a, c, d, a, d, b]
    return np.array(V, np.float32), np.array(I, np.uint32), np.array(UV, np.float32)


class Mesh:
    def __init__(self):
        self.parts = {}
        self.faces = []          # (part key, 'side' | 'roof', [4 corners]) for the game builder

    def _p(self, k):
        return self.parts.setdefault(k, ([], []))

    def quad(self, k, a, b, c, d):
        v, i = self._p(k); n = len(v)
        v += [a, b, c, d]; i += [n, n + 1, n + 2, n, n + 2, n + 3]

    def box(self, k, cx, cz, hx, hz, y0, y1, top=1.0):
        """box square to the compass (SF91: hx along true west, hz along true north), side faces + roof; `top`
        scales the roof footprint (taper).  Corner order as before (same winding)."""
        (ex, ez), (nx, nz) = compass_axes()
        wx, wz = -ex, -ez                                   # true west = model "+x" of the box
        def at(sx, sz, k_=1.0):
            return (cx + (sx * hx * wx + sz * hz * nx) * k_, cz + (sx * hx * wz + sz * hz * nz) * k_)
        sq = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        b = [at(sx, sz) for sx, sz in sq]
        t = [at(sx, sz, top) for sx, sz in sq]
        for q in range(4):
            a0, a1, b0, b1 = b[q], b[(q + 1) % 4], t[q], t[(q + 1) % 4]
            c4 = [(a0[0], y0, a0[1]), (a1[0], y0, a1[1]), (b1[0], y1, b1[1]), (b0[0], y1, b0[1])]
            self.quad(k, *c4); self.faces.append((k, 'side', c4))
        c4 = [(p[0], y1, p[1]) for p in t]
        self.quad(k, *c4); self.faces.append((k, 'roof', c4))


def build():
    m = Mesh()
    meta = {'buildings': []}
    for name, lat, lon, w, dpt, h, style, ex in B:
        E, N = en(lat, lon)
        x, z, s = place(E, N)
        k = 'b_' + style
        hx, hz, H = w / 2 * s, dpt / 2 * s, h * s
        if 'tiers' in ex:                       # Sears: bundled tubes stepping back
            y = 0.0
            for fx, fz, fh in ex['tiers']:
                m.box(k, x, z, hx * fx, hz * fz, y, H * fh); y = H * fh
        else:
            m.box(k, x, z, hx, hz, 0.0, H, top=ex.get('taper', 1.0))
        if 'centre' in ex:                      # museums: raised centre block
            cw, cd, ch = ex['centre']
            m.box(k, x, z, cw / 2 * s, cd / 2 * s, 0.0, ch * s)
        if 'crown' in ex:
            m.box(k, x, z, hx * 0.55, hz * 0.55, H, H + ex['crown'] * s)
        if 'spire' in ex:
            m.box('antenna', x, z, 1.2 * s, 1.2 * s, H, H + ex['spire'] * s)
        for off, mh in ex.get('masts', []):
            (ex_, ez_), _ = compass_axes()                 # SF91: mast offsets along true east
            m.box('antenna', x + off * s * ex_, z + off * s * ez_, 1.0 * s, 1.0 * s, H, H + mh * s)
        meta['buildings'].append((name, round(x, 1), round(z, 1), h, round(math.hypot(E, N))))
    # ground ring: inner edge = just inside Soldier's outer wall (Cleveland WM81 rule), outer edge R_GROUND;
    # north half (z >= 0) and south half, UV = top view of paint_ground() (u west -> east, v north -> south)
    V, I, UV = ground_ring()
    out = {'ground': (np.array(V, np.float32), np.array(I, np.uint32), np.array(UV, np.float32))}
    bv, bi, buv = band()
    out['band'] = (bv, bi, buv)
    meta['faces'] = m.faces
    for k, (v, i) in m.parts.items():
        out[k] = (np.array(v, np.float32), np.array(i, np.uint32))
    return out, meta


if __name__ == '__main__':
    parts, meta = build()
    for k, p in parts.items():
        print(k, len(p[0]), 'verts')
    for b in meta['buildings'][:12]:
        print(b)
    from PIL import Image
    Image.fromarray(paint_ground(1024)).save('/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/chicago_ground.png')
