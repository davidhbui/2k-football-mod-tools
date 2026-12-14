"""Soldier Field (Chicago), 1993 configuration -- procedural model.

Frame (metres, Y up, right-handed like the game): field centre at origin,
+z = NORTH (Park District building end), -z = SOUTH (the curved end),
+x = WEST (Lake Shore Drive side), -x = EAST (lake side).
All dimensions live in P so they can be tuned against the photos.

Layout traced from the reference photos (field-rectangle homography on the
south aerial, scale from the near-vertical 2001 aerial):
  * stand fronts: sidelines 39 m from centre (14.6 m off the sideline; the
    front row ~17 m), north wall 65 m, south wall straight across at 64 m
  * single-tier bowl, 54 rows, U-shaped: straight sides, semicircular south
    rim (radius 83 m), rim level at ~23 m all the way round
  * double Doric colonnades on the east and west rims (16 columns per row),
    tetrastyle pavilions with red tile roofs at both ends, 2-level glass
    skybox / press box structure in front of each colonnade
  * north end: steel-framed end-zone stands (1978-79), centred scoreboard on
    top, video board on stilts at the NW corner, the 1939 Park District
    headquarters behind; NW/NE corners are bare concrete terraces
  * floodlights along the colonnade attics + four masts
"""
import math
import bisect
import numpy as np

P = dict(
    FIELD_W=48.768, FIELD_L=109.728,
    FRONT_X=39.0,          # sideline stand front (wall) from centre
    S_FRONT_CZ=-50.0, S_FRONT_B=26.7,   # south stand front: half-ellipse from the side walls (z -50) to -76.7 m
    FRONT_S=76.7,          # (south front apex, for reference)
    # Rim (back of the seating) fitted to the 1990s satellite plan: straight
    # sides, superellipse ends.  South: |x/a|^n + ((CZ-z)/B)^n = 1 beyond RIM_CZ.
    # SF6: refitted to the 2001 near-vertical aerial with its camera solved from
    # the field corners (north-south positions there do not depend on height).
    RIM_X=87.5,            # half width of the rim on the sides
    RIM_CZ=-9.9,           # where the south curve starts
    RIM_B=117.4,           # depth of the south curve beyond RIM_CZ (apex -127.3 m)
    RIM_N=3.07,            # superellipse exponent, south (2 = ellipse; higher = squarer)
    RIM_NCZ=40.0, RIM_NB=81.1, RIM_NN=5.26,  # north end: flat back at 121.1 m, rounded corners (SF7: user's traced line)
    N_RAY_Z=40.0,          # rows round the north end run along rays from (0, N_RAY_Z)
    SBOX=dict(z0=-59.5, rows=12, tread=0.9, y0=0.3, y1=1.2),   # red field-level boxes in front of the south arc
    SBOX_ON=False,   # SF28: the red field-level boxes removed (user); True brings them back
    ROWS=54, Y0=1.5, RISE=0.33,
    SECTION_W=14.0, AISLE_W=1.2, PIECE=4.0,
    VOM_ROWS=(25, 30), VOM_W=3.0, VOM_AUTO=False,
    # SF8: tunnels (vomitories) where the 2001 aerial shows them, Cleveland trench style.
    # (x, z, f): plan position and depth fraction (0 = front row, 1 = back row).
    # SF9: moved down to the user's traced row line, ~46% up (sides, north) and 50% (south curve).
    TUNNELS=[(67.2, 74.5, 0.6), (-67.2, 74.5, 0.6), (68.1, 57.3, 0.6), (-68.1, 57.3, 0.6), (68.1, 42.3, 0.6), (-68.1, 42.3, 0.6), (68.1, 28.2, 0.6), (-68.1, 28.2, 0.6), (68.1, 13.7, 0.6), (-68.1, 13.7, 0.6), (68.1, -0.6, 0.6), (-68.1, -0.6, 0.6), (68.1, -14.9, 0.6), (-68.1, -14.9, 0.6), (67.8, -34.7, 0.6), (-67.8, -34.7, 0.6), (66.6, -50.8, 0.6), (-66.6, -50.8, 0.6), (63.5, -68.8, 0.6), (-63.5, -68.8, 0.6), (8, 97.9, 0.6), (-8, 97.9, 0.6), (23.5, 97.8, 0.6), (-23.5, 97.8, 0.6), (39.0, 97.7, 0.6), (-39.0, 97.7, 0.6), (56, 91.0, 0.6), (-56, 91.0, 0.6), (54.6, -88.4, 0.6), (-54.6, -88.4, 0.6), (40.3, -99.9, 0.6), (-40.3, -99.9, 0.6)] + [(-27.4, -104.6, 0.6), (-13.8, -106.6, 0.6), (-0.0, -107.1, 0.6), (13.8, -106.6, 0.6), (27.4, -104.6, 0.6)],   # SF19: sides from the satellite
    TUN_W=3.6, TUN_ROWS=7, TUN_WALL=0.25,
    # SF13 (2001 empty-stadium photo, unrolled through its solved camera): a walkway
    # right round the stands at rows 28-29; every tunnel opens onto it and runs up
    # 7 rows; an aisle runs through each tunnel, with evenly spaced aisles between.
    CROSS_K=28, CROSS_N=2, AISLE_MODE='tunnels',
    WALK_FLUSH=True,
    # SF32 (user's boxes): red (west) / gold (east) only in a block down each side,
    # bounded by aisles; everything else blue.  Below the walkway: from the aisle at
    # the z 57.3 tunnel to the one at the -50.8 tunnel; above: from the upper aisle
    # between the 74.5/57.3 tunnels to the one between the -50.8/-68.8 tunnels.
    SEAT_MODE='sections', SEC_LOW=(57.3, -50.8), SEC_UP=((74.5, 57.3), (-50.8, -68.8)),   # SF31: walkway floor level with the first row above it (user); a face drops to the rows below
    # SF14: below the walkway the north end-zone block (|x| < NB_X) has straight
    # aisles parallel to the sidelines, in line with the tunnels above; the south
    # curve's top rows stop at a dark walkway WALK_S m deep in front of the outer wall.
    NB_X=48.0, NB_AISLES=(-39.0, -23.5, -8.0, 8.0, 23.5, 39.0),
    # SF17: north block straight out to x = ±N_STRAIGHT; above the walkway its
    # aisles run straight between the tunnels (2001 photo): x 0, ±16, ±31.5, ±45
    N_STRAIGHT=39.0, N_CORNER_EASE=1.0, N_CORNER_Z=55.0,   # SF19: sides straight up to z 55 (satellite), corners fan above
    # SF19 (satellite, side stands unrolled through the field-border homography):
    # the sides run straight down to z = SIDE_Z1 before fanning into the south curve
    SIDE_Z1=-40.0,
    UPPER_AISLES_BETWEEN=True,   # SF20: aisles above the walkway run midway between the tunnels
    STEEL_FRAME=False, VIDEO_BOARD=False,   # SF23: steel columns under the north stands and the NW video board removed (user)
    EXTERIOR_WALLS=False,   # SF29: outer facades below the rim and wall bases removed (inside-only, user)
    PAV_TOWERS=True,
    N_BACK_WALL=True, AD_W=7.0, AD_GAP=7.5,
    LUX_CURVE=True, LUX_D=6.0, LUX_H=3.6,   # SF38: luxury boxes round the top of the south curve (user, 1990s photo)   # SF34: low concrete wall behind the last row round the north end (user)   # SF33: the pavilions' towers below the deck back (user: they can show from inside)
    RAMPS=False,   # SF30: switchback ramps outside the north corners removed (user)
    FT_APRON_Z=55.0,   # SF22: north corner field tunnels open onto the field: corner seats cut on a diagonal down to z 55
    NU_X=51.0, NU_AISLES=(-45.0, -31.5, -16.0, 0.0, 16.0, 31.5, 45.0), WALK_S=None, WALK_Z=-30.0,   # SF15: south back walkway off (user); WALK_S=7.0 restores it
    # SF10: big field-access tunnels from the field wall up through the lower rows
    # (2001 empty-stadium photo): (x, z on the stand front, width m, rows).
    FIELD_TUNNELS=[(0.0, -76.7, 7.0, 11),       # south curve, centred on the apex (SF26, user; was x -4.1)
                   (39.0, -24.5, 5.5, 14),      # west side, south end (SF19: satellite)
                   (-39.0, -24.5, 5.5, 14),     # east side, south end
                   (41.5, 63.0, 5.5, 16),       # north end, west corner (SF21: 2001 photo, was x 29)
                   (-41.5, 63.0, 5.5, 16)],     # north end, east corner
    WALL_H=2.1,          # SF54 (user): pads up to ~2.1 m (was 1.4)
    PAD_T=0.15,          # SF46: field-wall pads stand 15 cm proud of the concrete riser
    PAD_W=1.6,           # SF46: one pad per 1.6 m (two per texture repeat)
    STADIUM_FIELD_INSIDE=False,  # SF43 (user): inside the wall only the game field (its own grass reaches past every wall);
                                 # the stadium field is only what lies beyond the wall
    GAME_FIELD=(26.21, 56.69),   # SF42: game field = field + 6 ft white border (half sizes, m); stadium field stops here
    SEAT_WELD='edge',      # SF39: seat pieces share end edges -> one strip per row; 'edge' also joins pan + back (game seat budget)
    SLOPE=True,            # Landmark-style sloped seating base (Cleveland WM40); False = real steps
    SEAT_N=65.0, SEAT_SW=(-60.0, -71.0), SEAT_SE=(-56.0, -56.0),   # colour boundaries (front, rim z)
    # colonnade
    COL_Z0=-20.5, COL_Z1=53.5, COL_N=16, COL_X=(93.5, 101.0), COL_R=0.8, COL_H=10.0,
    ENT_H=2.2, ATTIC_H=0.8, OUTER_X=105.0,
    PAV_Z=(-30.0, 63.0), PAV_HALF=7.0, PAV_X=98.0,
    # skyboxes (in front of the colonnades)
    BOX_FRONT=None, BOX_Z0=-23.0, BOX_Z1=56.0, BOX_ROWS=4, BOX_LEVELS=2,   # SF12: slim 2-level band tight to the colonnade; front = top of row ROWS-BOX_ROWS
    # north stands: part of the closed bowl (same 54 rows), straight front
    N_FRONT=63.0,
    # SF18: behind the new north stands the old north stands stay, empty: a concrete
    # stand sloping down towards the field from the Park District building front
    # (OLD_TOP above the ground at PD_Z[0]) to the ground just behind the new stands'
    # back (OLD_Z0).  It widens from ±OLD_X0 at the ground to ±OLD_X at the top; the
    # corner triangles outside its diagonals carry aluminium bleachers.
    OLD_Z0=121.5, OLD_TOP=None, OLD_X=86.0, OLD_X0=39.0,   # SF25: OLD_TOP None = flush with the bowl's rim (user; was 26 m)
    PORTAL_Z=173.0, PORTALS=9, PORTAL_DX=14.6, SIDE_PORTALS_X=68.0, SIDE_PORTALS_Z=(152.0, 141.0, 130.0, 119.0),
    # scoreboard
    SB_W=29.0, SB_H=15.0, SB_Z=124.0, SB_Y0=20.3,   # SF16: measured on the 2001 empty-stadium photo
    # Park District building
    PD_Z=(182.0, 196.0), PD_X=66.0, PD_H=21.0, PD_CORE=53.0, PD_BAYS=24,   # SF16: on the plaza, 21 m tall
    RIM_DECK=4.0, CURVE_FACADE=87.0,
    MAST_S=(0.0, 0.3, 0.65),    # SF49: 6 south masts (3 a side), half-arc fractions from the pavilion end
    MAST_BACK=1.0,              # SF49: 1 m behind the top row (was RIM_DECK - 0.6 = 3.4 m)
    N_POLES_X=(-51.0, 51.0),    # SF49: 2 north poles (was 4 at +-18 / +-38, z 150 on the old stands)
    N_POLE_BACK=2.0,
    N_POLE_SB_TOP=True,         # SF51: north pole heads end level with the scoreboard top (35.3 m)
    N_CORNER_MAST_Z=76.0,       # SF51: a mast on the rim at each north corner, just north of the pavilions            # SF49: 2 m behind the north rim, on the deck behind the back wall
)

COLORS = {
    'grass':       '#3f7a32',
    'field':       '#3b7d2c',
    'concrete':    '#c9c3b5',
    'steps':       '#b4aea1',
    'slope':       '#aaa498',
    'sign':        '#16244a',
    'terrace':     '#b5a68c',
    'terrace_top': '#c6b89d',
    'bleacher_dark': '#3a4558',
    'bleacher':    '#b9bec2',
    'adboard':     '#c8322b',
    'walk':        '#3d4247',
    'bare':        '#a9a396',
    'limestone':   '#e2dccd',
    'col_shaft':   '#e2dccd',
    'frieze':      '#d9d2c1',
    'roof_tile':   '#b0502c',     # SF72: terracotta like the user's photo
    'glass':       '#2f4a52',
    'lux_glass':   '#5a7480',
    'lux_ceil':    '#c9c3b5',      # SF88: skybox ceilings / carpets / partitions (game: merged into concrete / dark)
    'lux_floor':   '#26292b',
    'lux_part':    '#c9c3b5',
    'lux_room':    '#c8b48c',
    'dark':        '#26292b',
    'steel':       '#6f7a80',
    'pole':        '#c3c8cc',
    'sb_homeaway': '#1a1a16',
    'sb_clock':    '#1a1a16',       # SF60 (user photo): galvanised silver light poles and tower heads
    'seat_red':    '#9c3330',
    'seat_blue':   '#2c4a8c',
    'seat_yellow': '#e3a226',
    'wall':        '#1e3a70',      # SF54: Chicago (Bears) navy, lifted a little so it reads blue in the game (was SF46 teal)
    'lamps':       '#fff6d8',
    'tower_lamps': '#fff6d8',
    'scoreboard':  '#1b1c1e',
    'sb_case':     '#c9c3b5',
    'building':    '#d8d2c4',
}


class Model:
    def __init__(self):
        self.parts = {}
        self.uvs = {}
        self._wuv = {}

    def quad_uv(self, name, pts4, uv4):
        """Quad with texture coordinates (used for the striped seating slope)."""
        self.quad(name, *pts4)
        self.uvs.setdefault(name, []).extend(uv4)

    def _p(self, name):
        if name not in self.parts:
            self.parts[name] = ([], [])
        return self.parts[name]

    def quad(self, name, a, b, c, d):
        """a,b,c,d counter-clockwise seen from the front; drawn double-sided
        in the viewer, so winding only matters for the game export."""
        v, i = self._p(name)
        n = len(v)
        v.extend([a, b, c, d])
        i.extend([n, n + 1, n + 2, n, n + 2, n + 3])

    def poly_uv(self, name, verts, uvs):
        """Convex polygon (fan) with texture coordinates."""
        for k in range(1, len(verts) - 1):
            self.tri(name, verts[0], verts[k], verts[k + 1])
            self.uvs.setdefault(name, []).extend([uvs[0], uvs[k], uvs[k + 1]])

    def tri(self, name, a, b, c):
        v, i = self._p(name)
        n = len(v)
        v.extend([a, b, c])
        i.extend([n, n + 1, n + 2])

    def box(self, name, x0, x1, y0, y1, z0, z1, faces='all'):
        c = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1),
             (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]
        F = {'bottom': (0, 1, 2, 3), 'top': (4, 7, 6, 5), 'zneg': (0, 4, 5, 1),
             'xpos': (1, 5, 6, 2), 'zpos': (2, 6, 7, 3), 'xneg': (3, 7, 4, 0)}
        for k, f in F.items():
            if faces == 'all' or k in faces:
                self.quad(name, *[c[j] for j in f])

    def obox(self, name, centre, ax, az, hx, hz, y0, y1, faces='all'):
        """Oriented box: centre (x,z), unit axes ax, az in plan, half sizes."""
        cx, cz = centre
        def pt(sx, sz, y):
            return (cx + ax[0] * sx * hx + az[0] * sz * hz, y,
                    cz + ax[1] * sx * hx + az[1] * sz * hz)
        c = [pt(-1, -1, y0), pt(1, -1, y0), pt(1, 1, y0), pt(-1, 1, y0),
             pt(-1, -1, y1), pt(1, -1, y1), pt(1, 1, y1), pt(-1, 1, y1)]
        for f in [(4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0), (0, 1, 2, 3)]:
            self.quad(name, *[c[j] for j in f])

    def tower_head(self, rp, d, y0, lamps_w=4.8, rows=3, cell=0.6, tilt=0.35):
        """SF48 (user photo): light-tower head -- rows of round floodlights (one 'tower_lamps' quad, 2 lamps per
        0.5 u ... see tower_lamp_texture.py (sfgame): 4 lamps per u, 2 rows per v) on steel crossbars, a catwalk with a railing
        below.  rp = pole (x, z), d = unit plan direction towards the field, y0 = bottom of the lamp rows.
        Thin parts are single strips facing the field (the game sees them from the field side)."""
        rp = np.asarray(rp, float); d = np.asarray(d, float); d = d / np.linalg.norm(d)
        ax = np.array([d[1], -d[0]])
        hw = lamps_w / 2; H = rows * cell
        def P(o_lat, o_fwd, y):
            q = rp + ax * o_lat + d * o_fwd
            return (q[0], y, q[1])
        f0 = 0.45                                           # lamp plane in front of the pole, top tilted forward
        fwd = lambda y: f0 + tilt * (y - y0) / H
        n_l = lamps_w / cell                                # lamps per row
        self.quad_uv('tower_lamps', [P(-hw, fwd(y0), y0), P(hw, fwd(y0), y0), P(hw, fwd(y0 + H), y0 + H), P(-hw, fwd(y0 + H), y0 + H)],
                     [(0, rows / 2), (n_l / 4, rows / 2), (n_l / 4, 0), (0, 0)])
        for j in range(rows):                               # crossbars under each row, just behind the lamps
            yb = y0 + j * cell
            fb = fwd(yb) - 0.06
            self.quad('pole', P(-hw - 0.1, fb, yb - 0.02), P(hw + 0.1, fb, yb - 0.02), P(hw + 0.1, fb, yb + 0.09), P(-hw - 0.1, fb, yb + 0.09))
        yc = y0 - 1.2                                       # catwalk: railing top just under the lamp rows
        self.quad('pole', P(-hw - 0.2, -0.3, yc), P(hw + 0.2, -0.3, yc), P(hw + 0.2, 1.05, yc), P(-hw - 0.2, 1.05, yc))
        self.quad('pole', P(-hw - 0.2, 1.05, yc - 0.18), P(hw + 0.2, 1.05, yc - 0.18), P(hw + 0.2, 1.05, yc), P(-hw - 0.2, 1.05, yc))
        self.quad('pole', P(-hw - 0.2, 1.05, yc + 0.95), P(hw + 0.2, 1.05, yc + 0.95), P(hw + 0.2, 1.05, yc + 1.02), P(-hw - 0.2, 1.05, yc + 1.02))
        for ol in (-hw - 0.17, -hw / 3, hw / 3, hw + 0.17):
            self.quad('pole', P(ol - 0.03, 1.05, yc), P(ol + 0.03, 1.05, yc), P(ol + 0.03, 1.05, yc + 0.95), P(ol - 0.03, 1.05, yc + 0.95))
        return y0 + H

    def cylinder_uv(self, name, x, z, r0, r1, y0, y1, n=10, u_round=2.0, v_len=2.0):
        """SF63: column shaft with UVs: u = u_round per turn (fluted texture: 10 flutes per u), v = metres / v_len."""
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            u0, u1 = u_round * k / n, u_round * (k + 1) / n
            self.quad_uv(name, [(x + r0 * math.cos(a0), y0, z + r0 * math.sin(a0)),
                                (x + r0 * math.cos(a1), y0, z + r0 * math.sin(a1)),
                                (x + r1 * math.cos(a1), y1, z + r1 * math.sin(a1)),
                                (x + r1 * math.cos(a0), y1, z + r1 * math.sin(a0))],
                         [(u0, -y0 / v_len), (u1, -y0 / v_len), (u1, -y1 / v_len), (u0, -y1 / v_len)])

    def cylinder(self, name, x, z, r0, r1, y0, y1, n=10):
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            self.quad(name, (x + r0 * math.cos(a0), y0, z + r0 * math.sin(a0)),
                      (x + r0 * math.cos(a1), y0, z + r0 * math.sin(a1)),
                      (x + r1 * math.cos(a1), y1, z + r1 * math.sin(a1)),
                      (x + r1 * math.cos(a0), y1, z + r1 * math.sin(a0)))

    weld_facing = True
    weld = ()      # SF39: part names whose shared corners are joined (seat rows)

    def arrays(self):
        out = {}
        for k, (v, i) in self.parts.items():
            if v:
                V, I = np.asarray(v, np.float32), np.asarray(i, np.uint32)
                if k in self.weld:
                    if k in self.uvs and len(self.uvs[k]) == len(v):
                        V, I, U = weld_verts(V, I, self.weld_facing, np.asarray(self.uvs[k], np.float32))
                        self._wuv[k] = U.astype(np.float32)
                    else:
                        V, I = weld_verts(V, I, self.weld_facing)
                out[k] = (V, I)
        return out

    def uv_arrays(self):
        if not self._wuv:
            self.arrays()
        out = {k: np.asarray(u, np.float32) for k, u in self.uvs.items()
               if k in self.parts and len(u) == len(self.parts[k][0]) and k not in self._wuv}
        out.update(self._wuv)
        return out


