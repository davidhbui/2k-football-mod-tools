"""Cleveland floor with shared vertices (fits small donor slots).

grass: fan disc from the field centre out to just under the warning track (sits 4 cm below the
       game's own field so the game field draws on top; only the part outside it shows).
track: dirt warning-track ring along the stand fronts (TRACK_W wide), 2 cm below the field level.
"""
import math, os
import numpy as np
import cleveland_model as cm

TRACK_W = 450.0
GRASS_BAND = 150.0   # WM7: width of my grass strip inside the track (cm)
FIELD_HX = 2438.0 + 183.0 + 150.0   # half width: 160 ft field + 6 ft border + margin (cm)
FIELD_HZ = 5486.0 + 183.0 + 150.0   # half length incl. end zones


LAST = {}


class Shared:
    def __init__(self):
        self.P, self.UV, self.T = [], [], []

    def v(self, p, uv):
        self.P.append(p); self.UV.append(uv); return len(self.P) - 1

    def arrays(self, dx=0.0):
        P = np.array(self.P, float); P[:, 0] += dx
        N = np.tile([0.0, 1.0, 0.0], (len(P), 1))
        return P, N, np.array(self.UV, float), np.array(self.T, int).reshape(-1, 3)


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


def _up(tri, P):
    a, b, c = (np.array(P[i]) for i in tri)
    return tri if np.cross(b - a, c - a)[1] > 0 else (tri[0], tri[2], tri[1])


def ring_strip(mesh, inner_r, outer_r, samples, y, uvs):
    """Ring between two radius functions as one continuous strip; faces up."""
    inner, outer = [], []
    for k in range(samples):
        a = 2 * math.pi * k / samples
        for rr, lst in ((inner_r(a), inner), (outer_r(a), outer)):
            x, z = rr * math.cos(a), rr * math.sin(a)
            lst.append(mesh.v((x, y, z), (x / uvs, z / uvs)))
    for k in range(samples):
        k1 = (k + 1) % samples
        mesh.T.append(_up((inner[k], outer[k], outer[k1]), mesh.P))
        mesh.T.append(_up((inner[k], outer[k1], inner[k1]), mesh.P))
    seq = [v for k in list(range(samples)) + [0] for v in (inner[k], outer[k])]
    a, b, c = (np.array(mesh.P[i]) for i in seq[:3])
    mesh.strip = seq if np.cross(b - a, c - a)[1] > 0 else [v for k in list(range(samples)) + [0] for v in (outer[k], inner[k])]


