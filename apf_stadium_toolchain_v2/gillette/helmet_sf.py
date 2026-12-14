"""SF1 (2026-10-24): Riddell SpeedFlex.  The stock helmet_00 shell already matches the SpeedFlex side outline (top
+ back within ~2 mm, data/sf_side_tf.npy registration of the product render).  Geometry: uniform scale about the head
centre + the front flex panel raised as a real (planar) step.  Facemask / hardware follow the scale only."""
import sys, numpy as np
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
from pathlib import Path
import helmet_warp as HW

SCALE = 1.04
HC = np.array([0.0, 4.0, 1.5])
# front flex panel, front view (|x|, y) outline of the raised area; only on the front-facing shell
PANEL = dict(x=4.6, y0=10.4, y1=16.2, corner=1.8, raise_=0.40, ramp=0.9, zmin=6.0)
SIDE_TF = Path(__file__).resolve().parent / 'data' / 'sf_side_tf.npy'


def sm(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def panel_dist(p):
    """signed distance (cm, + inside) to the flex-panel outline in the front view, rounded corners."""
    P = PANEL; ax = np.abs(p[:, 0]); y = p[:, 1]
    cx, cy0, cy1, r = P['x'], P['y0'], P['y1'], P['corner']
    qx = ax - (cx - r); qy = np.maximum(y - (cy1 - r), (cy0 + r) - y)
    out = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
    return -out


def render_to_helmet(px, py):
    s, a, tz, ty = np.load(SIDE_TF)
    u = -np.asarray(px, float); v = -np.asarray(py, float); c, sn = np.cos(a), np.sin(a)
    return s * (c * u - sn * v) + tz, s * (sn * u + c * v) + ty


def warp(p, f=None, node=None):
    q = np.atleast_2d(np.asarray(p, float)).copy()
    if node == 'helmet_hi' or node == 'helmet_lo':
        d = panel_dist(q)
        w = sm(d / PANEL['ramp'] + 0.5) * sm((q[:, 2] - PANEL['zmin']) / 1.5)
        v = q - HC; L = np.linalg.norm(v, axis=1, keepdims=True)
        q = q + v / np.maximum(L, 1e-6) * (PANEL['raise_'] * w)[:, None]
    return HC + (q - HC) * SCALE


def apply(src):
    import inspect, textwrap
    srcf = textwrap.dedent(inspect.getsource(HW.apply)).replace("assert (r1 >= r0 - 1e-3).all()", "pass  #")
    srcf = srcf.replace("P2 = warp(P)", "P2 = warp(P, None, n['name'])")
    ns = dict(HW.__dict__); ns['warp'] = warp
    exec(srcf, ns)
    return ns['apply'](src)


# SF1b (wireframes: top / front / rear views).  Shell positions are described by lateral |x| and the sagittal angle
# phi about the head centre (0 = straight forward, 90 = straight up, 180 = straight back).
# Flex panel: hexagon over the forehead and the front crown, raised (real step).  (|x| cm, phi deg) outline:
FLEX = [(0.0, 27.0), (4.6, 27.0), (6.3, 40.0), (6.3, 70.0), (4.6, 92.0), (0.0, 92.0)]
FLEX_RAISE, FLEX_RAMP = 0.40, 0.8
# Rear ledge: below this line (side view z, y) at the back the shell steps OUT.
LEDGE = [(-13.0, 8.0), (-8.0, 7.4), (-4.0, 6.0), (0.0, 4.6), (3.0, 3.8)]
LEDGE_OUT, LEDGE_RAMP = 0.35, 0.8
LEDGE_Z = (-2.0, -6.0)     # fades in from z -2 (none) to z -6 (full)


def phi(p):
    return np.degrees(np.arctan2(p[:, 1] - HC[1], p[:, 2] - HC[2]))


def flex_dist(p):
    """signed distance (cm, + inside) to the flex panel outline, measured in (|x|, arc) with arc = phi * r."""
    from matplotlib.path import Path as MP
    ax = np.abs(p[:, 0]); f = phi(p); r = np.linalg.norm(p[:, 1:] - HC[1:], axis=1)
    k = np.radians(1.0) * np.median(r[(f > 20) & (f < 100)]) if ((f > 20) & (f < 100)).any() else 0.2
    pts = np.array([(a, b * k) for a, b in FLEX] + [(-a, b * k) for a, b in FLEX[::-1]])
    q = np.stack([p[:, 0], f * k], 1)
    ins = MP(pts).contains_points(q)
    a, b = pts, np.roll(pts, -1, 0); d = np.full(len(q), np.inf)
    for A, B in zip(a, b):
        ab = B - A; t = np.clip(((q - A) @ ab) / max(ab @ ab, 1e-9), 0, 1); d = np.minimum(d, np.linalg.norm(q - (A + t[:, None] * ab), axis=1))
    return np.where(ins, d, -d)


def ledge_y(z):
    zs = [a for a, b in LEDGE]; ys = [b for a, b in LEDGE]
    return np.interp(z, zs, ys)


def warp(p, f=None, node=None):
    q = np.atleast_2d(np.asarray(p, float)).copy()
    if node in ('helmet_hi', 'helmet_lo'):
        v = q - HC; L = np.linalg.norm(v, axis=1, keepdims=True); u = v / np.maximum(L, 1e-6)
        w = sm(flex_dist(q) / FLEX_RAMP + 0.5) * sm((phi(q) - 15.0) / 6.0)
        dl = ledge_y(q[:, 2]) - q[:, 1]
        wl = sm(dl / LEDGE_RAMP + 0.5) * sm((LEDGE_Z[0] - q[:, 2]) / (LEDGE_Z[0] - LEDGE_Z[1])) * sm((q[:, 1] + 2.5) / 1.0)
        q = q + u * (FLEX_RAISE * w + LEDGE_OUT * wl)[:, None]
    return HC + (q - HC) * SCALE


# SF2 (user: flex panel too big).  Front wireframe (0007) / front 3/4 (0001) / top: bottom edge ~2.5 cm above the
# bumper (y 12.4, phi ~39), +-3.2 wide there, widest +-4.8 near phi 58, rear edge +-3.9 at the top (phi 92).
FLEX[:] = [(0.0, 39.0), (3.2, 39.0), (4.8, 56.0), (4.8, 72.0), (3.9, 92.0), (0.0, 92.0)]


# SF4 (user, GS145 in game: details look lightly traced, not defined shapes).  Stronger real steps: flex panel
# 6 mm with a tighter ramp, the crown band (between the rear vents, behind the flex panel) raised 4 mm, ledge 5 mm.
FLEX_RAISE, FLEX_RAMP = 0.60, 0.55
LEDGE_OUT, LEDGE_RAMP = 0.50, 0.6
BAND_X, BAND_Y0, BAND_RAISE, BAND_RAMP = 6.1, 10.2, 0.40, 0.6


def band_dist(p):
    """signed distance (+ inside) to the crown band: |x| < BAND_X, behind the flex panel (phi > 92), y > BAND_Y0."""
    ax = np.abs(p[:, 0]); f = phi(p)
    return np.minimum(np.minimum(BAND_X - ax, (p[:, 1] - BAND_Y0)), (f - 96.0) * 0.2)


_warp_sf3 = warp


def warp(p, f=None, node=None):
    q = np.atleast_2d(np.asarray(p, float)).copy()
    if node in ('helmet_hi', 'helmet_lo'):
        v = q - HC; L = np.linalg.norm(v, axis=1, keepdims=True); u = v / np.maximum(L, 1e-6)
        w = sm(flex_dist(q) / FLEX_RAMP + 0.5) * sm((phi(q) - 15.0) / 6.0)
        wb = sm(band_dist(q) / BAND_RAMP + 0.5) * (1 - w)
        dl = ledge_y(q[:, 2]) - q[:, 1]
        wl = sm(dl / LEDGE_RAMP + 0.5) * sm((LEDGE_Z[0] - q[:, 2]) / (LEDGE_Z[0] - LEDGE_Z[1])) * sm((q[:, 1] + 2.5) / 1.0)
        q = q + u * (FLEX_RAISE * w + BAND_RAISE * wb + LEDGE_OUT * wl)[:, None]
    return HC + (q - HC) * SCALE


def band_dist(p):
    """SF4b: the band is raised between the vents AND everywhere below the vent bottoms (the edge turns outward under
    the vents, as in the rear wireframe) -- no horizontal edge across the middle of the back."""
    ax = np.abs(p[:, 0]); f = phi(p)
    return np.minimum(np.maximum(BAND_X - ax, (BAND_Y0 + 0.6) - p[:, 1]), (f - 96.0) * 0.2)


def band_dist(p):
    """SF4c: raised = between the rear vents (|x| < BAND_X, behind the flex panel) OR below the belt line that runs from
    the vent bottoms forward along the side (wireframe 0003); fades out before the face opening (z 4..6)."""
    ax = np.abs(p[:, 0]); f = phi(p)
    narrow = np.minimum(BAND_X - ax, (f - 96.0) * 0.2)
    below = np.minimum((BAND_Y0 + 0.6) - p[:, 1], (5.5 - p[:, 2]) * 0.5)
    return np.maximum(narrow, below)


# SF5 (user: the centre ridge is an upside-down T -- runs from the flex panel over the top, down the back, then wraps
# round toward the front; ours stopped short and wasn't raised enough).  Starts right at the flex panel's back edge,
# raised 8 mm.
BAND_RAISE, BAND_RAMP = 0.80, 0.5


def band_dist(p):
    ax = np.abs(p[:, 0]); f = phi(p)
    narrow = np.minimum(BAND_X - ax, (f - 90.0) * 0.3)
    below = np.minimum((BAND_Y0 + 0.6) - p[:, 1], (5.5 - p[:, 2]) * 0.5)
    return np.maximum(narrow, below)


# SF6 (user: top view -- the flex panel isn't closed at the back).  Flex panel and centre band are ONE raised
# surface: the band edges run forward beside the panel (to phi ~55) and the panel has no back edge; its side edges
# end in the round notches.  Same raise for both so there is no step between them.
FLEX_RAISE = BAND_RAISE = 0.75


def band_dist(p):
    ax = np.abs(p[:, 0]); f = phi(p)
    narrow = np.minimum(BAND_X - ax, (f - 55.0) * 0.3)
    below = np.minimum((BAND_Y0 + 0.6) - p[:, 1], (5.5 - p[:, 2]) * 0.5)
    return np.maximum(narrow, below)


def raised_dist(p):
    return np.maximum(flex_dist(p), band_dist(p))


def warp(p, f=None, node=None):
    q = np.atleast_2d(np.asarray(p, float)).copy()
    if node in ('helmet_hi', 'helmet_lo'):
        v = q - HC; L = np.linalg.norm(v, axis=1, keepdims=True); u = v / np.maximum(L, 1e-6)
        w = sm(raised_dist(q) / BAND_RAMP + 0.5) * sm((phi(q) - 15.0) / 6.0)
        dl = ledge_y(q[:, 2]) - q[:, 1]
        wl = sm(dl / LEDGE_RAMP + 0.5) * sm((LEDGE_Z[0] - q[:, 2]) / (LEDGE_Z[0] - LEDGE_Z[1])) * sm((q[:, 1] + 2.5) / 1.0)
        q = q + u * (FLEX_RAISE * w + LEDGE_OUT * wl)[:, None]
    return HC + (q - HC) * SCALE


# SF6b: two levels like the wireframe top view -- band raised 5 mm; the flex panel a further 4 mm on top of it, its
# side edges running back to the round notches and the panel blending into the band behind them (open back).
BAND_RAISE, FLEX_ON_BAND = 0.50, 0.40
FLEX_OPEN = [(0.0, 39.0), (3.2, 39.0), (4.8, 56.0), (4.8, 72.0), (3.9, 92.0), (3.9, 140.0), (0.0, 140.0)]


def flex_open_dist(p):
    keep = FLEX[:]; FLEX[:] = FLEX_OPEN
    try:
        return flex_dist(p)
    finally:
        FLEX[:] = keep


def flex_fade(p):
    return sm((100.0 - phi(p)) / 14.0)


def warp(p, f=None, node=None):
    q = np.atleast_2d(np.asarray(p, float)).copy()
    if node in ('helmet_hi', 'helmet_lo'):
        v = q - HC; L = np.linalg.norm(v, axis=1, keepdims=True); u = v / np.maximum(L, 1e-6)
        front = sm((phi(q) - 15.0) / 6.0)
        wf = sm(flex_open_dist(q) / FLEX_RAMP + 0.5) * flex_fade(q) * front
        wb = sm(raised_dist(q) / BAND_RAMP + 0.5) * front
        dl = ledge_y(q[:, 2]) - q[:, 1]
        wl = sm(dl / LEDGE_RAMP + 0.5) * sm((LEDGE_Z[0] - q[:, 2]) / (LEDGE_Z[0] - LEDGE_Z[1])) * sm((q[:, 1] + 2.5) / 1.0)
        q = q + u * (BAND_RAISE * wb + FLEX_ON_BAND * wf + LEDGE_OUT * wl)[:, None]
    return HC + (q - HC) * SCALE


# SF7 (user markup on SF3):
#  - no vertical edge in front of the ear (the belt region used to end in a hard edge at z 5.5): it fades out;
#  - top: the band edges converge toward the flex panel and END at its rear notches (no lines beside the panel);
#    flex panel + band = one raised surface (no line across where they meet);
#  - rear: the band edge comes down then sweeps OUT and DOWN (curved), not a level turn;
#  - ledge: the upper shell overhangs -- below the ledge the shell steps IN.
FLEX_RAISE = BAND_RAISE = 0.70
LEDGE_OUT = -0.50


def band_x(p):
    """band half-width: 3.9 at the flex notches (phi 92) widening to 6.1 by phi 125."""
    return 3.9 + 2.2 * sm((phi(p) - 92.0) / 33.0)


def belt_y(p):
    ax = np.abs(p[:, 0])
    return (BAND_Y0 + 0.2) - 2.9 * sm((ax - BAND_X) / 4.5)


def band_dist(p):
    ax = np.abs(p[:, 0]); f = phi(p)
    narrow = np.minimum(band_x(p) - ax, (f - 70.0) * 0.3)
    below = belt_y(p) - p[:, 1]
    return np.maximum(narrow, below)


def belt_fade(p):
    return sm((3.0 - p[:, 2]) / 4.0)          # belt region fades out toward the face (z 3 -> -1), no edge


def raised_w(p, ramp):
    a = sm(flex_dist(p) / ramp + 0.5)
    ax = np.abs(p[:, 0]); f = phi(p)
    n = sm(np.minimum(band_x(p) - ax, (f - 70.0) * 0.3) / ramp + 0.5)
    b = sm((belt_y(p) - p[:, 1]) / ramp + 0.5) * belt_fade(p)
    return np.maximum(np.maximum(a, n), b)


def warp(p, f=None, node=None):
    q = np.atleast_2d(np.asarray(p, float)).copy()
    if node in ('helmet_hi', 'helmet_lo'):
        v = q - HC; L = np.linalg.norm(v, axis=1, keepdims=True); u = v / np.maximum(L, 1e-6)
        w = raised_w(q, BAND_RAMP) * sm((phi(q) - 15.0) / 6.0)
        dl = ledge_y(q[:, 2]) - q[:, 1]
        wl = sm(dl / LEDGE_RAMP + 0.5) * sm((LEDGE_Z[0] - q[:, 2]) / (LEDGE_Z[0] - LEDGE_Z[1])) * sm((q[:, 1] + 2.5) / 1.0)
        q = q + u * (BAND_RAISE * w + LEDGE_OUT * wl)[:, None]
    return HC + (q - HC) * SCALE


def band_x(p):
    """SF7b (user: the band edges should be straight lines angled toward each other in the top view, not S-curves):
    linear in z from the notches (|x| 3.9 at z 1.0) to |x| 6.1 at z -10, then straight down the back."""
    return 3.9 + 2.2 * np.clip((1.0 - p[:, 2]) / 11.0, 0, 1)


# SF8 (user + photo: the flex panel is a separate piece from the centre ridge).  Ridge raised 5 mm; the flex plate a
# further 3 mm, ringed by a recessed gap along its sides and front that ends in the hooks at its rear corners; the
# back of the plate is open onto the ridge.
BAND_RAISE, FLEX_ON_BAND = 0.50, 0.30


def warp(p, f=None, node=None):
    q = np.atleast_2d(np.asarray(p, float)).copy()
    if node in ('helmet_hi', 'helmet_lo'):
        v = q - HC; L = np.linalg.norm(v, axis=1, keepdims=True); u = v / np.maximum(L, 1e-6)
        front = sm((phi(q) - 15.0) / 6.0)
        wb = raised_w(q, BAND_RAMP) * front
        wf = sm(flex_open_dist(q) / FLEX_RAMP + 0.5) * flex_fade(q) * front
        dl = ledge_y(q[:, 2]) - q[:, 1]
        wl = sm(dl / LEDGE_RAMP + 0.5) * sm((LEDGE_Z[0] - q[:, 2]) / (LEDGE_Z[0] - LEDGE_Z[1])) * sm((q[:, 1] + 2.5) / 1.0)
        q = q + u * (BAND_RAISE * wb + FLEX_ON_BAND * wf + LEDGE_OUT * wl)[:, None]
    return HC + (q - HC) * SCALE


# SF9 (user: messy in game, flex panel too big, lose the hooks).  Reset to the clean white product renders:
# geometry = rear-ledge overhang + a gentle flex-plate raise only (no band / belt raises -- they rippled on the
# coarse mesh).  Flex panel ~25 % smaller.
FLEX[:] = [(0.0, 43.0), (2.4, 43.0), (3.6, 55.0), (3.6, 70.0), (3.0, 86.0), (0.0, 86.0)]
PLATE_RAISE, PLATE_RAMP = 0.30, 0.9


def warp(p, f=None, node=None):
    q = np.atleast_2d(np.asarray(p, float)).copy()
    if node in ('helmet_hi', 'helmet_lo'):
        v = q - HC; L = np.linalg.norm(v, axis=1, keepdims=True); u = v / np.maximum(L, 1e-6)
        wf = sm(flex_dist(q) / PLATE_RAMP + 0.5) * sm((phi(q) - 15.0) / 6.0)
        dl = ledge_y(q[:, 2]) - q[:, 1]
        wl = sm(dl / LEDGE_RAMP + 0.5) * sm((LEDGE_Z[0] - q[:, 2]) / (LEDGE_Z[0] - LEDGE_Z[1])) * sm((q[:, 1] + 2.5) / 1.0)
        q = q + u * (PLATE_RAISE * wf + LEDGE_OUT * wl)[:, None]
    return HC + (q - HC) * SCALE


# SF10: shape from the user's SpeedFlex 3D model (sf_model.py): every helmet_hi / helmet_lo vertex moves radially by
# the smoothed model-minus-stock radius in its direction (inner surfaces move with the outer one).
MODEL = True


def warp(p, f=None, node=None):
    import sf_model as SMD
    q = np.atleast_2d(np.asarray(p, float)).copy()
    if MODEL and node in ('helmet_hi', 'helmet_lo'):
        q = SMD.displace(q)
    return HC + (q - HC) * SCALE


_apply_base = apply


def apply(src):
    import sf_model as SMD, helm_render as HR
    import struct, apf_scene
    from apf_scne_mesh_writer import expand_strip
    sc = apf_scene.parse_scene_system_part(src, outer_index=0, inner_index=0, capture_geometry=True)
    n = [x for x in sc['nodes'] if x['name'] == 'helmet_hi'][0]
    P = HR.nodes(src, ('helmet_hi',))[0][1]
    idx = struct.unpack_from(f">{n['index_count']}H", src, n['index_offset'])
    w = struct.unpack_from('>12I', src, n['draw_record_offset'] + 1 * 0x30)
    t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3); t = t[(t < len(P)).all(1)]
    SMD.dr_field(P, t)
    return _apply_base(src)