def weld_verts(V, I, by_facing=True, UV=None):
    """SF39: join vertices that sit at the same spot (to the mm) on faces facing the
    same way (flat pan vs upright back).  Neighbouring seat pieces then share their
    end edge, so a seat row becomes one continuous strip instead of separate quads."""
    T = I.reshape(-1, 3)
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    flat = np.zeros(len(V), np.int64)
    if by_facing:
      flat[T.ravel()] = np.repeat((np.abs(n[:, 1]) > 0.7 * np.linalg.norm(n, axis=1)).astype(np.int64), 3)
    cols = [np.round(V * 1000).astype(np.int64), flat[:, None]]
    if UV is not None:                      # SF44: vertices only merge where their texture coordinates match too
        cols.append(np.round(np.asarray(UV) * 1000).astype(np.int64))
    key = np.concatenate(cols, 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    order = np.argsort(first)               # keep the original vertex order
    rank = np.empty_like(order); rank[order] = np.arange(len(order))
    if UV is not None:
        return V[first[order]], rank[inv[I]].astype(np.uint32), np.asarray(UV)[first[order]]
    return V[first[order]], rank[inv[I]].astype(np.uint32)


def _clip_hp(poly, nx, nz, d):
    """Part of a convex polygon (list of xyz arrays) with nx*x + nz*z <= d."""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        fa, fb = nx * a[0] + nz * a[2] - d, nx * b[0] + nz * b[2] - d
        if fa <= 0:
            out.append(a)
        if (fa < 0 < fb) or (fb < 0 < fa):
            out.append(a + (b - a) * (fa / (fa - fb)))
    return out


def outside_rect(poly, half):
    """Convex pieces of a convex polygon lying outside the centred rectangle |x| < hx, |z| < hz."""
    hx, hz = half
    out = []
    for reg in ([(1, 0, -hx)], [(-1, 0, -hx)], [(-1, 0, hx), (1, 0, hx), (0, -1, -hz)], [(-1, 0, hx), (1, 0, hx), (0, 1, -hz)]):
        q = poly
        for nx, nz, d in reg:
            q = _clip_hp(q, nx, nz, d)
            if len(q) < 3:
                break
        if len(q) >= 3:
            out.append(q)
    return out


# ---------------------------------------------------------------- bowl plan
def _se(th, n):
    c, sn = math.cos(th), math.sin(th)
    return math.copysign(abs(c) ** (2 / n), c), math.copysign(abs(sn) ** (2 / n), sn)


def rim_curve(th, p):
    """South rim (superellipse) from the end of the west side (th=0) to the apex."""
    c, sn = _se(th, p['RIM_N'])
    return np.array([p['RIM_X'] * c, p['RIM_CZ'] - p['RIM_B'] * sn])


def rim_north(th, p):
    """North rim (superellipse) from the end of the west side (th=0) to the apex."""
    c, sn = _se(th, p['RIM_NN'])
    return np.array([p['RIM_X'] * c, p['RIM_NCZ'] + p['RIM_NB'] * sn])


def front_on_ray(d, p, cz=None):
    """Intersect the ray from (0, RIM_CZ) with direction d (west half, d.x>=0)
    with the stand front: side wall x = FRONT_X down to S_FRONT_CZ, then the
    south half-ellipse (semi-axes FRONT_X, S_FRONT_B) round to the axis."""
    fx, ec, eb = p['FRONT_X'], p['S_FRONT_CZ'], p['S_FRONT_B']
    cz = p['RIM_CZ'] if cz is None else cz
    if d[0] > 1e-9:
        t = fx / d[0]
        if cz + t * d[1] >= ec:
            return np.array([fx, cz + t * d[1]])
    # (t dx / fx)^2 + ((cz - ec + t dz) / eb)^2 = 1 : far root
    A = (d[0] / fx) ** 2 + (d[1] / eb) ** 2
    B = 2 * (cz - ec) * d[1] / eb ** 2
    C = ((cz - ec) / eb) ** 2 - 1
    t = (-B + math.sqrt(max(B * B - 4 * A * C, 0))) / (2 * A)
    return np.array([t * d[0], cz + t * d[1]])


def north_front_on_ray(d, p):
    """Ray from (0, N_RAY_Z) to the north front: side wall up to N_FRONT, then
    the straight north front."""
    c0, fx, nf = p['N_RAY_Z'], p['FRONT_X'], p['N_FRONT']
    if d[0] > 1e-9:
        t = fx / d[0]
        if c0 + t * d[1] <= nf:
            return np.array([fx, c0 + t * d[1]])
    t = (nf - c0) / d[1]
    return np.array([t * d[0], nf])


def dense_half(p):
    """Matched (front, rim) pairs for the west half (+x), from the north
    centre line round to the south apex.  Returns F, R and forced breaks."""
    F, R, forced = [], [], []
    nf, fx, rx = p['N_FRONT'], p['FRONT_X'], p['RIM_X']
    # A: north end, apex -> west
    ns = p.get('N_STRAIGHT')
    if ns:
        # SF17: the end-zone block runs straight (front and rim at the same x, so
        # rows, aisles and tunnels run parallel to the sidelines) out to x = N_STRAIGHT;
        # beyond it the corner fans: the front's short run down the side wall
        # (N_FRONT -> RIM_NCZ) is matched to the rim's arc by length.
        def rz(x):
            q = min(x / rx, 1.0) ** p['RIM_NN']
            return p['RIM_NCZ'] + p['RIM_NB'] * (1 - q) ** (1 / p['RIM_NN'])
        for x in np.linspace(0, ns, 120, endpoint=False):
            F.append((x, nf)); R.append((x, rz(x)))
        forced.append(len(F))
        ths = np.linspace(math.pi / 2, 0, 4000)
        rpts = np.array([rim_north(t, p) for t in ths])
        ncz = p.get('N_CORNER_Z', p['RIM_NCZ'])
        rpts = rpts[(rpts[:, 0] >= ns) & (rpts[:, 1] >= ncz)]
        rpts = np.vstack([[ns, rz(ns)], rpts, [rx, ncz]])
        al = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(rpts, axis=0), axis=1))])
        for u in np.linspace(0, 1, 300, endpoint=False):
            r_ = np.array([np.interp(u * al[-1], al, rpts[:, 0]), np.interp(u * al[-1], al, rpts[:, 1])])
            w = u ** p.get('N_CORNER_EASE', 1.0)
            F.append((fx, nf - (nf - ncz) * w)); R.append(tuple(r_))
    else:
        # rows along rays from (0, N_RAY_Z)
        c0 = np.array([0.0, p['N_RAY_Z']])
        for th in np.linspace(math.pi / 2, 0, 400, endpoint=False):
            rp = rim_north(th, p)
            d = rp - c0; d /= np.linalg.norm(d)
            F.append(tuple(north_front_on_ray(d, p))); R.append(tuple(rp))
    forced.append(len(F))
    sz = p.get('SIDE_Z1')
    if sz is not None and sz < p['RIM_CZ']:
        # SF19: the sides stay straight (rows and aisles square to the sideline) down
        # to z = SIDE_Z1, as in the satellite view; the rim there follows its curve.
        ths = np.linspace(0, math.pi / 2, 6000)
        rc = np.array([rim_curve(t, p) for t in ths])
        def rim_x_at(z):
            if z >= p['RIM_CZ']:
                return rx
            k = np.searchsorted(-rc[:, 1], -z)
            k = min(max(k, 1), len(rc) - 1)
            a_, b_ = rc[k - 1], rc[k]
            t_ = (z - a_[1]) / (b_[1] - a_[1]) if b_[1] != a_[1] else 0
            return a_[0] + (b_[0] - a_[0]) * t_
        for z in np.linspace(p.get('N_CORNER_Z', p['RIM_NCZ']) if ns else p['RIM_NCZ'], sz, 300, endpoint=False):
            F.append((fx, z)); R.append((rim_x_at(z), z))
        forced.append(len(F))
        c1 = np.array([0.0, sz])
        rs = rc[rc[:, 1] <= sz]
        rs = np.vstack([[rim_x_at(sz), sz], rs])
        for rp in rs[::max(1, len(rs) // 500)]:
            d = rp - c1; d /= np.linalg.norm(d)
            F.append(tuple(front_on_ray(d, p, sz))); R.append(tuple(rp))
        if tuple(R[-1]) != tuple(rc[-1]):
            d = rc[-1] - c1; d /= np.linalg.norm(d)
            F.append(tuple(front_on_ray(d, p, sz))); R.append(tuple(rc[-1]))
        return np.array(F), np.array(R), forced
    # C: west side
    for z in np.linspace(p['RIM_NCZ'], p['RIM_CZ'], 200, endpoint=False):
        F.append((fx, z)); R.append((rx, z))
    forced.append(len(F))
    # D: south curve, front found along the ray towards each rim point
    for th in np.linspace(0, math.pi / 2, 500):
        rp = rim_curve(th, p)
        d = rp - np.array([0, p['RIM_CZ']]); d /= np.linalg.norm(d)
        F.append(tuple(front_on_ray(d, p))); R.append(tuple(rp))
    return np.array(F), np.array(R), forced


def half_samples(p):
    F, R, forced = dense_half(p)
    M = (F + R) / 2
    S = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(M, axis=0), axis=1))])
    total = S[-1]
    # sections measured from the apex (aisle centred on the axis)
    marks = [(0.0, p['AISLE_W'] / 2, False)]
    pos = p['AISLE_W'] / 2
    if p.get('AISLE_MODE') == 'tunnels':
        marks = [(0.0, total, True)]; pos = total
    while pos < total - 1e-6:
        e = min(pos + p['SECTION_W'], total); marks.append((pos, e, True)); pos = e
        if pos < total - 1e-6:
            e = min(pos + p['AISLE_W'], total); marks.append((pos, e, False)); pos = e
    svals = {round(total, 6), 0.0}
    vom_iv = []
    sec_no = 0
    for a, b, st in marks:
        n = max(1, int(math.ceil((b - a) / p['PIECE'])))
        for k in range(n + 1):
            svals.add(round(total - (a + (b - a) * k / n), 6))
        if st:
            if p.get('VOM_AUTO') and sec_no % 2 == 1 and b - a > p['VOM_W'] + 2:
                c = (a + b) / 2
                lo, hi = total - (c + p['VOM_W'] / 2), total - (c - p['VOM_W'] / 2)
                svals.add(round(lo, 6)); svals.add(round(hi, 6))
                vom_iv.append((lo, hi))
            sec_no += 1
    for j in forced:
        svals.add(round(float(S[j]), 6))
    svals = sorted(svals)
    def flag(sm):
        d = total - sm
        for a, b, st in marks:
            if a - 1e-9 <= d <= b + 1e-9:
                if not st:
                    return 0
                for lo, hi in vom_iv:
                    if lo - 1e-6 <= sm <= hi + 1e-6:
                        return 2
                return 1
        return 1
    pts, flags = [], []
    for k, sv in enumerate(svals):
        f = np.array([np.interp(sv, S, F[:, 0]), np.interp(sv, S, F[:, 1])])
        r = np.array([np.interp(sv, S, R[:, 0]), np.interp(sv, S, R[:, 1])])
        pts.append((f, r))
        if k + 1 < len(svals):
            flags.append(flag((sv + svals[k + 1]) / 2))
    # merge pieces on straight runs (same flag, front and rim both collinear)
    forced_s = {round(float(S[j]), 6) for j in forced}
    keep = [0]
    for k in range(1, len(pts) - 1):
        pf, pr = pts[keep[-1]], pts[k + 1]
        def col(a, b, c):
            u, v = b - a, c - a
            return abs(u[0] * v[1] - u[1] * v[0]) < 1e-4 * (np.linalg.norm(v) + 1e-9) ** 2 + 1e-9
        same = flags[k - 1] == flags[k]
        if same and svals[k] not in forced_s and col(pf[0], pts[k][0], pr[0]) and col(pf[1], pts[k][1], pr[1]):
            continue
        keep.append(k)
    keep.append(len(pts) - 1)
    pts2 = [pts[k] for k in keep]
    flags2 = [flags[keep[j]] for j in range(len(keep) - 1)]
    return pts2, flags2


def full_loop(p):
    """Closed bowl from the south apex round the west side, the north stands
    and back down the east side (mirror, +x -> -x) to the apex."""
    west, wf = half_samples(p)            # north centre -> apex
    w_rev = list(reversed(west))          # apex -> north centre
    f_rev = list(reversed(wf))
    east = [(np.array([-f[0], f[1]]), np.array([-r[0], r[1]])) for f, r in west[1:]]
    pts = w_rev + east                    # apex -> north centre -> apex
    flags = f_rev + wf
    pts, flags = insert_tunnels(pts, flags, p)
    return pts, flags


TUN = {}        # piece index -> (k0, k1, tunnel id), filled by insert_tunnels
TUN_SPANS = []  # (first piece, last piece + 1, k0, k1)
TUN_GEO = []      # SF20: (edge piece A, edge piece B, k0, k1, field, floor_f) per tunnel, seam-safe