def build_ground(p=cm.PARAMS, field_hull=None, grass_samples=360, track_samples=360, y_grass=-4.0, y_track=-2.0,
                 grass_uv=300.0, track_uv=400.0):
    """grass: ring from the game field's edge (field_hull, where the game's own field is known to reach)
    out to 1 m under the track -- the game field draws first, so nothing may cover it.
    track: dirt ring along the stand fronts."""
    loop = cm.front_loop(p, ext=True)          # WM34: track follows the west-curve extension wall
    g, t = Shared(), Shared()
    # never cover the painted field: stay outside both the game field's known extent and the field
    # rectangle incl. end zones and white border (+ margin)
    rect = [(-FIELD_HX, -FIELD_HZ), (FIELD_HX, -FIELD_HZ), (FIELD_HX, FIELD_HZ), (-FIELD_HX, FIELD_HZ)]
    # grass ends exactly where the track begins (same angles, same radius): no overlap, no crack
    # WM7: the inner edge sits GRASS_BAND inside the track (the game's own field shows inside it),
    # but never over the painted field
    # WM8: the game's own field (E_Outside_grass, x -67.0..+74.6 m, z +-102.1 m) shows inside; my grass fills
    # from 30 cm inside its edge (either left/right orientation) out to the track -- no gaps -- and is
    # at least GRASS_BAND wide; it never covers the painted field
    fo = [tuple(q) for q in np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'field_outer_loop_0055.npy'))]
    fm = [(-x, z) for x, z in fo]
    # WM36 (stadium model photo): baseball-style layout -- the grass ends on a big arc centred near home plate
    # (west curve); outside it dirt runs to the stands, so both bleacher-end corners are wide dirt right up to the
    # field's sidelines.  The painted field rectangle (rect) is never covered.
    HZ, HR = -8000.0, 12300.0                      # arc centre z and radius (cm)
    def arc_r(a):
        dx, dz = math.cos(a), math.sin(a)
        b = dz * (-HZ); c = HZ * HZ - HR * HR       # |t d - (0, HZ)|^2 = HR^2
        return -b + math.sqrt(b * b - c)
    loop_stand = cm.front_loop(p)
    grass_out = lambda a: max(radius(rect, a), min(radius(loop, a) - TRACK_W, arc_r(a)))
    # WM37: no grass of ours -- the game's own field grass shows; dirt starts where it ends (or at the arc corners)
    fo = [tuple(q) for q in np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'field_outer_loop_0055.npy'))]
    fm = [(-x, z) for x, z in fo]
    # WM38 (user's arrows): game field grass right out to a normal dirt track along every stand front (no dirt corners)
    # WM62 (stadium-model photo): round grass outfield -- a circle (R = 62 m) centred 12 m toward the west curve --
    # with dirt outside it (wide down both sides toward the bleachers, filling the bleacher end up to the game's
    # yellow line), a dirt infield patch round home plate at the west curve, and a 4.5 m track along every wall.
    OF_CZ, OF_R = -1200.0, 6200.0                 # outfield circle centre z and radius (cm)
    HP_CZ, HP_R = -8000.0, 1500.0                 # home-plate dirt disc (west curve)
    YL = 300.0                                    # game's yellow line ~3 m outside the white border
    HXb, HZb = 2438.0 + 183.0, 5486.0 + 183.0
    def yl_r(a):
        c, s_ = abs(math.cos(a)), abs(math.sin(a))
        return min((HXb + YL) / c if c > 1e-9 else 1e18, (HZb + YL) / s_ if s_ > 1e-9 else 1e18)
    def circ_exit(a, cz, R):
        dz = math.sin(a); b = dz * cz; q = b * b - cz * cz + R * R
        return b + math.sqrt(q) if q > 0 else 0.0
    def circ_entry(a, cz, R):
        dz = math.sin(a); b = dz * cz; q = b * b - cz * cz + R * R
        return b - math.sqrt(q) if q > 0 and b - math.sqrt(q) > 0 else 1e18
    outer = lambda a: max(radius(loop_stand, a), radius(loop, a)) + 60.0
    def dirt_in(a):
        rw = min(radius(loop_stand, a), radius(loop, a))     # WM63: the wall nearest the field (west-curve front rows)
        r = min(circ_exit(a, OF_CZ, OF_R), circ_entry(a, HP_CZ, HP_R), rw - TRACK_W)
        return max(r, yl_r(a))
    grass_in = lambda a: min(dirt_in(a), max(radius(rect, a), min(radius(fo, a) - 30.0, radius(fm, a) - 30.0)))
    LAST.update(grass_in=grass_in, dirt_in=dirt_in)        # WM63: the viewer draws the game's field to grass_in
    ring_strip(g, grass_in, dirt_in, grass_samples, y_grass, grass_uv)
    ring_strip(t, dirt_in, outer, track_samples, y_track, track_uv)
    return g, t


if __name__ == '__main__':
    import render_cle
    g, t = build_ground(field_hull=render_cle.build()[2])
    for nm, m in (('grass', g), ('track', t)):
        P, N, UV, T = m.arrays()
        print(nm, 'verts', len(P), 'tris', len(T), 'x', P[:, 0].min().round(), P[:, 0].max().round(), 'z', P[:, 2].min().round(), P[:, 2].max().round())