def insert_tunnels(pts, flags, p):
    """Split the loop so every tunnel gets its own pieces (TUN_W wide on the row
    line at the tunnel's depth) and record which rows each tunnel cuts."""
    TUN.clear(); TUN_SPANS.clear(); TUN_GEO.clear()
    rows = p['ROWS']
    cuts = []                     # (segment j, u, tunnel id, side)
    F = np.array([a for a, _ in pts]); R = np.array([b for _, b in pts])
    allt = [(tx, tz, tf, p['TUN_W'], p['TUN_ROWS'], False) for tx, tz, tf in p['TUNNELS']]
    for tid, (tx, tz, tf, tw, tr, fld) in enumerate(allt):
        L = F + (R - F) * tf
        d = L[1:] - L[:-1]; w = np.array([tx, tz]) - L[:-1]
        u = np.clip((w * d).sum(1) / ((d * d).sum(1) + 1e-12), 0, 1)
        dist = np.linalg.norm(L[:-1] + d * u[:, None] - np.array([tx, tz]), axis=1)
        j = int(np.argmin(dist)); seg = np.linalg.norm(d, axis=1)
        sc = np.concatenate([[0], np.cumsum(seg)])
        s_t = sc[j] + u[j] * seg[j]
        ends = [(0, s_t - tw / 2), (1, s_t + tw / 2)]
        # SF20: a tunnel on the loop's seam (the south apex) wraps round it
        if s_t - tw / 2 < 0:
            ends.append((2, s_t - tw / 2 + sc[-1]))
        if s_t + tw / 2 > sc[-1]:
            ends.append((3, s_t + tw / 2 - sc[-1]))
        for side, s_e in ends:
            jj = int(np.clip(np.searchsorted(sc, s_e) - 1, 0, len(seg) - 1))
            uu = (s_e - sc[jj]) / max(seg[jj], 1e-9)
            cuts.append((jj, float(np.clip(uu, 0, 1)), tid, side))
    cuts.sort(key=lambda c: (c[0], c[1]))
    new_pts, new_flags, marks = [], [], {}
    ci = 0
    for j in range(len(pts) - 1):
        new_pts.append(pts[j])
        while ci < len(cuts) and cuts[ci][0] == j:
            _, u, tid, side = cuts[ci]
            if 1e-6 < u < 1 - 1e-6:
                new_flags.append(flags[j])
                new_pts.append((pts[j][0] + (pts[j + 1][0] - pts[j][0]) * u, pts[j][1] + (pts[j + 1][1] - pts[j][1]) * u))
                marks[(tid, side)] = len(new_pts) - 1
            else:
                marks[(tid, side)] = len(new_pts) - 1 if u <= 1e-6 else len(new_pts)
            ci += 1
        new_flags.append(flags[j])
    new_pts.append(pts[-1])
    for tid, (tx, tz, tf, tw, tr, fld) in enumerate(allt):
        a, b = marks[(tid, 0)], marks[(tid, 1)]
        floor_f = None
        if fld:
            k0, k1 = 0, tr - 1
        elif p.get('CROSS_K') is not None:
            k0 = p['CROSS_K'] + p['CROSS_N']; k1 = k0 + tr - 1
            floor_f = (k0 if p.get('WALK_FLUSH') else p['CROSS_K']) / rows
        else:
            k0 = int(round(tf * rows - tr / 2)); k1 = k0 + tr - 1
        spans = [(a, b)]
        ga, gb = a, b
        if (tid, 2) in marks:
            spans.append((marks[(tid, 2)], len(new_pts) - 1)); ga = marks[(tid, 2)]
        if (tid, 3) in marks:
            spans.append((0, marks[(tid, 3)])); gb = marks[(tid, 3)]
        TUN_GEO.append((ga, gb, k0, k1, fld, floor_f))
        for a, b in spans:
            if b <= a:
                continue
            TUN_SPANS.append((a, b, k0, k1, fld, floor_f))
            for i in range(a, b):
                TUN.setdefault(i, []).append((k0, k1, tid, fld, floor_f))   # a piece may carry two tunnels at different depths
    return new_pts, new_flags


# ---------------------------------------------------------------- build
def seat_colour(xm, zm, p=P):
    """1990s colour scheme (south aerial and satellite plan): red down the west
    side, gold down the east side, blue round the north end and the south curve.
    The north boundary is straight across at SEAT_N; the south boundaries run
    from the stand front to the rim (z at the front, z at the rim)."""
    if zm > p['SEAT_N'] or (zm > p['N_FRONT'] - 0.5 and abs(xm) < p['FRONT_X']):
        return 'seat_blue'
    zf, zr = p['SEAT_SW'] if xm > 0 else p['SEAT_SE']
    t = min(max((abs(xm) - p['FRONT_X']) / (p['RIM_X'] - p['FRONT_X']), 0.0), 1.0)
    if zm < zf + (zr - zf) * t:
        return 'seat_blue'
    return 'seat_red' if xm > 0 else 'seat_yellow'


def build(p=P):
    m = Model()
    global SEAT_SPANS
    SEAT_PIECES = []     # SF83: seat pieces, emitted after all rows trimmed to whole seats
    SEAT_SPANS = []      # SF39: (piece, row, seat back a/b, pan front a/b, tread y, colour, deck) for the game crowd
    m.weld = ('grass', 'wall')      # SF42: the clipped stadium-field fan shares its vertices; SF46: so do the pads
    if p.get('SEAT_WELD'):
        m.weld = ('seat_red', 'seat_blue', 'seat_yellow', 'grass', 'wall')
        m.weld_facing = p['SEAT_WELD'] != 'edge'   # 'edge': pan and back also share their corner (3 vertices per seat profile)
    rows, y0, rise = p['ROWS'], p['Y0'], p['RISE']
    ytop = y0 + rows * rise          # tread height of the top step (rim deck)
    p['_YTOP'] = ytop
    pts, flags = full_loop(p)
    n = len(pts)
    vom_lo, vom_hi = p['VOM_ROWS']

    def lerp(a, b, t):
        return a + (b - a) * t

    def row_xz(i, f):
        fr, rm = pts[i]
        return lerp(fr, rm, f)

    def y_of(k):
        return y0 + k * rise

    def in_box_zone(x, z):
        return p['BOX_Z0'] - 1 < z < p['BOX_Z1'] + 1

    seat_count = 0.0
    kc = p.get('CROSS_K'); kn = p.get('CROSS_N', 0)
    KEND = {}
    # aisles: one through every seating tunnel, evenly spaced ones in the gaps
    AISLE_POS = ROWLEN = None
    if p.get('AISLE_MODE') == 'tunnels':
        Mid = np.array([(pts[j][0] + pts[j][1]) / 2 for j in range(n)])
        sm_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Mid, axis=0), axis=1))])
        tot = sm_[-1]
        # tunnel centres along the mid line; a tunnel split by the loop's seam
        # (south apex) shows up as two half spans: merge them back onto the seam
        tcs = sorted((sm_[a_] + sm_[b_]) / 2 for (a_, b_, k0_, k1_, fl_, ff_) in TUN_SPANS if not fl_)
        if len(tcs) > 1 and tcs[0] < p['TUN_W'] and tot - tcs[-1] < p['TUN_W']:
            tcs = [0.0] + tcs[1:-1]
        cs = sorted(set([0.0, tot] + tcs))
        al = []
        for s0, s1 in zip(cs[:-1], cs[1:]):
            al.append(s0)
            nn = int(round((s1 - s0) / p['SECTION_W']))
            for q in range(1, nn):
                al.append(s0 + (s1 - s0) * q / nn)
        al.append(tot)
        AIS = []
        for sv in al:
            j = int(np.clip(np.searchsorted(sm_, sv) - 1, 0, n - 2))
            AIS.append((j, (sv - sm_[j]) / max(sm_[j + 1] - sm_[j], 1e-9)))
        # SF20: above the walkway the aisles run between the tunnels (midway, user's
        # marked screenshot), from the walkway to the back row, so none runs into
        # the back of a tunnel; below the walkway they stay in line with the tunnels.
        AIS_UP = None
        if p.get('UPPER_AISLES_BETWEEN') and kc is not None:
            tc = list(tcs)
            up = []
            for t0, t1 in zip(tc, tc[1:] + [tc[0] + tot]):
                nn = max(1, int(round((t1 - t0) / p['SECTION_W'])))
                for q in range(nn):
                    up.append((t0 + (t1 - t0) * (q + 0.5) / nn) % tot)
            AIS_UP = []
            for sv in sorted(up):
                j = int(np.clip(np.searchsorted(sm_, sv) - 1, 0, n - 2))
                AIS_UP.append((j, (sv - sm_[j]) / max(sm_[j + 1] - sm_[j], 1e-9)))
        ROWLEN, AISLE_POS = [], []
        for k in range(rows):
            fk = (k + 0.82) / rows
            Q = np.array([row_xz(j, fk) for j in range(n)])
            Lk = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
            ROWLEN.append(Lk)
            use = AIS_UP if (AIS_UP is not None and k >= kc + kn) else AIS
            AISLE_POS.append([Lk[j] + u * (Lk[j + 1] - Lk[j]) for j, u in use])
        p['_AISLES'] = len(AIS)
        p['_AISLES_UP'] = len(AIS_UP) if AIS_UP is not None else 0
        # SF32: side-colour blocks bounded by aisles (user's boxes): below the
        # walkway from the aisle at tunnel z LO[0] to the one at LO[1]; above it
        # from the upper aisle between tunnels UP[0] to the one between UP[1]
        SEC = {}
        if p.get('SEAT_MODE') == 'sections':
            def tun_s(sx, z):
                best = min(range(len(p['TUNNELS'])), key=lambda t_: abs(p['TUNNELS'][t_][0] - sx * abs(p['TUNNELS'][t_][0])) * 99
                           + (0 if np.sign(p['TUNNELS'][t_][0]) == sx else 1e6) + abs(p['TUNNELS'][t_][1] - z))
                ga_, gb_ = TUN_GEO[best][0], TUN_GEO[best][1]
                return (sm_[ga_] + sm_[gb_]) / 2
            for sx in (1, -1):
                lo = sorted(tun_s(sx, z) for z in p['SEC_LOW'])
                up = sorted((tun_s(sx, za) + tun_s(sx, zb)) / 2 for za, zb in p['SEC_UP'])
                SEC[sx] = (tuple(lo), tuple(up))
        p['_SEC'] = SEC

    # ---------------- straight field tunnels (SF11): plan rectangles square to the
    # field wall; the slope, seats, front face and padded wall are clipped by them.
    def bilinear_inv(i, q):
        A, B, C_, D = pts[i][0], pts[i + 1][0], pts[i + 1][1], pts[i][1]
        t, f = 0.5, 0.5
        for _ in range(25):
            P_ = A * (1 - t) * (1 - f) + B * t * (1 - f) + C_ * t * f + D * (1 - t) * f
            dt = (B - A) * (1 - f) + (C_ - D) * f
            df = (D - A) * (1 - t) + (C_ - B) * t
            J = np.array([[dt[0], df[0]], [dt[1], df[1]]])
            try:
                st = np.linalg.solve(J, q - P_)
            except np.linalg.LinAlgError:
                return None
            t += st[0]; f += st[1]
            if abs(st).max() < 1e-6:
                break
        return (t, f) if -1e-3 <= t <= 1 + 1e-3 and -1e-3 <= f <= 1 + 1e-3 else None
    def frac_at(q):
        q = np.asarray(q, float)
        for i in range(n - 1):
            xs_ = [pts[i][0][0], pts[i + 1][0][0], pts[i][1][0], pts[i + 1][1][0]]
            zs_ = [pts[i][0][1], pts[i + 1][0][1], pts[i][1][1], pts[i + 1][1][1]]
            if min(xs_) - 0.5 <= q[0] <= max(xs_) + 0.5 and min(zs_) - 0.5 <= q[1] <= max(zs_) + 0.5:
                r_ = bilinear_inv(i, q)
                if r_ is not None:
                    return r_[1]
        return None
    def slope_y(q):
        f_ = frac_at(q)
        return y0 + ((0.0 if f_ is None else f_) * rows - 0.5) * rise
    FT = []
    for tx, tz, tw, tr in p.get('FIELD_TUNNELS', []):
        if abs(tx) >= p['FRONT_X'] - 0.01 and tz < p['N_FRONT'] - 0.01:
            d_ = np.array([math.copysign(1.0, tx), 0.0])
        elif tz > 0:
            d_ = np.array([0.0, 1.0])
        else:
            d_ = np.array([0.0, -1.0])
        nrm = np.array([-d_[1], d_[0]])
        c_ = np.array([tx, tz]) - d_ * 0.6           # start just on the field side of the wall
        L_ = 2.0
        while L_ < 40:
            f_ = frac_at(c_ + d_ * L_)
            if f_ is not None and f_ >= tr / rows:
                break
            L_ += 0.1
        corners = [c_ - nrm * tw / 2, c_ + nrm * tw / 2, c_ + nrm * tw / 2 + d_ * L_, c_ - nrm * tw / 2 + d_ * L_]
        FT.append(dict(c=c_, d=d_, n=nrm, w=tw, L=L_, rows=tr, poly=corners))
        # SF22: a north tunnel that reaches past the end of the north front (into the
        # corner seats) gets an apron: the corner seats in front of it are cut away on
        # a diagonal down to the side front, so its mouth opens onto the field
        if d_[1] > 0.5 and abs(tx) + tw / 2 > p['FRONT_X'] + 0.01 and p.get('FT_APRON_Z') is not None:
            sx = math.copysign(1.0, tx)
            xi_, xo_ = sx * (abs(tx) - tw / 2), sx * (abs(tx) + tw / 2)
            zf_, zs_ = c_[1], p['FT_APRON_Z']
            tri = [np.array([xi_, zs_]), np.array([xo_, zf_]), np.array([xi_, zf_])]
            if sx < 0:
                tri = tri[::-1]
            hp = []
            for k_ in range(3):
                A_, B_ = tri[k_], tri[(k_ + 1) % 3]
                e_ = B_ - A_; nv = np.array([e_[1], -e_[0]]); nv /= np.linalg.norm(nv)
                if np.dot(nv, tri[(k_ + 2) % 3] - A_) > 0:
                    nv = -nv
                hp.append((nv, float(np.dot(nv, A_))))
            FT.append(dict(apron=True, poly=tri, hp=hp, outer=np.array([xo_, zf_]),
                           foot=np.array([sx * p['FRONT_X'], zs_ + (zf_ - zs_) * (abs(xi_) - p['FRONT_X']) / (abs(xi_) - abs(xo_))]), w=tw))
    p['_FT'] = FT
    def ft_halfplanes(ft):
        # (normal, offset) with inside = dot(nv, q) <= off
        if 'hp' in ft:
            return ft['hp']
        c_, d_, nrm, w_, L_ = ft['c'], ft['d'], ft['n'], ft['w'], ft['L']
        return [(-d_, -np.dot(d_, c_)), (d_, np.dot(d_, c_) + L_),
                (nrm, np.dot(nrm, c_) + w_ / 2), (-nrm, -np.dot(nrm, c_) + w_ / 2)]
    def clip_half(poly, nv, off, keep_inside):
        out = []
        for k in range(len(poly)):
            A_, B_ = poly[k], poly[(k + 1) % len(poly)]
            da = np.dot(nv, A_[:2]) - off; db = np.dot(nv, B_[:2]) - off
            ina, inb = (da <= 0) == keep_inside, (db <= 0) == keep_inside
            if ina:
                out.append(A_)
            if ina != inb:
                tt = da / (da - db); out.append(A_ + (B_ - A_) * tt)
        return out
    def subtract_ft(poly):
        pieces = [poly]
        for ft in FT:
            nxt = []
            for pc in pieces:
                rem = pc
                for nv, off in ft_halfplanes(ft):
                    outp = clip_half(rem, nv, off, False)
                    if len(outp) >= 3:
                        nxt.append(outp)
                    rem = clip_half(rem, nv, off, True)
                    if len(rem) < 3:
                        break
            pieces = nxt
        return pieces
    def seg_outside(a2, b2):
        # parameter intervals of segment a2->b2 lying outside every field tunnel rectangle
        keep = [(0.0, 1.0)]
        for ft in FT:
            t0, t1 = 0.0, 1.0
            for nv, off in ft_halfplanes(ft):
                da = np.dot(nv, a2) - off; db = np.dot(nv, b2) - off
                if da > 0 and db > 0:
                    t0, t1 = 1.0, 0.0; break
                if da > 0 or db > 0:
                    tt = da / (da - db)
                    if da > 0: t0 = max(t0, tt)
                    else: t1 = min(t1, tt)
            if t1 <= t0:
                continue
            nk = []
            for k0_, k1_ in keep:
                if t1 <= k0_ or t0 >= k1_:
                    nk.append((k0_, k1_))
                else:
                    if t0 > k0_: nk.append((k0_, t0))
                    if t1 < k1_: nk.append((t1, k1_))
            keep = nk
        return [(a_, b_) for a_, b_ in keep if b_ - a_ > 1e-4]
    FT_BB = [(min(c[0] for c in ft['poly']), max(c[0] for c in ft['poly']), min(c[1] for c in ft['poly']), max(c[1] for c in ft['poly'])) for ft in FT]
    def near_ft(xz_list, margin=1.0):
        xs_ = [q[0] for q in xz_list]; zs_ = [q[1] for q in xz_list]
        return any(min(xs_) - margin <= b[1] and max(xs_) + margin >= b[0] and min(zs_) - margin <= b[3] and max(zs_) + margin >= b[2] for b in FT_BB)
    slope_u = [0.0]
    for i in range(n - 1):
        seated = flags[i] > 0
        vom = i in TUN
        tl_ = TUN.get(i, [])
        fld_t = any(t[3] for t in tl_)
        def in_tun(k):
            return any(t[0] <= k <= t[1] for t in tl_)
        sloped = p['SLOPE']          # seated sections and aisles alike (SF5)
        if sloped:
            # one sloped plane per piece through the tread mid-points (row k's
            # tread height sits at fraction (k + 0.5) / rows), aisles included,
            # as in the game's own stadiums.  Split at the skybox cut-off and around a vomitory.
            def ys(f):
                return y0 + (f * rows - 0.5) * rise
            top_xm, top_zm = (row_xz(i, 1.0) + row_xz(i + 1, 1.0)) / 2
            k_end = rows - p['BOX_ROWS'] if (abs(top_xm) > 75 and in_box_zone(top_xm, top_zm)) else rows
            back_walk = bool(p.get('WALK_S')) and max(pts[i][1][1], pts[i + 1][1][1]) < p['WALK_Z']
            if back_walk:
                rl_ = min(np.linalg.norm(pts[j][1] - pts[j][0]) for j in (i, i + 1))
                k_end = min(k_end, int(math.floor((1 - p['WALK_S'] / rl_) * rows)))
            KEND[i] = k_end
            excl = [(t[0], t[1]) for t in tl_]
            if kc is not None and kc + kn <= k_end:
                excl.append((kc, kc + kn - 1))
            spans, f_ = [], 0.0
            for e0, e1 in sorted(excl):
                spans.append((f_, min(e0 / rows, k_end / rows))); f_ = max(f_, (e1 + 1) / rows)
            spans.append((min(f_, k_end / rows), k_end / rows))
            spans = [(a_, b_) for a_, b_ in spans if b_ - a_ > 1e-6]
            if kc is not None and kc + kn <= k_end:
                # walkway: flat floor at the height of row kc, riser up to the slope behind
                fw0, fw1 = kc / rows, (kc + kn) / rows
                a0, b0, a1, b1 = row_xz(i, fw0), row_xz(i + 1, fw0), row_xz(i, fw1), row_xz(i + 1, fw1)
                if p.get('WALK_FLUSH'):
                    # SF31: floor level with the first row above (no step up to the
                    # seats behind); a front face drops to the lower section's last row
                    yw = ys(fw1)
                    m.quad('concrete', (a0[0], yw, a0[1]), (b0[0], yw, b0[1]), (b1[0], yw, b1[1]), (a1[0], yw, a1[1]))
                    m.quad('concrete', (a0[0], ys(fw0), a0[1]), (b0[0], ys(fw0), b0[1]), (b0[0], yw, b0[1]), (a0[0], yw, a0[1]))
                else:
                    yw = ys(fw0)
                    m.quad('concrete', (a0[0], yw, a0[1]), (b0[0], yw, b0[1]), (b1[0], yw, b1[1]), (a1[0], yw, a1[1]))
                    if not any(t[0] == kc + kn for t in tl_):
                        m.quad('concrete', (a1[0], yw, a1[1]), (b1[0], yw, b1[1]), (b1[0], ys(fw1), b1[1]), (a1[0], ys(fw1), a1[1]))
            la = np.linalg.norm(row_xz(i + 1, 0.5) - row_xz(i, 0.5))
            u0 = slope_u[0]; slope_u[0] += la / 30.0
            for fa_, fb_ in spans:
                if fb_ - fa_ < 1e-6:
                    continue
                for j in range(2):          # two bands per span keep long slopes tidy
                    g0 = fa_ + (fb_ - fa_) * j / 2; g1 = fa_ + (fb_ - fa_) * (j + 1) / 2
                    a0, b0, a1, b1 = row_xz(i, g0), row_xz(i + 1, g0), row_xz(i, g1), row_xz(i + 1, g1)
                    if FT and near_ft([a0, b0, a1, b1]):
                        nf_ = max(1, int(math.ceil((g1 - g0) * rows / 6)))
                        for fi in range(nf_):
                            h0 = g0 + (g1 - g0) * fi / nf_; h1 = g0 + (g1 - g0) * (fi + 1) / nf_
                            for ti in range(2):
                                t0_, t1_ = ti / 2, (ti + 1) / 2
                                cell = []
                                for tt_, hh in ((t0_, h0), (t1_, h0), (t1_, h1), (t0_, h1)):
                                    xz_ = row_xz(i, hh) + (row_xz(i + 1, hh) - row_xz(i, hh)) * tt_
                                    cell.append(np.array([xz_[0], xz_[1], ys(hh), u0 + la / 30 * tt_, hh * rows / 4]))
                                for pc in subtract_ft(cell):
                                    m.poly_uv('slope', [(q[0], q[2], q[1]) for q in pc], [(q[3], q[4]) for q in pc])
                        continue
                    m.quad_uv('slope', [(a0[0], ys(g0), a0[1]), (b0[0], ys(g0), b0[1]),
                                        (b1[0], ys(g1), b1[1]), (a1[0], ys(g1), a1[1])],
                              [(u0, g0 * rows / 4), (u0 + la / 30, g0 * rows / 4),
                               (u0 + la / 30, g1 * rows / 4), (u0, g1 * rows / 4)])
            # front face up to the start of the slope, back face up to the deck
            a, b = row_xz(i, 0.0), row_xz(i + 1, 0.0)
            for s0_, s1_ in seg_outside(a, b):
                aa, bb = a + (b - a) * s0_, a + (b - a) * s1_
                m.quad('concrete', (aa[0], 0, aa[1]), (bb[0], 0, bb[1]), (bb[0], ys(0), bb[1]), (aa[0], ys(0), aa[1]))
            fe = k_end / rows
            a, b = row_xz(i, fe), row_xz(i + 1, fe)
            if back_walk:
                # dark walkway from the top row to the outer wall, wall face up to the deck
                a1, b1 = row_xz(i, 1.0), row_xz(i + 1, 1.0)
                yw = ys(fe)
                m.quad('walk', (a[0], yw, a[1]), (b[0], yw, b[1]), (b1[0], yw, b1[1]), (a1[0], yw, a1[1]))
                m.quad('concrete', (a1[0], yw, a1[1]), (b1[0], yw, b1[1]), (b1[0], ytop, b1[1]), (a1[0], ytop, a1[1]))
                # hand rail along the top row
                m.quad('steel', (a[0], yw + 0.95, a[1]), (b[0], yw + 0.95, b[1]), (b[0], yw + 1.02, b[1]), (a[0], yw + 1.02, a[1]))
            if back_walk:
                pass
            else:
              m.quad('concrete', (a[0], ys(fe), a[1]), (b[0], ys(fe), b[1]),
                   (b[0], y_of(k_end - 1) + (rise if k_end == rows else 0), b[1]),
                   (a[0], y_of(k_end - 1) + (rise if k_end == rows else 0), a[1]))
            for t in tl_:
                # tunnel floor
                fa_, fb_ = t[0] / rows, (t[1] + 1) / rows
                a0, b0, a1, b1 = row_xz(i, fa_), row_xz(i + 1, fa_), row_xz(i, fb_), row_xz(i + 1, fb_)
                yl = 0.0 if t[3] else ys(t[4] if t[4] is not None else fa_)
                m.quad('concrete', (a0[0], yl, a0[1]), (b0[0], yl, b0[1]), (b1[0], yl, b1[1]), (a1[0], yl, a1[1]))
        for k in range(rows):
            f0, f1 = k / rows, (k + 1) / rows
            pa0, pb0 = row_xz(i, f0), row_xz(i + 1, f0)
            pa1, pb1 = row_xz(i, f1), row_xz(i + 1, f1)
            yk = y_of(k)
            yprev = 0.0 if k == 0 else y_of(k - 1)
            xm, zm = (pa0[0] + pb1[0]) / 2, (pa0[1] + pb1[1]) / 2
            boxed = abs(xm) > 75 and in_box_zone(xm, zm) and k >= rows - p['BOX_ROWS']
            if boxed:
                continue
            if not sloped:
                part = 'concrete' if k == 0 else 'steps'
                # riser
                m.quad(part, (pa0[0], yprev, pa0[1]), (pb0[0], yprev, pb0[1]),
                       (pb0[0], yk, pb0[1]), (pa0[0], yk, pa0[1]))
                # tread
                m.quad('steps', (pa0[0], yk, pa0[1]), (pb0[0], yk, pb0[1]),
                       (pb1[0], yk, pb1[1]), (pa1[0], yk, pa1[1]))
            if not seated:
                continue
            if vom and in_tun(k):
                continue
            if kc is not None and kc <= k < kc + kn:
                continue
            if k >= KEND.get(i, rows):
                continue
            # seat: pan + back near the back of the tread
            col = seat_colour(xm, zm)
            # SF17: below the walkway the north corners keep the side colour right up
            # to the straight end-zone block (2001 photo); blue starts above the walkway
            if (p.get('N_STRAIGHT') and kc is not None and k < kc and col == 'seat_blue' and zm > 0
                    and min(abs(pts[i][0][0]), abs(pts[i + 1][0][0])) >= p['FRONT_X'] - 0.01
                    and min(pts[i][0][1], pts[i + 1][0][1]) < p['N_FRONT'] - 0.01):
                col = 'seat_red' if xm > 0 else 'seat_yellow'
            def at(fa, dy, pa, pb, pc, pd):
                return None
            tb = 0.82  # back of seat at 82% of the tread depth
            sa0 = lerp(pa0, pa1, tb); sb0 = lerp(pb0, pb1, tb)
            fa0 = lerp(pa0, pa1, tb - 0.45); fb0 = lerp(pb0, pb1, tb - 0.45)
            ivs = seg_outside(sa0, sb0) if (FT and near_ft([pa0, pb0, pa1, pb1])) else [(0.0, 1.0)]
            mid_s = (sa0 + sb0) / 2
            nblock = kc is not None and k < kc and mid_s[1] > p['N_FRONT'] - 1 and abs(mid_s[0]) < p['NB_X']
            nublock = (p.get('NU_AISLES') is not None and kc is not None and k >= kc + kn
                       and mid_s[1] > p['N_FRONT'] + 20 and abs(mid_s[0]) < p['NU_X'])
            if nblock or nublock:
                for xa in (p['NB_AISLES'] if nblock else p['NU_AISLES']):
                    x0_, x1_ = sa0[0], sb0[0]
                    if abs(x1_ - x0_) < 1e-6:
                        continue
                    t0, t1 = sorted(((xa - p['AISLE_W'] / 2 - x0_) / (x1_ - x0_), (xa + p['AISLE_W'] / 2 - x0_) / (x1_ - x0_)))
                    nv_ = []
                    for c0, c1 in ivs:
                        if t1 <= c0 or t0 >= c1: nv_.append((c0, c1))
                        else:
                            if t0 > c0: nv_.append((c0, t0))
                            if t1 < c1: nv_.append((t1, c1))
                    ivs = nv_
            if AISLE_POS is not None and not (nblock or nublock):
                Lk = ROWLEN[k]; l0, l1 = Lk[i], Lk[i + 1]
                for pa_ in AISLE_POS[k]:
                    g0, g1 = pa_ - p['AISLE_W'] / 2, pa_ + p['AISLE_W'] / 2
                    if g1 <= l0 or g0 >= l1 or l1 - l0 < 1e-6:
                        continue
                    t0, t1 = (g0 - l0) / (l1 - l0), (g1 - l0) / (l1 - l0)
                    nv_ = []
                    for c0, c1 in ivs:
                        if t1 <= c0 or t0 >= c1: nv_.append((c0, c1))
                        else:
                            if t0 > c0: nv_.append((c0, t0))
                            if t1 < c1: nv_.append((t1, c1))
                    ivs = nv_
            if FT and near_ft([pa0, pb0, pa1, pb1]):
                fr_ = seg_outside(fa0, fb0)    # keep only what is outside on both lines
                ivs = [(max(a_, c_), min(b_, d_)) for a_, b_ in ivs for c_, d_ in fr_ if min(b_, d_) - max(a_, c_) > 1e-3]
            for s0_, s1_ in ivs:
                if SEC:
                    sc_ = sm_[i] + (sm_[i + 1] - sm_[i]) * (s0_ + s1_) / 2
                    sx_ = 1 if xm > 0 else -1
                    rng = SEC[sx_][0] if (kc is None or k < kc) else SEC[sx_][1]
                    col = ('seat_red' if sx_ > 0 else 'seat_yellow') if rng[0] <= sc_ <= rng[1] else 'seat_blue'
                sa = sa0 + (sb0 - sa0) * s0_; sb = sa0 + (sb0 - sa0) * s1_
                fa = fa0 + (fb0 - fa0) * s0_; fb = fa0 + (fb0 - fa0) * s1_
                SEAT_SPANS.append((i, k, sa, sb, fa, fb, yk, col, 0 if (kc is None or k < kc) else 1))
                span_ix_ = len(SEAT_SPANS) - 1
                # SF44: per-seat texture coordinates in the game's own seat layout (Metro / Landmark
                # seat texture): u = 2 per metre along the row (one 50 cm seat per repeat), back v 0 (top)
                # to 0.5 (bottom), pan v 0.5 (back edge) to 1 (front edge).  u comes from the arc length of
                # the row, so neighbouring pieces share their end vertices; it restarts at each run's
                # aisle edge, so it stays small within each run (the game stores uv as 16-bit floats).
                if ROWLEN is not None:
                    Lk = ROWLEN[k]; l0_, l1_ = Lk[i], Lk[i + 1]
                    la_ = l0_ + (l1_ - l0_) * s0_
                    ap_ = sorted(AISLE_POS[k]); j_ = bisect.bisect_right(ap_, la_ + 1e-6) - 1
                    off_ = 2.0 * (ap_[j_] + p['AISLE_W'] / 2) if j_ >= 0 else 0.0   # seats start at the aisle edge
                else:
                    l0_, l1_ = 0.0, float(np.linalg.norm(sb0 - sa0)); off_ = 0.0
                ua = 2.0 * (l0_ + (l1_ - l0_) * s0_) - off_; ub = 2.0 * (l0_ + (l1_ - l0_) * s1_) - off_
                # SF83: pieces are collected and emitted after all rows, trimmed to whole seats (see below)
                SEAT_PIECES.append(dict(k=k, yk=yk, col=col, sa=sa, sb=sb, fa=fa, fb=fb, ua=ua, ub=ub, span=span_ix_))

    # SF83 (user: "ensure the seats display so we don't have half or cut off seats"): every run of seats (pieces
    # joined end to end along a row) is trimmed to whole seats.  u counts seats (2 per metre) from the run's aisle
    # edge, so integer u is a seat edge: the run keeps [ceil(u0), floor(u1)], the partial seat at either end goes
    # (it stays bare step, like the aisle).  The crowd spans are trimmed the same way.
    from collections import defaultdict as _dd
    by_row_ = _dd(list)
    for q_ in SEAT_PIECES:
        by_row_[(q_['k'], round(float(q_['yk']), 4))].append(q_)
    keep_spans_ = {}
    trimmed_ = 0.0
    for _, lst_ in by_row_.items():
        nxt_ = {}
        for a_ in lst_:
            for b_ in lst_:
                if a_ is not b_ and np.linalg.norm(a_['sb'] - b_['sa']) < 2e-3 and abs(a_['ub'] - b_['ua']) < 2e-3:
                    nxt_[id(a_)] = b_
        has_prev_ = {id(b_) for b_ in nxt_.values()}
        for st_ in lst_:
            if id(st_) in has_prev_:
                continue
            run_ = [st_]
            while id(run_[-1]) in nxt_ and len(run_) < 10000:
                run_.append(nxt_[id(run_[-1])])
            U0, U1 = run_[0]['ua'], run_[-1]['ub']
            if U1 < U0:
                U0, U1 = U1, U0
            c0_, c1_ = math.ceil(U0 - 0.02), math.floor(U1 + 0.02)
            for q_ in run_:
                ua_, ub_ = q_['ua'], q_['ub']
                na_, nb_ = max(min(ua_, ub_), c0_), min(max(ua_, ub_), c1_)
                if nb_ - na_ < 1e-4:
                    trimmed_ += abs(ub_ - ua_); continue
                if ua_ > ub_:
                    na_, nb_ = nb_, na_
                t0_, t1_ = (na_ - ua_) / (ub_ - ua_), (nb_ - ua_) / (ub_ - ua_)
                trimmed_ += abs(ub_ - ua_) - abs(nb_ - na_)
                sa, sb = q_['sa'] + (q_['sb'] - q_['sa']) * t0_, q_['sa'] + (q_['sb'] - q_['sa']) * t1_
                fa, fb = q_['fa'] + (q_['fb'] - q_['fa']) * t0_, q_['fa'] + (q_['fb'] - q_['fa']) * t1_
                yk, col, ua, ub = q_['yk'], q_['col'], na_, nb_
                m.quad_uv(col, [(fa[0], yk + 0.42, fa[1]), (fb[0], yk + 0.42, fb[1]),
                                (sb[0], yk + 0.42, sb[1]), (sa[0], yk + 0.42, sa[1])],
                          [(ua, 1.0), (ub, 1.0), (ub, 0.5), (ua, 0.5)])
                m.quad_uv(col, [(sa[0], yk + 0.42, sa[1]), (sb[0], yk + 0.42, sb[1]),
                                (sb[0], yk + 0.92, sb[1]), (sa[0], yk + 0.92, sa[1])],
                          [(ua, 0.5), (ub, 0.5), (ub, 0.0), (ua, 0.0)])
                seat_count += np.linalg.norm(sb - sa) / 0.5
                o_ = SEAT_SPANS[q_['span']]
                keep_spans_[q_['span']] = (o_[0], o_[1], sa, sb, fa, fb) + tuple(o_[6:])
    SEAT_SPANS[:] = [keep_spans_[j_] for j_ in sorted(keep_spans_)]
    p['_SEAT_TRIM'] = trimmed_ / 2.0          # metres of partial seats removed

    # ---------------- tunnels: Cleveland/Landmark-style trench (WM28/WM31)
    # flat floor at the slope height of the first cut row; side walls whose tops
    # follow the rake +95 cm; a 25 cm back parapet with the dark mouth; rails with
    # posts on both walls and on the parapet.
    def ys_(f):
        return y0 + (f * rows - 0.5) * rise
    def beam(part, q0, q1, t=0.06):
        q0, q1 = np.asarray(q0, float), np.asarray(q1, float)
        d = q1 - q0; L = np.linalg.norm(d)
        if L < 1e-6:
            return
        d /= L
        sv = np.cross(d, [0, 1, 0]); sv = sv / (np.linalg.norm(sv) + 1e-9) if np.linalg.norm(sv) > 1e-6 else np.array([1.0, 0, 0])
        uv = np.cross(sv, d)
        c = [q0 + (sv * a_ + uv * b_) * t / 2 for a_, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        e = [q1 + (sv * a_ + uv * b_) * t / 2 for a_, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k in range(4):
            m.quad(part, tuple(c[k]), tuple(c[(k + 1) % 4]), tuple(e[(k + 1) % 4]), tuple(e[k]))
    def P3(xz, y):
        return (float(xz[0]), float(y), float(xz[1]))
    wt = p['TUN_WALL']
    for (ia, ib, k0, k1, fld, floor_f) in TUN_GEO:
        fa, fb = k0 / rows, (k1 + 1) / rows
        ylo = 0.0 if fld else ys_(floor_f if floor_f is not None else fa)
        top = lambda f: ys_(f) + 0.95
        eA = lambda f: row_xz(ia, f); eB = lambda f: row_xz(ib, f)
        def inward(edge, other, f):
            v = other(f) - edge(f); return v / (np.linalg.norm(v) + 1e-9)
        nfs = np.linspace(fa, fb, 4)
        for edge, other in ((eA, eB), (eB, eA)):
            o = [edge(f) for f in nfs]
            n_ = [edge(f) + inward(edge, other, f) * wt for f in nfs]
            for q in range(3):
                f0_, f1_ = nfs[q], nfs[q + 1]
                for line in (o, n_):
                    m.quad('concrete', P3(line[q], ylo), P3(line[q + 1], ylo), P3(line[q + 1], top(f1_)), P3(line[q], top(f0_)))
                m.quad('concrete', P3(o[q], top(f0_)), P3(o[q + 1], top(f1_)), P3(n_[q + 1], top(f1_)), P3(n_[q], top(f0_)))
            # front end of the wall
            m.quad('concrete', P3(o[0], ylo), P3(n_[0], ylo), P3(n_[0], top(fa)), P3(o[0], top(fa)))
            # rail + posts along the wall top
            mid = [(o[q] + n_[q]) / 2 for q in range(4)]
            beam('steel', P3(mid[0], top(fa) + 0.9), P3(mid[3], top(fb) + 0.9))
            for q in range(4):
                beam('steel', P3(mid[q], top(nfs[q])), P3(mid[q], top(nfs[q]) + 0.9), 0.05)
        # back parapet across the full width, 25 cm deep, with the dark mouth
        rad = row_xz(ia, fb + 0.02) - row_xz(ia, fb); rl = np.linalg.norm(rad) / 0.02
        fb2 = fb + wt / max(rl, 1e-6)
        A0, B0, A1, B1 = eA(fb), eB(fb), eA(fb2), eB(fb2)
        m.quad('concrete', P3(A0, ylo), P3(B0, ylo), P3(B0, top(fb)), P3(A0, top(fb)))
        m.quad('concrete', P3(A1, ys_(fb2)), P3(B1, ys_(fb2)), P3(B1, top(fb2)), P3(A1, top(fb2)))
        m.quad('concrete', P3(A0, top(fb)), P3(B0, top(fb)), P3(B1, top(fb2)), P3(A1, top(fb2)))
        ina, inb = inward(eA, eB, fb), inward(eB, eA, fb)
        back = -(rad / (np.linalg.norm(rad) + 1e-9)) * 0.03
        ma, mb = A0 + ina * (wt + 0.35) + back, B0 + inb * (wt + 0.35) + back
        m.quad('dark', P3(ma, ylo), P3(mb, ylo), P3(mb, ys_(fb) - 0.1), P3(ma, ys_(fb) - 0.1))
        if fld:
            # sign band over the mouth of a field tunnel (Landmark-style ad panel)
            sa_, sb2 = A0 + ina * wt + back * 1.5, B0 + inb * wt + back * 1.5
            m.quad('sign', P3(sa_, ys_(fb) - 0.05), P3(sb2, ys_(fb) - 0.05), P3(sb2, top(fb) - 0.08), P3(sa_, top(fb) - 0.08))
        pa_, pb_ = (A0 + A1) / 2 + ina * wt / 2, (B0 + B1) / 2 + inb * wt / 2
        beam('steel', P3(pa_, top(fb) + 0.9), P3(pb_, top(fb) + 0.9))
        for q in np.linspace(0, 1, 3):
            pq = pa_ + (pb_ - pa_) * q
            beam('steel', P3(pq, top(fb)), P3(pq, top(fb) + 0.9), 0.05)
    p['_TUNNELS'] = len(p['TUNNELS'])


    # SF46 (user): padded field wall.  Until SF45 the wall face lay exactly on the bowl's concrete front riser,
    # so the two z-fought in the game (the dithered dark band).  Now the pads stand PAD_T proud of the riser
    # towards the field, with a padded top, and carry UVs for the pad texture: u = 1 per 2 pads (PAD_W each)
    # along the stand front, restarting by whole multiples of 32 so it stays small (16-bit floats in the game);
    # v 0 at the top edge, 1 at the foot.  The top shares the face's top edge (same position and UV).
    PT, PW_, WH = p.get('PAD_T', 0.15), p.get('PAD_W', 1.6), p['WALL_H']
    F2 = [np.asarray(pts[i][0], float) for i in range(n)]
    seg_n = []
    for i in range(n - 1):
        d_ = F2[i + 1] - F2[i]; L_ = np.linalg.norm(d_)
        nn_ = np.array([d_[1], -d_[0]]) / max(L_, 1e-9)
        if nn_ @ (-(F2[i] + F2[i + 1]) / 2) < 0:
            nn_ = -nn_
        seg_n.append(nn_)
    closed = np.linalg.norm(F2[0] - F2[-1]) < 1e-3
    vn = []
    for i in range(n):
        ns_ = []
        if i > 0: ns_.append(seg_n[i - 1])
        if i < n - 1: ns_.append(seg_n[i])
        if closed and i in (0, n - 1): ns_ = [seg_n[0], seg_n[-1]]
        v_ = np.sum(ns_, 0); v_ /= max(np.linalg.norm(v_), 1e-9)
        vn.append(v_ / max(v_ @ ns_[0], 0.5))          # mitre: keep the pad PAD_T thick on both sides of a joint
    cum = [0.0]
    for i in range(n - 1):
        cum.append(cum[-1] + float(np.linalg.norm(F2[i + 1] - F2[i])))
    for i in range(n - 1):
        a0w, b0w = F2[i], F2[i + 1]
        for s0_, s1_ in seg_outside(a0w, b0w):
            a, b = a0w + (b0w - a0w) * s0_, a0w + (b0w - a0w) * s1_
            na_, nb_ = vn[i] + (vn[i + 1] - vn[i]) * s0_, vn[i] + (vn[i + 1] - vn[i]) * s1_
            fa_, fb_ = a + na_ * PT, b + nb_ * PT
            ua = (cum[i] + (cum[i + 1] - cum[i]) * s0_) / (2 * PW_); ub = (cum[i] + (cum[i + 1] - cum[i]) * s1_) / (2 * PW_)
            off_ = 32.0 * math.floor(ua / 32.0); ua -= off_; ub -= off_
            m.quad_uv('wall', [(fa_[0], 0, fa_[1]), (fb_[0], 0, fb_[1]), (fb_[0], WH, fb_[1]), (fa_[0], WH, fa_[1])],
                      [(ua, 1), (ub, 1), (ub, 0), (ua, 0)])
            m.quad_uv('wall', [(fa_[0], WH, fa_[1]), (fb_[0], WH, fb_[1]), (b[0], WH, b[1]), (a[0], WH, a[1])],
                      [(ua, 0), (ub, 0), (ub, 0.012), (ua, 0.012)])
            # SF54: the pads now stand taller than the seating slope's front edge, so close their back
            # (from the top's back edge down to the slope), facing the stands
            yb_ = p['Y0'] - 0.5 * p['RISE']
            if WH > yb_ + 0.05:
                m.quad_uv('wall', [(b[0], WH, b[1]), (a[0], WH, a[1]), (a[0], yb_, a[1]), (b[0], yb_, b[1])],
                          [(ub, 0.012), (ua, 0.012), (ua, 0.03), (ub, 0.03)])
            # end caps where a field tunnel cuts the run (the pad's side, PAD_T deep)
            if s0_ > 1e-6:
                m.quad_uv('wall', [(a[0], 0, a[1]), (fa_[0], 0, fa_[1]), (fa_[0], WH, fa_[1]), (a[0], WH, a[1])],
                          [(ua - 0.03, 1), (ua, 1), (ua, 0), (ua - 0.03, 0)])
            if s1_ < 1 - 1e-6:
                m.quad_uv('wall', [(fb_[0], 0, fb_[1]), (b[0], 0, b[1]), (b[0], WH, b[1]), (fb_[0], WH, fb_[1])],
                          [(ub, 1), (ub + 0.03, 1), (ub + 0.03, 0), (ub, 0)])

    # straight field tunnels: floor, walls square to the field wall with tops
    # following the seating slope, rails, back parapet, dark mouth and sign band
    def ty(q):
        return max(slope_y(q), y0 - 0.5 * rise) + 0.95
    for ft in FT:
        if not ft.get('apron'):
            continue
        # apron: floor, and the cut face of the corner seats on the diagonal from the
        # tunnel's outer wall down to the side front, with a rail along its top
        m.tri('concrete', *[P3(q, 0.012) for q in ft['poly']])
        A_, B_ = ft['outer'], ft['foot']
        nseg = 6
        qs = [A_ + (B_ - A_) * t_ for t_ in np.linspace(0, 1, nseg + 1)]
        inn = np.array([B_[1] - A_[1], A_[0] - B_[0]]); inn /= np.linalg.norm(inn)
        if np.dot(inn, np.array([math.copysign(1.0, A_[0]), 0.0])) < 0:
            inn = -inn                       # point away from the cut, into the seats
        for q in range(nseg):
            a_, b_ = qs[q], qs[q + 1]
            m.quad('concrete', P3(a_, 0), P3(b_, 0), P3(b_, ty(b_)), P3(a_, ty(a_)))
            a2, b2 = a_ + inn * wt, b_ + inn * wt
            m.quad('concrete', P3(a_, ty(a_)), P3(b_, ty(b_)), P3(b2, ty(b_)), P3(a2, ty(a_)))
            beam('steel', P3(a_ + inn * wt / 2, ty(a_) + 0.9), P3(b_ + inn * wt / 2, ty(b_) + 0.9))
        for q in range(0, nseg + 1, 2):
            beam('steel', P3(qs[q] + inn * wt / 2, ty(qs[q])), P3(qs[q] + inn * wt / 2, ty(qs[q]) + 0.9), 0.05)
    for ft in FT:
        if ft.get('apron'):
            continue
        c_, d_, nrm, w_, L_ = ft['c'], ft['d'], ft['n'], ft['w'], ft['L']
        fl = [c_ - nrm * w_ / 2, c_ + nrm * w_ / 2, c_ + nrm * w_ / 2 + d_ * L_, c_ - nrm * w_ / 2 + d_ * L_]
        m.quad('concrete', *[P3(q, 0.012) for q in fl])
        ss = np.linspace(0, L_, 7)
        for sgn in (-1, 1):
            o = [c_ + nrm * sgn * w_ / 2 + d_ * s_ for s_ in ss]
            i_ = [c_ + nrm * sgn * (w_ / 2 - wt) + d_ * s_ for s_ in ss]
            for q in range(len(ss) - 1):
                for line in (o, i_):
                    m.quad('concrete', P3(line[q], 0), P3(line[q + 1], 0), P3(line[q + 1], ty(o[q + 1])), P3(line[q], ty(o[q])))
                m.quad('concrete', P3(o[q], ty(o[q])), P3(o[q + 1], ty(o[q + 1])), P3(i_[q + 1], ty(o[q + 1])), P3(i_[q], ty(o[q])))
            m.quad('concrete', P3(o[0], 0), P3(i_[0], 0), P3(i_[0], ty(o[0])), P3(o[0], ty(o[0])))
            mid = [(o[q] + i_[q]) / 2 for q in range(len(ss))]
            for q in range(len(ss) - 1):
                beam('steel', P3(mid[q], ty(o[q]) + 0.9), P3(mid[q + 1], ty(o[q + 1]) + 0.9))
            for q in range(0, len(ss), 2):
                beam('steel', P3(mid[q], ty(o[q])), P3(mid[q], ty(o[q]) + 0.9), 0.05)
        # back parapet (25 cm) across the full width, mouth and sign band
        A0, B0 = c_ - nrm * w_ / 2 + d_ * L_, c_ + nrm * w_ / 2 + d_ * L_
        A1, B1 = A0 + d_ * wt, B0 + d_ * wt
        yb = ty(c_ + d_ * L_)
        m.quad('concrete', P3(A0, 0), P3(B0, 0), P3(B0, yb), P3(A0, yb))
        m.quad('concrete', P3(A1, slope_y(c_ + d_ * (L_ + wt))), P3(B1, slope_y(c_ + d_ * (L_ + wt))), P3(B1, yb), P3(A1, yb))
        m.quad('concrete', P3(A0, yb), P3(B0, yb), P3(B1, yb), P3(A1, yb))
        ma, mb = A0 + nrm * (wt + 0.35) - d_ * 0.03, B0 - nrm * (wt + 0.35) - d_ * 0.03
        ym = yb - 0.95 - 0.1
        m.quad('dark', P3(ma, 0), P3(mb, 0), P3(mb, ym), P3(ma, ym))
        sa_, sb2 = A0 + nrm * wt - d_ * 0.05, B0 - nrm * wt - d_ * 0.05
        m.quad('sign', P3(sa_, ym + 0.05), P3(sb2, ym + 0.05), P3(sb2, yb - 0.08), P3(sa_, yb - 0.08))
        pa_, pb_ = (A0 + A1) / 2 + nrm * wt / 2, (B0 + B1) / 2 - nrm * wt / 2
        beam('steel', P3(pa_, yb + 0.9), P3(pb_, yb + 0.9))
        for q in np.linspace(0, 1, 3):
            pq = pa_ + (pb_ - pa_) * q
            beam('steel', P3(pq, yb), P3(pq, yb + 0.9), 0.05)
    p['_FIELD_TUNNELS'] = sum(1 for ft in FT if not ft.get('apron'))

    ext_walls = p.get('EXTERIOR_WALLS', True)
    # rim: deck + parapet + outer facade along the whole U (outside the colonnade
    # stretch the deck is RIM_DECK wide; under the colonnade it runs to OUTER_X)
    for i in range(n - 1):
        r0, r1 = pts[i][1], pts[i + 1][1]
        def outward(r, _i=i):
            # SF84 (user: gaps round the south curve): the normal belongs to the end point, not the segment, so
            # neighbouring segments share their outer corners (o1 of one = o0 of the next) -- the facade, deck
            # edge and parapet close up.  It used to take one normal per segment (pts i-1 .. i+2) for both ends.
            j_ = _i if np.allclose(r, pts[_i][1]) else _i + 1
            closed_ = np.linalg.norm(pts[0][1] - pts[n - 1][1]) < 0.05      # the U closes at the south apex
            ja_, jb_ = j_ - 1, j_ + 1
            if closed_ and ja_ < 0: ja_ = n - 2
            if closed_ and jb_ > n - 1: jb_ = 1
            a_, b_ = pts[max(ja_, 0)][1], pts[min(jb_, n - 1)][1]
            t_ = b_ - a_
            if np.linalg.norm(t_) < 1e-9:
                t_ = pts[min(_i + 1, n - 1)][1] - pts[_i][1]
            nv = np.array([t_[1], -t_[0]]); nv /= (np.linalg.norm(nv) + 1e-12)
            c_ = np.array([0.0, min(max(r[1], p['RIM_CZ']), p['RIM_NCZ'])])
            return nv if np.dot(nv, r - c_) >= 0 else -nv
        zm = (r0[1] + r1[1]) / 2
        xm_ = (r0[0] + r1[0]) / 2
        on_side = abs(abs(xm_) - p['RIM_X']) < 0.01
        under_col = on_side and p['PAV_Z'][0] - p['PAV_HALF'] <= zm <= p['PAV_Z'][1] + p['PAV_HALF']
        north = zm > p['PAV_Z'][1] + p['PAV_HALF'] - 0.01 and not under_col
        if north:
            # SF33b: a low concrete wall right behind the last row round the north
            # end (2001 photo), with a cap and a short fascia on the back
            if p.get('N_BACK_WALL', True):
                wt_, wh_ = 0.4, 1.1
                q0, q1 = r0 + outward(r0) * 0.05, r1 + outward(r1) * 0.05
                e0, e1 = q0 + outward(r0) * wt_, q1 + outward(r1) * wt_
                m.quad('concrete', (q0[0], ytop - 0.3, q0[1]), (q1[0], ytop - 0.3, q1[1]), (q1[0], ytop + wh_, q1[1]), (q0[0], ytop + wh_, q0[1]))
                m.quad('concrete', (q0[0], ytop + wh_, q0[1]), (q1[0], ytop + wh_, q1[1]), (e1[0], ytop + wh_, e1[1]), (e0[0], ytop + wh_, e0[1]))
                m.quad('concrete', (e0[0], ytop - 1.5, e0[1]), (e1[0], ytop - 1.5, e1[1]), (e1[0], ytop + wh_, e1[1]), (e0[0], ytop + wh_, e0[1]))
                # floor between the last row and the wall
                m.quad('concrete', (r0[0], ytop, r0[1]), (r1[0], ytop, r1[1]), (q1[0], ytop, q1[1]), (q0[0], ytop, q0[1]))
            continue          # round the north end the old stands start behind it
        if False:
            # steel-framed north end: narrow deck, rail, open frame down to the ground
            o0, o1 = r0 + outward(r0) * 2.0, r1 + outward(r1) * 2.0
            m.quad('concrete', (r0[0], ytop, r0[1]), (r1[0], ytop, r1[1]),
                   (o1[0], ytop, o1[1]), (o0[0], ytop, o0[1]))
            m.quad('steel', (o0[0], ytop + 1.0, o0[1]), (o1[0], ytop + 1.0, o1[1]),
                   (o1[0], ytop + 1.1, o1[1]), (o0[0], ytop + 1.1, o0[1]))
            for yy in (0.0, 7.5, 15.0, ytop - 0.6):
                m.quad('steel', (r0[0], yy, r0[1]), (r1[0], yy, r1[1]),
                       (r1[0], yy + 0.5, r1[1]), (r0[0], yy + 0.5, r0[1]))
            m.box('steel', r0[0] - 0.25, r0[0] + 0.25, 0, ytop, r0[1] - 0.25, r0[1] + 0.25)
            for yy in (0.0, 7.5, 15.0):
                m.quad('steel', (r0[0], yy, r0[1]), (r0[0], yy + 0.6, r0[1]),
                       (r1[0], yy + 7.5, r1[1]), (r1[0], yy + 6.9, r1[1]))
            continue
        def is_lux(j):
            if not p.get('LUX_CURVE') or j < 0 or j >= n - 1:
                return False
            ra, rb = pts[j][1], pts[j + 1][1]
            return (ra[1] + rb[1]) / 2 < p['PAV_Z'][0] - p['PAV_HALF']
        lux = is_lux(i)
        w = (p['OUTER_X'] - p['RIM_X']) if under_col else (p['LUX_D'] if lux else p['RIM_DECK'])
        o0, o1 = r0 + outward(r0) * w, r1 + outward(r1) * w
        m.quad('concrete', (r0[0], ytop, r0[1]), (r1[0], ytop, r1[1]),
               (o1[0], ytop, o1[1]), (o0[0], ytop, o0[1]))
        if lux:
            # SF38: luxury boxes along the top of the south curve (1990s photo): a
            # glazed band behind the last row under a flat roof, pavilion to pavilion
            yh, yr = ytop + p['LUX_H'], ytop + p['LUX_H'] + 0.5
            n0, n1 = outward(r0), outward(r1)
            f0, f1 = r0 + n0 * 0.5, r1 + n1 * 0.5
            m.quad('concrete', (f0[0], ytop, f0[1]), (f1[0], ytop, f1[1]), (f1[0], ytop + 1.0, f1[1]), (f0[0], ytop + 1.0, f0[1]))
            # SF65: Metro's see-through glass (u = one box per 3.8 m along the curve) over a room with a painted back wall
            s0_ = p.get('_LUXS', 0.0); s1_ = s0_ + float(np.linalg.norm(f1 - f0)); p['_LUXS'] = s1_
            m.quad_uv('lux_glass', [(f0[0], ytop + 1.0, f0[1]), (f1[0], ytop + 1.0, f1[1]), (f1[0], yh - 0.3, f1[1]), (f0[0], yh - 0.3, f0[1])],
                      [(s0_ / 3.8, 1), (s1_ / 3.8, 1), (s1_ / 3.8, 0), (s0_ / 3.8, 0)])
            bk0, bk1 = f0 + n0 * 3.2, f1 + n1 * 3.2
            m.quad_uv('lux_room', [(bk0[0], ytop, bk0[1]), (bk1[0], ytop, bk1[1]), (bk1[0], yh - 0.3, bk1[1]), (bk0[0], yh - 0.3, bk0[1])],
                      [(s0_ / 7.6, 1), (s1_ / 7.6, 1), (s1_ / 7.6, 0), (s0_ / 7.6, 0)])
            c0, c1 = f0 + (f1 - f0) * 0.0, f0 + (f1 - f0) * 0.0
            mx0 = f0 + n0 * 0.02
            m.quad('concrete', (mx0[0], ytop + 1.0, mx0[1]), (mx0[0] + (f1[0] - f0[0]) * 0.06, ytop + 1.0, mx0[1] + (f1[1] - f0[1]) * 0.06),
                   (mx0[0] + (f1[0] - f0[0]) * 0.06, yh - 0.3, mx0[1] + (f1[1] - f0[1]) * 0.06), (mx0[0], yh - 0.3, mx0[1]))   # mullion
            g0, g1 = r0 - n0 * 0.6, r1 - n1 * 0.6       # roof overhangs the last row a little
            m.quad('concrete', (g0[0], yh - 0.3, g0[1]), (g1[0], yh - 0.3, g1[1]), (g1[0], yr, g1[1]), (g0[0], yr, g0[1]))
            m.quad('concrete', (g0[0], yr, g0[1]), (g1[0], yr, g1[1]), (o1[0], yr, o1[1]), (o0[0], yr, o0[1]))
            m.quad('lux_ceil', (g1[0], yh - 0.3, g1[1]), (g0[0], yh - 0.3, g0[1]), (o0[0], yh - 0.3, o0[1]), (o1[0], yh - 0.3, o1[1]))   # SF88: ceiling faces down
            m.quad('limestone', (o0[0], ytop - 0.3, o0[1]), (o1[0], ytop - 0.3, o1[1]), (o1[0], yr, o1[1]), (o0[0], yr, o0[1]))
            closed_ = np.linalg.norm(pts[0][1] - pts[n - 1][1]) < 0.05
            for j_, rr, oo, gg in ((i - 1, r0, o0, g0), (i + 1, r1, o1, g1)):
                if closed_ and j_ < 0: j_ = n - 2           # SF84: the lux band runs on through the apex
                if closed_ and j_ > n - 2: j_ = 0
                if not is_lux(j_):
                    m.quad('limestone', (gg[0], ytop, gg[1]), (oo[0], ytop, oo[1]), (oo[0], yr, oo[1]), (gg[0], yr, gg[1]))
            continue
        # outer facade from ground to rim (+ parapet outside the colonnade);
        # SF29: inside-only build keeps just the parapet (EXTERIOR_WALLS=False)
        ph = 0.0 if under_col else 1.2
        fb = 0.0 if ext_walls else ytop - 0.3
        if ext_walls or not under_col:
            m.quad('limestone', (o0[0], fb, o0[1]), (o1[0], fb, o1[1]),
                   (o1[0], ytop + ph, o1[1]), (o0[0], ytop + ph, o0[1]))
        if not under_col:
            # inner face + top of the parapet
            i0, i1 = o0 - outward(r0) * 0.4, o1 - outward(r1) * 0.4
            m.quad('concrete', (i0[0], ytop, i0[1]), (i1[0], ytop, i1[1]),
                   (i1[0], ytop + 1.2, i1[1]), (i0[0], ytop + 1.2, i0[1]))
            m.quad('concrete', (i0[0], ytop + 1.2, i0[1]), (i1[0], ytop + 1.2, i1[1]),
                   (o1[0], ytop + 1.2, o1[1]), (o0[0], ytop + 1.2, o0[1]))
            # window band on the outer facade of the curve
            if zm < p['RIM_CZ'] and ext_walls:
                for yy in (ytop - 6.0, ytop - 13.0):
                    a = o0 + outward(r0) * 0.05; b = o1 + outward(r1) * 0.05
                    t0, t1 = 0.3, 0.7
                    pa, pb = a + (b - a) * t0, a + (b - a) * t1
                    m.quad('dark', (pa[0], yy, pa[1]), (pb[0], yy, pb[1]),
                           (pb[0], yy + 1.8, pb[1]), (pa[0], yy + 1.8, pa[1]))

    # ---------------- skybox / press box structures
    for sx in (-1, 1):
        bf = p['BOX_FRONT'] or (p['FRONT_X'] + (rows - p['BOX_ROWS']) / rows * (p['RIM_X'] - p['FRONT_X']))
        p['_BOX_X'] = bf
        x0, x1 = sx * bf, sx * (p['COL_X'][0] - 1.0)
        z0, z1 = p['BOX_Z0'], p['BOX_Z1']
        ybase = y_of(rows - p['BOX_ROWS'])
        nlev = p['BOX_LEVELS']
        L = [ybase + 1.2 + 3.4 * j for j in range(nlev)]    # glass bands start
        top = L[-1] + 3.0 + 0.9
        xs = sorted([x0, x1])
        m.box('concrete', xs[0], xs[1], ybase - 0.3, ybase, z0, z1, faces=('bottom', 'top'))
        def front(ya, yb, part, inset=0.0):
            xf = x0 - sx * inset
            m.quad(part, (xf, ya, z0), (xf, ya, z1), (xf, yb, z1), (xf, yb, z0))
        front(ybase - 0.3, L[0], 'concrete')
        # SF65 (user reference + Metro / other stadiums: luxbox_facade glass over luxbox_room interiors): each level
        # is Metro's own window glass (texture 46: 3 panes, mullions, see-through glass) one box per 3.8 m, with a
        # real room behind it -- carpet floor, ceiling, partition walls and a painted back wall with fans (lux_room)
        nbox = max(1, int(round((z1 - z0) / 3.8)))
        bl = (z1 - z0) / nbox
        for j, ya in enumerate(L):
            xg = x0 - sx * 0.7                                   # glass plane (towards the field)
            xb = x0 + sx * 2.5                                   # back wall of the rooms
            m.quad_uv('lux_glass', [(xg, ya, z0), (xg, ya, z1), (xg, ya + 3.0, z1), (xg, ya + 3.0, z0)],
                      [(0, 1), (nbox, 1), (nbox, 0), (0, 0)])
            m.quad_uv('lux_room', [(xb, ya, z0), (xb, ya, z1), (xb, ya + 3.0, z1), (xb, ya + 3.0, z0)],
                      [(0, 1), (nbox / 2.0, 1), (nbox / 2.0, 0), (0, 0)])
            # SF85 (user: "a small piece of glass to the ends so we don't have a gap"): the glass stands 0.7 m in front
            # of the box front, so each end had an open 0.7 m x 3 m side.  A glass side panel closes it at both ends,
            # drawn both ways round (seen from outside and from the field); soldier_game keeps its winding.
            ue_ = 0.7 / bl
            for zz in (z0, z1):
                qe_ = [(xg, ya, zz), (x0, ya, zz), (x0, ya + 3.0, zz), (xg, ya + 3.0, zz)]
                ve_ = [(0, 1), (ue_, 1), (ue_, 0), (0, 0)]
                m.quad_uv('lux_glass', qe_, ve_)
                m.quad_uv('lux_glass', qe_[::-1], ve_[::-1])
            # SF88 (user: "I can see through the roof when looking through the glass"): the room's ceiling, carpet and
            # partitions are their own parts with a fixed facing in soldier_game (ceiling faces down into the room,
            # carpet up, partitions both ways); the face vote had turned the ceilings up, so from below they vanished.
            m.quad('lux_floor', (xg, ya + 0.01, z0), (xg, ya + 0.01, z1), (xb, ya + 0.01, z1), (xb, ya + 0.01, z0))      # carpet
            m.quad('lux_ceil', (xg, ya + 2.99, z0), (xb, ya + 2.99, z0), (xb, ya + 2.99, z1), (xg, ya + 2.99, z1))       # ceiling
            for kz in range(1, nbox):
                zz = z0 + kz * bl
                m.quad('lux_part', (xg, ya, zz), (xb, ya, zz), (xb, ya + 3.0, zz), (xg, ya + 3.0, zz))                  # partition
                m.quad('lux_part', (xg, ya + 3.0, zz), (xb, ya + 3.0, zz), (xb, ya, zz), (xg, ya, zz))                  # (other side)
                m.box('concrete', min(xg, xg - sx * 0.12), max(xg, xg - sx * 0.12), ya, ya + 3.0, zz - 0.07, zz + 0.07,
                      faces=('xneg', 'xpos', 'zneg', 'zpos'))                                                     # frame post
            front(ya + 3.0, ya + 3.4 if j < nlev - 1 else top, 'concrete')
            m.box('concrete', min(x0, x0 - sx * 0.7), max(x0, x0 - sx * 0.7), ya - 0.12, ya, z0, z1, faces=('top',))
            m.box('concrete', min(x0, xg - sx * 0.25), max(x0, xg - sx * 0.25), ya + 3.0, ya + 3.25, z0, z1)       # canopy ledge
        m.box('concrete', xs[0], xs[1], top - 0.01, top, z0, z1, faces=('top',))
        for zz in (z0, z1):
            m.quad('concrete', (xs[0], ybase - 0.3, zz), (xs[1], ybase - 0.3, zz), (xs[1], top, zz), (xs[0], top, zz))
        p['_BOX_TOP'] = top

    # ---------------- colonnades
    cz0, cz1 = p['COL_Z0'], p['COL_Z1']
    yb = ytop
    yc = yb + p['COL_H']
    for sx in (-1, 1):
        for cx in p['COL_X']:
            for zz in np.linspace(cz0, cz1, p['COL_N']):
                x = sx * cx
                m.box('limestone', x - 1.05, x + 1.05, yb, yb + 0.5, zz - 1.05, zz + 1.05)   # plinth
                m.cylinder_uv('col_shaft', x, zz, p['COL_R'], p['COL_R'] * 0.82, yb + 0.5, yc - 0.7, n=10)   # SF63 fluted
                m.box('limestone', x - 0.85, x + 0.85, yc - 0.7, yc - 0.45, zz - 0.85, zz + 0.85, faces=('top', 'bottom', 'xneg', 'xpos', 'zneg', 'zpos'))
                m.box('limestone', x - 1.1, x + 1.1, yc - 0.45, yc, zz - 1.1, zz + 1.1)        # abacus
        xi, xo = sx * (p['COL_X'][0] - 1.3), sx * (p['COL_X'][1] + 1.3)
        xa, xb = sorted([xi, xo])
        ze0, ze1 = p['PAV_Z'][0] + p['PAV_HALF'], p['PAV_Z'][1] - p['PAV_HALF']
        m.box('limestone', xa, xb, yc, yc + p['ENT_H'], ze0, ze1)                         # entablature
        m.box('limestone', xa - 0.4, xb + 0.4, yc + p['ENT_H'] - 0.5, yc + p['ENT_H'], ze0, ze1)  # cornice
        m.box('limestone', xa + 0.6, xb - 0.6, yc + p['ENT_H'], yc + p['ENT_H'] + p['ATTIC_H'], ze0, ze1)  # attic
        # SF63 (user photos): Doric frieze -- triglyphs over every column and between (3 modules per bay) with
        # wreath roundels in the metopes, on both faces of the entablature (frieze texture, u = modules)
        bay = (cz1 - cz0) / (p['COL_N'] - 1)
        modl = bay / 3.0
        fy0, fy1 = yc + 0.8, yc + 1.7
        for xf, out_ in ((xi - sx * 0.03, False), (xo + sx * 0.03, True)):
            ua, ub = (ze0 - cz0) / modl, (ze1 - cz0) / modl
            m.quad_uv('frieze', [(xf, fy0, ze0), (xf, fy0, ze1), (xf, fy1, ze1), (xf, fy1, ze0)],
                      [(ua, 1), (ub, 1), (ub, 0), (ua, 0)])
        # floodlights along the attic (field side), aimed at the field
        p['_LIGHT_Y'] = yc + p['ENT_H'] + p['ATTIC_H']
        # SF50 (user photos): fixtures on the attic -- a single row of six round floodlights (the tower lamp
        # texture, one row = v 0-0.5, 0.5 m per lamp) on a bar raised on two tall legs, a small box on top in
        # the middle; top of the lamps tilted towards the field; 19 a side
        for zz in np.linspace(ze0 + 2.5, ze1 - 2.5, p.get('ATTIC_LIGHTS', 19)):
            x = sx * (p['COL_X'][0] - 0.2)
            yl = p['_LIGHT_Y']
            m.box('steel', x - 0.1, x + 0.1, yl + 0.82, yl + 0.94, zz - 1.55, zz + 1.55)          # bar
            for zq in (zz - 1.0, zz + 1.0):                                                    # legs
                m.quad('steel', (x - sx * 0.11, yl, zq - 0.06), (x - sx * 0.11, yl, zq + 0.06), (x - sx * 0.11, yl + 0.86, zq + 0.06), (x - sx * 0.11, yl + 0.86, zq - 0.06))
            m.quad('steel', (x - sx * 0.11, yl + 1.42, zz - 0.25), (x - sx * 0.11, yl + 1.42, zz + 0.25), (x - sx * 0.11, yl + 1.82, zz + 0.25), (x - sx * 0.11, yl + 1.82, zz - 0.25))   # box on top
            xb, xt = x - sx * 0.2, x - sx * 0.3
            m.quad_uv('tower_lamps', [(xb, yl + 0.92, zz - 1.5), (xb, yl + 0.92, zz + 1.5), (xt, yl + 1.42, zz + 1.5), (xt, yl + 1.42, zz - 1.5)],
                      [(0, 0.5), (1.5, 0.5), (1.5, 0), (0, 0)])

    # ---------------- pavilions (tetrastyle temples) at both ends of each colonnade
    h = p['PAV_HALF']
    for sx in (-1, 1):
        pcx = sx * p['PAV_X']
        for pz in p['PAV_Z']:
            x0, x1 = pcx - h, pcx + h
            # tower below the deck (exterior)
            if ext_walls or p.get('PAV_TOWERS', True):
                m.box('limestone', x0, x1, 0, yb, pz - h, pz + h, faces=('xneg', 'xpos', 'zneg', 'zpos'))
            # solid core behind the porches
            m.box('limestone', x0 + 2.4, x1 - 2.4, yb, yc, pz - h + 2.4, pz + h - 2.4)
            # 4 columns on each face
            for t in np.linspace(-h + 1.2, h - 1.2, 4):
                for (cx, cz) in ((pcx + t, pz - h + 1.2), (pcx + t, pz + h - 1.2),
                                 (pcx - h + 1.2, pz + t), (pcx + h - 1.2, pz + t)):
                    m.cylinder_uv('col_shaft', cx, cz, 0.9, 0.75, yb, yc - 0.45, n=10)   # SF63 fluted
                    m.box('limestone', cx - 1.1, cx + 1.1, yc - 0.45, yc, cz - 1.1, cz + 1.1, faces=('top', 'bottom', 'xneg', 'xpos', 'zneg', 'zpos'))
            ye = yc + p['ENT_H'] + 0.6
            m.box('limestone', x0, x1, yc, ye, pz - h, pz + h)
            # SF63: frieze on all four faces, triglyphs over the 4 columns (2 modules per bay)
            pbay = (2 * h - 2.4) / 3.0
            fy0, fy1 = yc + 1.0, yc + 2.1
            for t0, t1, fixed, ax_ in ((pz - h, pz + h, x0 - 0.03, 'z'), (pz - h, pz + h, x1 + 0.03, 'z'),
                                       (x0, x1, pz - h - 0.03, 'x'), (x0, x1, pz + h + 0.03, 'x')):
                c0 = (pz if ax_ == 'z' else pcx) - h + 1.2           # first column centre along this face
                ua, ub = (t0 - c0) / (pbay / 2), (t1 - c0) / (pbay / 2)
                if ax_ == 'z':
                    P4 = [(fixed, fy0, t0), (fixed, fy0, t1), (fixed, fy1, t1), (fixed, fy1, t0)]
                else:
                    P4 = [(t0, fy0, fixed), (t1, fy0, fixed), (t1, fy1, fixed), (t0, fy1, fixed)]
                m.quad_uv('frieze', P4, [(ua, 1), (ub, 1), (ub, 0), (ua, 0)])
            m.box('limestone', x0 - 0.4, x1 + 0.4, ye - 0.5, ye, pz - h - 0.4, pz + h + 0.4)
            # gable roof, ridge along x: pediments face the field and the outside
            # (seen from the stands in the 2001 photo)
            rh = 3.0
            xa_, xb_ = x0 - 0.4, x1 + 0.4
            za, zb = pz - h - 0.4, pz + h + 0.4
            # SF72: terracotta barrel tiles (roof_texture.py, 2.4 m repeat): u along the eaves, v down the slope
            # from the ridge; a ridge cap of barrel tiles along the top (one cap column of the texture, v along it)
            sl_ = math.hypot(rh, h + 0.4); T_ = 2.4
            m.quad_uv('roof_tile', [(xa_, ye, za), (xb_, ye, za), (xb_, ye + rh, pz), (xa_, ye + rh, pz)],
                      [(xa_ / T_, sl_ / T_), (xb_ / T_, sl_ / T_), (xb_ / T_, 0.0), (xa_ / T_, 0.0)])
            m.quad_uv('roof_tile', [(xb_, ye, zb), (xa_, ye, zb), (xa_, ye + rh, pz), (xb_, ye + rh, pz)],
                      [(-xb_ / T_, sl_ / T_), (-xa_ / T_, sl_ / T_), (-xa_ / T_, 0.0), (-xb_ / T_, 0.0)])
            import sys as _sys
            _sys.path.insert(0, '/home/claude/sfgame')
            import roof_texture as _rt
            cw_, ch_ = 0.24, 0.16                        # ridge cap half-width, rise above the ridge
            drop_ = cw_ * rh / (h + 0.4)
            yr_ = ye + rh; uc_ = (_rt.CAP_U0 + _rt.CAP_U1) / 2
            for sgn_, ue_ in ((-1, _rt.CAP_U0), (1, _rt.CAP_U1)):
                zr_ = pz + sgn_ * cw_
                P4_ = [(xa_ - 0.05, yr_ - drop_ + 0.03, zr_), (xb_ + 0.05, yr_ - drop_ + 0.03, zr_),
                       (xb_ + 0.05, yr_ + ch_, pz), (xa_ - 0.05, yr_ + ch_, pz)]
                UV4_ = [(ue_, xa_ / T_), (ue_, xb_ / T_), (uc_, xb_ / T_), (uc_, xa_ / T_)]
                if sgn_ > 0:
                    P4_ = [P4_[1], P4_[0], P4_[3], P4_[2]]; UV4_ = [UV4_[1], UV4_[0], UV4_[3], UV4_[2]]
                m.quad_uv('roof_tile', P4_, UV4_)
            for xe in (xa_, xb_):
                m.tri('limestone', (xe, ye, za), (xe, ye, zb), (xe, ye + rh, pz))
            p['_PAV_TOP'] = ye + rh

    # ---------------- north end outside the bowl (SF18, from the 2001 photos and the
    # satellite): the old north stands, empty, slope down towards the field from the
    # Park District building's front to the ground just behind the new north stands
    # (their back casts the dark shadow band in the satellite view).  The concrete
    # stand widens from the straight end-zone block at the bottom to the building
    # corners at the top; the corner triangles outside those diagonals carry
    # aluminium bleachers (dark on the west, bare aluminium on the east).
    def rim_z(x):
        q = min(abs(x) / p['RIM_X'], 1.0) ** p['RIM_NN']
        return p['RIM_NCZ'] + p['RIM_NB'] * (1 - q) ** (1 / p['RIM_NN'])
    zg, zt, ht = p['OLD_Z0'], p['PD_Z'][0], (p['OLD_TOP'] or ytop)
    p['_OLD_TOP'] = ht
    xo, xg = p['OLD_X'], p['OLD_X0']
    zb1 = p['PD_Z'][1]
    def hs(z):
        return ht * min(max((z - zg) / (zt - zg), 0.0), 1.0)
    def xd(z):
        return xg + (xo - xg) * min(max((z - zg) / (zt - zg), 0.0), 1.0)
    zt0 = rim_z(0) + 0.3
    # centre section: rows parallel to the end line, sloping down to the south
    zb_ = np.linspace(zg, zt, 16)
    for za, zb in zip(zb_[:-1], zb_[1:]):
        ya, yb = hs(za), hs(zb)
        xa, xb = xd(za), xd(zb)
        m.quad_uv('terrace_top', [(-xa, ya, za), (xa, ya, za), (xb, yb, zb), (-xb, yb, zb)],
                  [(-xa / 30, (za - zg) / 3.2), (xa / 30, (za - zg) / 3.2), (xb / 30, (zb - zg) / 3.2), (-xb / 30, (zb - zg) / 3.2)])
    # side sections: rows parallel to the sidelines, sloping down towards the field
    # (inwards), wrapping round the new stands' corners; they meet the centre
    # section on the diagonals (user's traced lines).  Bleachers on top: dark on the
    # west, bare aluminium on the east.
    # SF24: the side sections top out level with the bowl's rim (user), so they
    # never rise above the stands or into the corners; the higher centre section
    # stands up from them along the diagonals behind a concrete face
    hside = p.get('OLD_SIDE_TOP') or (ytop - 0.3)
    def hx(x):
        return hside * min(max((abs(x) - xg) / (xo - xg), 0.0), 1.0)
    def zfold(x):
        return zg + (zt - zg) * min(max((abs(x) - xg) / (xo - xg), 0.0), 1.0)
    xs_ = np.linspace(xg, xo, 13)
    for sx in (-1, 1):
        for xa, xb in zip(xs_[:-1], xs_[1:]):
            za0, zb0 = rim_z(xa) + p['RIM_DECK'], rim_z(xb) + p['RIM_DECK']
            za1, zb1_ = zfold(xa), zfold(xb)
            if za1 <= za0 and zb1_ <= zb0:
                continue
            za0, zb0 = min(za0, za1), min(zb0, zb1_)
            ya, yb = hx(xa), hx(xb)
            q = [(sx * xa, ya + 0.3, za0), (sx * xb, yb + 0.3, zb0), (sx * xb, yb + 0.3, zb1_), (sx * xa, ya + 0.3, za1)]
            if sx > 0:
                q = q[::-1]
            m.quad_uv('bleacher_dark' if sx > 0 else 'bleacher', q, [(qq[2] / 30, (abs(qq[0]) - xg) / 3.2) for qq in q])
            # face where the old side section rises behind the new stands' corner rim
            ylo = min(ya, ytop)
            if ya > 0.5:
                m.quad('concrete', (sx * xa, 0, za0), (sx * xb, 0, zb0), (sx * xb, yb + 0.3, zb0), (sx * xa, ya + 0.3, za0))
        # concrete face along the diagonal where the centre section stands above the
        # side section, with a parapet and rail on top
        fts = np.linspace(0, 1, 9)
        fp = [(xg + (xo - xg) * t_, zg + (zt - zg) * t_) for t_ in fts]
        for (xa_, za_), (xb_, zb_) in zip(fp[:-1], fp[1:]):
            m.quad('concrete', (sx * xa_, hx(xa_) + 0.3, za_), (sx * xb_, hx(xb_) + 0.3, zb_), (sx * xb_, hs(zb_) + 1.0, zb_), (sx * xa_, hs(za_) + 1.0, za_))
            m.quad('concrete', (sx * xa_, hs(za_) + 1.0, za_), (sx * xb_, hs(zb_) + 1.0, zb_), (sx * (xb_ - 0.3), hs(zb_) + 1.0, zb_), (sx * (xa_ - 0.3), hs(za_) + 1.0, za_))
        # side-section vomitories, opening towards the field
        for zv in p['SIDE_PORTALS_Z']:
            xv = p['SIDE_PORTALS_X']
            if zv > zfold(xv) - 3 or zv < rim_z(xv) + 3:
                continue
            xin = xv - 1.6
            yv0 = hx(xin) + 0.3
            m.box('concrete', sx * xv - 1.6, sx * xv + 1.6, yv0, hx(xv + 1.6) + 2.9, zv - 1.6, zv + 1.6, faces=('top', 'xneg', 'xpos', 'zneg', 'zpos'))
            xf = sx * (xin - 0.08)                           # SF76: 8 cm off the wall (was 2 cm, z-fighting)
            m.quad('dark', (xf, yv0, zv - 0.9), (xf, yv0, zv + 0.9), (xf, yv0 + 2.2, zv + 0.9), (xf, yv0 + 2.2, zv - 0.9))
    for sx in (-1, 1):
        # outer side walls (limestone) down to the ground, level along the top
        z_o = rim_z(xo)
        yo = hside + 0.3
        wb = 0.0 if ext_walls else yo - 0.3
        m.quad('limestone', (sx * xo, wb, z_o + p['RIM_DECK']), (sx * xo, wb, zb1), (sx * xo, yo + 1.1, zb1), (sx * xo, yo + 1.1, z_o + p['RIM_DECK']))
        # top deck beside the building's ends at the side sections' top, wall behind,
        # and the face up to the centre section's top edge along the building front
        m.quad('bare', (sx * p['PD_X'], yo, zt), (sx * xo, yo, zt), (sx * xo, yo, zb1), (sx * p['PD_X'], yo, zb1))
        m.quad('limestone', (sx * p['PD_X'], wb, zb1), (sx * xo, wb, zb1), (sx * xo, yo + 1.1, zb1), (sx * p['PD_X'], yo + 1.1, zb1))
        m.quad('concrete', (sx * p['PD_X'], yo, zt), (sx * xo, yo, zt), (sx * xo, ht + 1.0, zt), (sx * p['PD_X'], ht + 1.0, zt))
    # walkway along the top in front of the building
    xw = xd(zt - 3.0)
    m.quad('bare', (-xw, ht, zt - 3.0), (xw, ht, zt - 3.0), (xo, ht, zt), (-xo, ht, zt))
    m.quad('concrete', (-xw, hs(zt - 3.0), zt - 3.0), (xw, hs(zt - 3.0), zt - 3.0), (xw, ht, zt - 3.0), (-xw, ht, zt - 3.0))
    # vomitory portals in a row near the top, opening towards the field
    npo = p['PORTALS']
    for xx in (np.arange(npo) - (npo - 1) / 2) * p['PORTAL_DX']:
        zk = p['PORTAL_Z']
        yk0 = hs(zk - 1.6)
        m.box('concrete', xx - 1.6, xx + 1.6, yk0, hs(zk + 1.6) + 2.6, zk - 1.6, zk + 1.6, faces=('top', 'xneg', 'xpos', 'zneg'))
        m.quad('dark', (xx - 0.9, yk0, zk - 1.62), (xx + 0.9, yk0, zk - 1.62), (xx + 0.9, yk0 + 2.2, zk - 1.62), (xx - 0.9, yk0 + 2.2, zk - 1.62))
    # light poles on the old stand
    # SF49 (user's red lines): only two, at x = +-N_POLE_X, just behind the back wall of the north stands
    for xx in p.get('N_POLES_X', (-38.0, -18.0, 18.0, 38.0)):
        if p.get('N_POLE_BACK') is not None:
            zl = rim_z(xx) + p['N_POLE_BACK']; yl = ytop - 0.2
        else:
            zl = 150.0; yl = hs(zl)
        # SF51 (user): head top level with the scoreboard's top (SF49: head bottom 45.6 m)
        y_head = (p['SB_Y0'] + p['SB_H'] - 1.8) if p.get('N_POLE_SB_TOP') else 45.6
        d_ = -np.array([xx, zl]); d_ /= np.linalg.norm(d_)
        top_ = m.tower_head((xx, zl), d_, y_head)     # SF48: same tower head as the south masts
        m.cylinder('pole', xx, zl, 0.3, 0.2, yl, top_ + 0.3, n=6)
    # ad boards along the top of the north stands
    # SF35: all the way round the north end on the back wall's cap, from pavilion to
    # pavilion (7 m boards, 0.5 m gaps, centred on the axis, following the rim)
    ths_n = np.linspace(0, math.pi / 2, 4000)
    rn = np.array([rim_north(t_, p) for t_ in ths_n])          # (87.5, 40) -> apex
    rn = rn[rn[:, 1] >= p['PAV_Z'][1] + p['PAV_HALF'] + 0.5]
    rn = np.vstack([rn, (rn[::-1] * np.array([-1, 1]))[1:]])    # west -> east
    aln = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(rn, axis=0), axis=1))])
    def rim_at(s_):
        q_ = np.array([np.interp(s_, aln, rn[:, 0]), np.interp(s_, aln, rn[:, 1])])
        k_ = int(np.clip(np.searchsorted(aln, s_), 1, len(rn) - 2))
        tg = rn[k_ + 1] - rn[k_ - 1]; nv = np.array([tg[1], -tg[0]]); nv /= np.linalg.norm(nv)
        if np.dot(nv, q_ - np.array([0.0, p['RIM_NCZ']])) < 0:
            nv = -nv
        return q_ + nv * 0.25
    L_n, bw, gap = aln[-1], p.get('AD_W', 7.0), p.get('AD_GAP', 7.5)   # SF36: fewer, spread out (user; gap was 0.5)
    nb = int((L_n + gap) // (bw + gap))
    s_start = (L_n - (nb * (bw + gap) - gap)) / 2
    yb_ = ytop + 1.1
    n_ad = 0
    for kb in range(nb):
        sa_ = s_start + kb * (bw + gap)
        pts_b = [rim_at(sa_ + bw * t_) for t_ in np.linspace(0, 1, 3)]   # 2 facets so boards follow the curve
        # SF37: none in front of the scoreboard (user)
        if min(abs(q_[0]) for q_ in pts_b) < p['SB_W'] / 2 + 1.0 or (pts_b[0][0] * pts_b[-1][0] < 0):
            continue
        n_ad += 1
        for pa_, pb_ in zip(pts_b[:-1], pts_b[1:]):
            m.quad('adboard', (pa_[0], yb_, pa_[1]), (pb_[0], yb_, pb_[1]), (pb_[0], yb_ + 1.2, pb_[1]), (pa_[0], yb_ + 1.2, pa_[1]))
    p['_ADBOARDS'] = n_ad
    p['_TER_TOP'] = ht
    p['_N_TOP'] = ytop

    # ---------------- scoreboard on stilts just behind the north stands' top
    sbw, sbh = p['SB_W'], p['SB_H']
    sbz = p['SB_Z']
    sb_y0 = p['SB_Y0']
    yfoot = hs(sbz + 1.0)
    m.box('sb_case', -sbw / 2, sbw / 2, sb_y0, sb_y0 + sbh, sbz, sbz + 2.0)     # SF67: light grey casing as in the 1990s photo
    m.quad('sb_face', (-sbw / 2 + 0.4, sb_y0 + 0.4, sbz - 0.02), (sbw / 2 - 0.4, sb_y0 + 0.4, sbz - 0.02),
           (sbw / 2 - 0.4, sb_y0 + sbh - 0.4, sbz - 0.02), (-sbw / 2 + 0.4, sb_y0 + sbh - 0.4, sbz - 0.02))
    for xx in (-sbw / 2 + 3, -sbw / 6, sbw / 6, sbw / 2 - 3):
        m.box('steel', xx - 0.4, xx + 0.4, yfoot, sb_y0, sbz + 0.6, sbz + 1.4)
    p['_SB'] = (sb_y0, sbz)
    # SF61 (user's screenshots of Metro's own board): a working scoreboard.  Metro's HOME / AWAY panels
    # (texture 21: HOME top half, AWAY bottom half) side by side along the top, Metro's DOWN / TO GO / BALL ON /
    # QTR / clock panel (texture 19, px 32-352 x 197-453) centred below, all at SB_PANEL_K of Metro's size.  The
    # game's 14 live digit quads (one material each, driven by the game) are placed on the panels' cells by the
    # game writer from p['_SB_DIGITS'] (Metro's own cell positions, scaled the same).  Viewer's left = +x.
    if p.get('SB_PANELS', True):
        # SF67 (user photo of the 1990s board): our own painting of the whole face (scoreboard_texture.py) in 7
        # regions, one quad each: red top band with an ad at each end, black centre column (QTR + clock, DOWN,
        # TO GO, BALL ON), message matrix (left), HOME | analogue clock | GUEST (right), red ad band at the bottom.
        # Regions in texture 19 -> 'sb_clock' (material 23), in texture 21 -> 'sb_homeaway' (material 24).
        # The live digits sit on the painted cells at their own scale (cells: x, y, k).
        import sys as _sys
        _sys.path.insert(0, '/home/claude/sfgame')
        import scoreboard_texture as _st
        zp, zd = sbz - 0.15, sbz - 0.30
        top_ = sb_y0 + sbh - 0.4
        def bx(u):
            return _st.FW / 2 - u
        def by(v):
            return top_ - v
        for name, ((u0, v0, u1, v1), (t, _px)) in _st.REGIONS.items():
            a0, a1, c0, c1 = _st.uv(name)
            xl, xr, yt, yb = bx(u0), bx(u1), by(v0), by(v1)
            m.quad_uv(_st.GROUP[t], [(xr, yb, zp), (xl, yb, zp), (xl, yt, zp), (xr, yt, zp)],
                      [(a1, c1), (a0, c1), (a0, c0), (a1, c0)])
        dg = {mat: (bx(u), by(v), k) for mat, (u, v, k) in _st.LAYOUT.items()}
        p['_SB_DIGITS'] = {'k': 1.0, 'z': zd, 'cells': dg}

    # ---------------- steel framework under the north stands (open at the corners)
    for xx in (np.arange(-84.0, 84.1, 7.0) if p.get('STEEL_FRAME', True) else []):
        for zz in np.arange(p['N_FRONT'] + 4.0, 122.0, 7.0):
            q = np.array([xx, zz])
            f_ = frac_at(q)
            if f_ is None or f_ < 0.08:
                continue
            hh = y0 + (f_ * rows - 0.5) * rise - 0.3
            m.box('steel', xx - 0.25, xx + 0.25, 0, hh, zz - 0.25, zz + 0.25, faces=('xneg', 'xpos', 'zneg', 'zpos'))
            if zz + 7.0 < 122.0 and frac_at(np.array([xx, zz + 7.0])) is not None:
                h2 = y0 + (frac_at(np.array([xx, zz + 7.0])) * rows - 0.5) * rise - 0.3
                m.quad('steel', (xx, hh * 0.45, zz), (xx, hh * 0.45 + 0.4, zz), (xx, h2 * 0.9 + 0.4, zz + 7.0), (xx, h2 * 0.9, zz + 7.0))

    # switchback ramps outside the north-west and north-east curve (SF30: off, user)
    for sx in ((-1, 1) if p.get('RAMPS', True) else ()):
        rx = sx * 91.0
        yfl = [0.0, 4.5, 9.0, 13.5]
        for k in range(3):
            za_, zb_ = (74.0, 92.0) if k % 2 == 0 else (92.0, 74.0)
            xo = rx + sx * (0.0 if k % 2 == 0 else 3.4)
            x0_, x1_ = min(xo, xo + sx * 3.0), max(xo, xo + sx * 3.0)
            m.quad('concrete', (x0_, yfl[k], za_), (x1_, yfl[k], za_), (x1_, yfl[k + 1], zb_), (x0_, yfl[k + 1], zb_))
            m.quad('concrete', (x1_, yfl[k], za_), (x0_, yfl[k], za_), (x0_, yfl[k + 1] - 0.5, zb_), (x1_, yfl[k + 1] - 0.5, zb_))
        for zl_ in (74.0, 92.0):
            for yl_ in yfl[1:]:
                m.box('concrete', min(rx, rx + sx * 6.4), max(rx, rx + sx * 6.4), yl_ - 0.5, yl_, zl_ - 2.0, zl_ + 2.0) if (yl_ == 4.5 and zl_ == 92.0) or (yl_ == 9.0 and zl_ == 74.0) or (yl_ == 13.5 and zl_ == 92.0) else None
            for xc_ in (rx, rx + sx * 6.4):
                m.box('steel', xc_ - 0.2, xc_ + 0.2, 0, 13.5, zl_ - 0.2, zl_ + 0.2, faces=('xneg', 'xpos', 'zneg', 'zpos'))

    # ---------------- video board on stilts, NW corner, facing the field centre
    if p.get('VIDEO_BOARD', True):
        vc = np.array([96.0, 104.0])   # NW corner (+x = west), on its tower outside the old west wall
        face = -vc / np.linalg.norm(vc)
        ax = np.array([face[1], -face[0]])
        vy0 = p['_OLD_TOP'] + 2.0
        m.obox('scoreboard', vc, ax, face, 11.0, 1.2, vy0, vy0 + 12.0)
        fc = vc + face * 1.22
        a_, b_ = fc - ax * 10.4, fc + ax * 10.4
        m.quad('vb_face', (a_[0], vy0 + 0.6, a_[1]), (b_[0], vy0 + 0.6, b_[1]), (b_[0], vy0 + 11.4, b_[1]), (a_[0], vy0 + 11.4, a_[1]))
        for t in (-8, 0, 8):
            c = vc + ax * t
            m.box('steel', c[0] - 0.5, c[0] + 0.5, 0, vy0, c[1] - 0.5, c[1] + 0.5)

    # ---------------- light poles on the south curve rim (short standards, as in
    # the 1990s aerials); the main floodlights sit on the colonnade attics
    p['_MASTS'] = []
    # SF27: stand them on the rim deck just behind the top row, following the real
    # (superellipse) rim and its outward normal, evenly spaced along the curve from
    # just south of the pavilions round the apex (they used to follow an ellipse
    # that cut inside the rim and floated over the seats)
    ths_ = np.linspace(0, math.pi / 2, 3000)
    rw = np.array([rim_curve(t_, p) for t_ in ths_])
    rw = rw[rw[:, 1] <= p.get('MAST_Z0', -42.0)]
    al_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(rw, axis=0), axis=1))])
    nm_ = p.get('MASTS', 9)                 # odd: one on the apex, the rest mirrored
    mast_pts = []
    # SF49 (user's red lines): 6 masts, 3 a side at MAST_S (fractions of the half arc from the pavilion end
    # to the apex; none on the apex), standing MAST_BACK behind the top row (closer to the stands)
    fr_ = p.get('MAST_S')
    s_list = [f_ * al_[-1] for f_ in fr_] if fr_ else np.linspace(0, al_[-1], (nm_ + 1) // 2)
    back_ = p.get('MAST_BACK', p['RIM_DECK'] - 0.6)
    for s_ in s_list:
        k_ = int(np.clip(np.searchsorted(al_, s_), 1, len(rw) - 2))
        q_ = rw[k_]; tg = rw[k_ + 1] - rw[k_ - 1]
        nrm_ = np.array([tg[1], -tg[0]]); nrm_ /= np.linalg.norm(nrm_)
        if np.dot(nrm_, q_ - np.array([0, p['RIM_CZ']])) < 0:
            nrm_ = -nrm_
        q2 = q_ + nrm_ * back_
        if s_ >= al_[-1] - 1e-6:
            mast_pts.append((np.array([0.0, rw[-1][1] - back_]), np.array([0.0, 1.0])))
        else:
            mast_pts += [(q2, -nrm_), (q2 * np.array([-1, 1]), -nrm_ * np.array([-1, 1]))]
    # SF81 (user: "light towers parallel with the curve of the stands"): each head faces straight in across the rim
    # (the rim's inward normal at its foot), so its lamp rows run along the curve; it used to face the field centre.
    for rp, d in [(q if isinstance(q, tuple) else (q, np.array([0.0, 1.0]))) for q in mast_pts]:
        hgt = ytop + 1.2 + 14.0
        top_ = m.tower_head(rp, d, hgt - 0.3)                # SF48: floodlight rows + catwalk (user photo)
        m.cylinder('pole', rp[0], rp[1], 0.35, 0.22, (ytop + p['LUX_H'] + 0.5) if p.get('LUX_CURVE') else ytop - 0.2, top_ + 0.3, n=6)
        p['_MASTS'].append((rp[0], rp[1], hgt))
    # SF51 (user's red arrows): one more mast at each north corner, on the rim just north of the north
    # pavilions (rim z ~ N_CORNER_MAST_Z), same height and MAST_BACK as the south masts
    if p.get('N_CORNER_MAST_Z'):
        thn = np.linspace(0, math.pi / 2, 3000)
        rn_ = np.array([rim_north(t_, p) for t_ in thn])
        k_ = int(np.clip(np.argmin(np.abs(rn_[:, 1] - p['N_CORNER_MAST_Z'])), 1, len(rn_) - 2))
        q_ = rn_[k_]; tg = rn_[k_ + 1] - rn_[k_ - 1]
        nrm_ = np.array([tg[1], -tg[0]]); nrm_ /= np.linalg.norm(nrm_)
        if np.dot(nrm_, q_ - np.array([0, p['RIM_NCZ']])) < 0:
            nrm_ = -nrm_
        q2 = q_ + nrm_ * back_
        for rp, d in ((q2, -nrm_), (q2 * np.array([-1, 1]), -nrm_ * np.array([-1, 1]))):      # SF81: along the rim
            hgt = ytop + 1.2 + 14.0
            top_ = m.tower_head(rp, d, hgt - 0.3)
            m.cylinder('pole', rp[0], rp[1], 0.35, 0.22, ytop - 0.2, top_ + 0.3, n=6)
            p['_MASTS'].append((rp[0], rp[1], hgt))

    # ---------------- Park District headquarters (1939): at the top of the old north
    # stands, a long limestone block with a centre section of tall window bays
    # between pilasters and solid end wings (2001 empty-stadium photo)
    z0, z1 = p['PD_Z']
    X, H, XC, NB = p['PD_X'], p['PD_H'], p['PD_CORE'], p['PD_BAYS']
    yb0 = p['_OLD_TOP']
    yt = yb0 + H
    m.box('building', -X, X, yb0, yt, z0, z1, faces=('top', 'xneg', 'xpos', 'zpos'))
    if ext_walls:
        m.box('building', -X, X, 0, yb0, z1 - 0.01, z1, faces=('zpos',))       # substructure wall behind
    for sx in (-1, 1):
        if ext_walls:
            m.quad('building', (sx * X, 0, z0), (sx * X, 0, z1), (sx * X, yb0, z1), (sx * X, yb0, z0))
    m.box('building', -X - 0.6, X + 0.6, yt - 1.0, yt, z0 - 0.6, z1 + 0.6)      # cornice
    m.box('building', -X, X, yt, yt + 1.2, z0, z0 + 0.5)                       # parapet
    # front facade: end wings and the centre bays
    zf = z0
    # SF76 (user: the black windows flicker): windows / glass stand clear of the wall so they don't z-fight at
    # game distance (were 2-4 cm): windows 15 cm, centre glass 12 cm, floor spandrels 22 cm (in front of the glass)
    PDO, PDG, PDS = 0.15, 0.12, 0.22
    for sx in (-1, 1):
        m.quad('building', (sx * XC, yb0, zf), (sx * X, yb0, zf), (sx * X, yt - 1.0, zf), (sx * XC, yt - 1.0, zf))
        for xx in np.linspace(XC + 3.5, X - 3.5, 3):
            for yy in (yb0 + 3.5, yb0 + 8.0, yb0 + 12.5):
                m.quad('dark', (sx * xx - 0.9, yy, zf - PDO), (sx * xx + 0.9, yy, zf - PDO), (sx * xx + 0.9, yy + 2.2, zf - PDO), (sx * xx - 0.9, yy + 2.2, zf - PDO))
    bw = 2 * XC / NB
    for kb in range(NB):
        xa_ = -XC + kb * bw
        m.box('building', xa_, xa_ + 0.9, yb0, yt - 1.0, zf - 0.6, zf)          # pilaster
        m.quad('glass', (xa_ + 0.9, yb0 + 2.5, zf - PDG), (xa_ + bw, yb0 + 2.5, zf - PDG), (xa_ + bw, yt - 3.5, zf - PDG), (xa_ + 0.9, yt - 3.5, zf - PDG))
        m.quad('building', (xa_ + 0.9, yb0, zf), (xa_ + bw, yb0, zf), (xa_ + bw, yb0 + 2.5, zf), (xa_ + 0.9, yb0 + 2.5, zf))
        m.quad('building', (xa_ + 0.9, yt - 3.5, zf), (xa_ + bw, yt - 3.5, zf), (xa_ + bw, yt - 1.0, zf), (xa_ + 0.9, yt - 1.0, zf))
        for yy in (yb0 + 7.4, yb0 + 12.0):            # floor spandrels across the glass
            m.quad('building', (xa_ + 0.9, yy, zf - PDS), (xa_ + bw, yy, zf - PDS), (xa_ + bw, yy + 0.6, zf - PDS), (xa_ + 0.9, yy + 0.6, zf - PDS))
    m.box('building', XC, XC + 0.9, yb0, yt - 1.0, zf - 0.6, zf)
    # back windows (facing the parking lot)
    for yy in (yb0 + 4.0, yb0 + 9.0, yb0 + 14.0):
        for xx in np.arange(-X + 4, X - 3, 6.0):
            m.quad('dark', (xx, yy, z1 + PDO), (xx + 2.2, yy, z1 + PDO), (xx + 2.2, yy + 2.6, z1 + PDO), (xx, yy + 2.6, z1 + PDO))
    p['_PD_TOP'] = yt

    # ---------------- stadium field: our ground inside the walls (fan of the stand-front loop),
    # SF42: with the game field (field + 6 ft white border, drawn by the game) cut out -- the stadium
    # field must never cover the game field, or the yard lines disappear in game
    gf = p.get('GAME_FIELD')
    for i in (range(n - 1) if p.get('STADIUM_FIELD_INSIDE') else ()):   # SF43: none inside the wall
        a, b = pts[i][0], pts[i + 1][0]
        tri = [np.array([0.0, -0.02, 0.0]), np.array([b[0], -0.02, b[1]]), np.array([a[0], -0.02, a[1]])]
        for poly in (outside_rect(tri, gf) if gf else [tri]):
            for j in range(1, len(poly) - 1):
                m.tri('grass', tuple(poly[0]), tuple(poly[j]), tuple(poly[j + 1]))

    # ---------------- red field-level box seats in front of the south arc
    # (2001 aerial: a low block between the end zone and the curved stand front)
    sb_ = p['SBOX']
    def arc_x(z):          # half-width of the south front ellipse at depth z
        q = 1 - ((z - p['S_FRONT_CZ']) / p['S_FRONT_B']) ** 2
        return p['FRONT_X'] * math.sqrt(max(q, 0.0))
    nrow = sb_['rows'] if p.get('SBOX_ON', True) else 0     # SF28: off (user)
    gaps = [(tx - w / 2 - 1.0, tx + w / 2 + 1.0) for tx, tz, w, nr in p.get('FIELD_TUNNELS', []) if tz < -60]
    for k in range(nrow):
        za = sb_['z0'] - k * sb_['tread']; zb = za - sb_['tread']
        if zb < -p['FRONT_S'] + 0.8:
            break
        hx = min(arc_x(zb), arc_x(za)) - 1.0
        if hx < 2.0:
            break
        yk = sb_['y0'] + (sb_['y1'] - sb_['y0']) * k / max(nrow - 1, 1)
        yp = 0.0 if k == 0 else sb_['y0'] + (sb_['y1'] - sb_['y0']) * (k - 1) / max(nrow - 1, 1)
        def cut(spans):
            out = []
            for a_, b_ in spans:
                for g0, g1 in gaps:
                    pass
                pieces = [(a_, b_)]
                for g0, g1 in gaps:
                    nxt = []
                    for c0, c1 in pieces:
                        if g1 <= c0 or g0 >= c1:
                            nxt.append((c0, c1))
                        else:
                            if g0 > c0: nxt.append((c0, g0))
                            if g1 < c1: nxt.append((g1, c1))
                    pieces = nxt
                out += [q for q in pieces if q[1] - q[0] > 0.3]
            return out
        for x0_, x1_ in cut([(-hx, hx)]):
            m.quad('concrete', (x0_, yp, za), (x1_, yp, za), (x1_, yk, za), (x0_, yk, za))
            m.quad('slope', (x0_, yk, za), (x1_, yk, za), (x1_, yk, zb), (x0_, yk, zb))
            m.uvs.setdefault('slope', []).extend([(0, 0), ((x1_ - x0_) / 30, 0), ((x1_ - x0_) / 30, 0.25), (0, 0.25)])
            for g0, g1 in gaps:   # side faces at the walkway
                for xe in (g0, g1):
                    if x0_ - 0.01 <= xe <= x1_ + 0.01:
                        m.quad('concrete', (xe, 0, za), (xe, 0, zb), (xe, yk, zb), (xe, yk, za))
        for g0, g1 in gaps:
            m.quad('concrete', (g0, 0.01, za), (g1, 0.01, za), (g1, 0.01, zb), (g0, 0.01, zb))
        for x0_, x1_ in cut([(-hx + 0.0, -0.6), (0.6, hx)]):
            zs, zf = za - sb_['tread'] * 0.82, za - sb_['tread'] * 0.37
            m.quad('seat_red', (x0_, yk + 0.42, zf), (x1_, yk + 0.42, zf), (x1_, yk + 0.42, zs), (x0_, yk + 0.42, zs))
            m.quad('seat_red', (x0_, yk + 0.42, zs), (x1_, yk + 0.42, zs), (x1_, yk + 0.92, zs), (x0_, yk + 0.92, zs))
            seat_count += (x1_ - x0_) / 0.5
    if nrow:
        m.quad('wall', (-arc_x(sb_['z0']) + 1, 0, sb_['z0'] + 0.01), (arc_x(sb_['z0']) - 1, 0, sb_['z0'] + 0.01),
               (arc_x(sb_['z0']) - 1, 1.0, sb_['z0'] + 0.01), (-arc_x(sb_['z0']) + 1, 1.0, sb_['z0'] + 0.01))

    m.quad('field', (-p['FIELD_W'] / 2 - 1.83, 0.0, -p['FIELD_L'] / 2 - 1.83), (p['FIELD_W'] / 2 + 1.83, 0.0, -p['FIELD_L'] / 2 - 1.83),
           (p['FIELD_W'] / 2 + 1.83, 0.0, p['FIELD_L'] / 2 + 1.83), (-p['FIELD_W'] / 2 - 1.83, 0.0, p['FIELD_L'] / 2 + 1.83))

    p['_SEATS'] = int(seat_count)
    p['_SEAT_SPANS'] = SEAT_SPANS
    return m


if __name__ == '__main__':
    m = build()
    arr = m.arrays()
    tot = 0
    for k, (v, i) in sorted(arr.items()):
        print(f'{k:12s} {len(v):7d} verts {len(i) // 3:7d} tris')
        tot += len(v)
    print('total verts', tot, ' seats ~', P['_SEATS'], ' rim', round(P['_YTOP'], 2),
          ' colonnade top', round(P['_LIGHT_Y'], 2), ' pavilion top', round(P['_PAV_TOP'], 2))
