"""NB45: paint Schutt F7 shell details (panel steps, vent slots) into the helmet normal maps (all 24 stripe styles)
and the shared helmet_00 occlusion map.  Features are defined in 3D on the F7-warped shell and baked through the
shell's UVs (draw 1 of helmet_hi)."""
import sys, struct
import numpy as np
sys.path[:0] = ['.', '../tc/apf_stadium_toolchain/tools']
import apf_scene
from apf_scne_mesh_writer import expand_strip

def shell(d, draw=1):
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0, capture_geometry=True)
    n = [x for x in sc['nodes'] if x['name'] == 'helmet_hi'][0]; m = n['meshes'][0]; st = m['streams'][0]
    V = m['vertex_count']; S = st['stride']; decl = {x['indexed_semantic']: x for x in n['vertex_declarations']}
    raw = np.frombuffer(d, np.uint8, V * S, st['start']).reshape(V, S)
    col = lambda o: np.ascontiguousarray(raw[:, o:o + 8]).view('>i2').astype(float)
    pd = decl['POSITION0']
    P = np.array(pd['vector_10'][:3]) + col(pd['byte_offset'])[:, :3] / 32767 * np.array(pd['vector_20'][:3])
    Nv = col(decl['NORMAL0']['byte_offset']); Tv = col(decl['TANGENT0']['byte_offset'])
    UV = np.stack([Nv[:, 3], Tv[:, 3]], 1) / 16384
    idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset'])
    w = struct.unpack_from('>12I', d, n['draw_record_offset'] + draw * 0x30)
    t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3); t = t[(t < V).all(1)]
    return P, Nv[:, :3] / 32767, Tv[:, :3] / 32767, UV, t


def raster_uv(P, N, UV, tris, R=1024):
    """per texel: 3D position, normal (interpolated), mask."""
    pos = np.full((R, R, 3), np.nan); nor = np.zeros((R, R, 3))
    for tri in tris:
        uv = UV[tri] * R
        x0, x1 = int(max(0, np.floor(uv[:, 0].min()))), int(min(R - 1, np.ceil(uv[:, 0].max())))
        y0, y1 = int(max(0, np.floor(uv[:, 1].min()))), int(min(R - 1, np.ceil(uv[:, 1].max())))
        if x1 < x0 or y1 < y0: continue
        A = np.array([[uv[1, 0] - uv[0, 0], uv[2, 0] - uv[0, 0]], [uv[1, 1] - uv[0, 1], uv[2, 1] - uv[0, 1]]])
        if abs(np.linalg.det(A)) < 1e-9: continue
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        b = np.linalg.inv(A) @ np.stack([xx.ravel() + 0.5 - uv[0, 0], yy.ravel() + 0.5 - uv[0, 1]])
        l1, l2 = b; l0 = 1 - l1 - l2; ins = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        px, py = xx.ravel()[ins], yy.ravel()[ins]
        L = np.stack([l0[ins], l1[ins], l2[ins]], 1)
        pos[py, px] = L @ P[tri]; nor[py, px] = L @ N[tri]
    return pos, nor


def sm(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def seg_dist(p, a, b):
    a = np.asarray(a, float); b = np.asarray(b, float); ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)


def poly_dist(p, pts):
    return np.min([seg_dist(p, pts[i], pts[i + 1]) for i in range(len(pts) - 1)], axis=0)


# side profile (z, y), front = +z; mirrored on both sides
CHEVRON = [(15.5, 8.6), (4.0, 10.6), (-5.0, 9.6), (-11.0, 3.6), (-15.0, 1.4)]
SIDE_SLOTS = [((6.0, 13.2), (-1.0, 14.8), 0.55), ((-6.5, 11.8), (-11.0, 8.6), 0.55), ((3.4, 4.6), (2.8, 1.2), 0.45)]
# top view (x, z)
TOP_SLOTS = [((4.8, 9.0), (5.4, 1.5), 0.5), ((-4.8, 9.0), (-5.4, 1.5), 0.5)]
GROOVE_D, GROOVE_W, STEP_H, SLOT_D = 0.10, 0.22, 0.12, 0.35


def features(pos, nor):
    """height (cm) and occlusion factor per texel."""
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]
    x, y, z = p.T; ax = np.abs(x)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    ws = sm((ax - 5.5) / 2.0) * sm((y + 6.0) / 2.0)          # sides (not the crown, not under the chin)
    zy = np.stack([z, y], 1)
    # chevron: groove + raised lower panel
    dch = poly_dist(zy, CHEVRON)
    yline = np.interp(-z, [-c[0] for c in CHEVRON], [c[1] for c in CHEVRON])
    below = sm((yline - y) / 0.25)
    h += ws * (STEP_H * below - GROOVE_D * np.exp(-(dch / GROOVE_W) ** 2))
    occ *= 1 - ws * 0.22 * np.exp(-(dch / (GROOVE_W * 1.5)) ** 2)
    for a, b, r in SIDE_SLOTS:
        dd = seg_dist(zy, a, b); inside = sm((r - dd) / 0.18)
        h -= ws * SLOT_D * inside; occ *= 1 - ws * 0.7 * inside
    wt = sm((y - 13.0) / 2.0)
    xz = np.stack([x, z], 1)
    # crown centre panel outline: |x| = 3.6 back of z 8, closing to a point at z 13.5
    half = np.where(z < 8.0, 3.6, 3.6 * np.clip((13.5 - z) / 5.5, 0, 1))
    dpan = np.abs(ax - half); dpan = np.where(z < 13.5, dpan, np.hypot(ax, z - 13.5))
    h += wt * (0.08 * sm((half - ax) / 0.25) - GROOVE_D * np.exp(-(dpan / GROOVE_W) ** 2))
    occ *= 1 - wt * 0.2 * np.exp(-(dpan / (GROOVE_W * 1.5)) ** 2)
    for a, b, r in TOP_SLOTS:
        dd = seg_dist(xz, a, b); inside = sm((r - dd) / 0.18)
        h -= wt * SLOT_D * inside; occ *= 1 - wt * 0.7 * inside
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok


def slopes(H, pos, ok):
    """tangent-space slopes: t = +u, b = N x T = -v."""
    def d(a, axis):
        return np.roll(a, -1, axis) - np.roll(a, 1, axis)
    du = np.linalg.norm(np.nan_to_num(d(pos, 1)), axis=-1); dv = np.linalg.norm(np.nan_to_num(d(pos, 0)), axis=-1)
    good = ok & np.roll(ok, 1, 1) & np.roll(ok, -1, 1) & np.roll(ok, 1, 0) & np.roll(ok, -1, 0) & (du > 1e-4) & (dv > 1e-4)
    st = np.where(good, d(H, 1) / np.maximum(du, 1e-4), 0); sb = np.where(good, -d(H, 0) / np.maximum(dv, 1e-4), 0)
    return np.clip(st, -1.5, 1.5), np.clip(sb, -1.5, 1.5)


def apply_normal(img, st, sb, gain=1.0, flat=None):
    a = np.asarray(img.convert('RGBA')).astype(np.float32)
    R = a.shape[0]
    if flat is not None:          # NB51: stock relief (centre stripe, old rim flare) removed on the shell
        import cv2
        fm = cv2.resize(flat.astype(np.uint8), a.shape[1::-1], interpolation=cv2.INTER_NEAREST) > 0
        a[..., 0] = np.where(fm, 127.5, a[..., 0]); a[..., 1] = np.where(fm, 127.5, a[..., 1])
    if st.shape[0] != R:
        import cv2
        st = cv2.resize(st.astype(np.float32), a.shape[1::-1]); sb = cv2.resize(sb.astype(np.float32), a.shape[1::-1])
    nx = a[..., 0] / 127.5 - 1; ny = a[..., 1] / 127.5 - 1
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0.05, 1))
    vx = nx / nz - gain * st; vy = ny / nz - gain * sb
    L = np.sqrt(vx * vx + vy * vy + 1)
    a[..., 0] = np.clip((vx / L + 1) * 127.5, 0, 255); a[..., 1] = np.clip((vy / L + 1) * 127.5, 0, 255)
    from PIL import Image
    return Image.fromarray(a.astype(np.uint8), 'RGBA')


# NB46: features traced on the F7 Pro photo (2d25bb06...png, front = left), mapped with helmet_fit.photo_to_helmet
PH_PANEL = [(150, 423), (353, 423), (560, 352), (750, 298), (900, 262), (945, 252)]     # side panel upper step
PH_BAND = [(150, 360), (330, 360), (470, 318)]                                          # brow band step
PH_SLOTS = [((447, 387), (617, 273), 9), ((300, 240), (393, 180), 8), ((807, 463), (900, 380), 8),
            ((720, 557), (730, 655), 9)]
PH_TOPSLOT = [((533, 127), (700, 133), 8)]
PH_OPEN = [(660, 613), (533, 733), (567, 757), (597, 757), (660, 700), (670, 613)]


def features_photo(pos, nor, tf):
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]; x, y, z = p.T; ax = np.abs(x)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    side = np.clip((ax - 4.0) / 2.5, 0, 1); side = side * side * (3 - 2 * side)
    zy = np.stack([z, y], 1)
    def poly(pts):
        Z, Y = tf([a for a, b in pts], [b for a, b in pts]); return list(zip(Z, Y))
    def step(pts, hgt):
        P_ = poly(pts); dd = poly_dist(zy, P_)
        yl = np.interp(-z, [-a for a, b in P_], [b for a, b in P_])
        return hgt * sm((yl - y) / 0.25), dd
    for pts, hg in ((PH_PANEL, STEP_H), (PH_BAND, STEP_H * 0.8)):
        st_, dd = step(pts, hg)
        h += side * (st_ - GROOVE_D * np.exp(-(dd / GROOVE_W) ** 2)); occ *= 1 - side * 0.22 * np.exp(-(dd / (GROOVE_W * 1.5)) ** 2)
    s_cm = tf([0, 1], [0, 0]); px_cm = abs(s_cm[0][1] - s_cm[0][0])
    for (a, b, r) in PH_SLOTS:
        A_ = poly([a, b]); dd = seg_dist(zy, A_[0], A_[1]); rr = r * px_cm
        inside = sm((rr - dd) / 0.15); h -= side * SLOT_D * inside; occ *= 1 - side * 0.75 * inside
    from matplotlib.path import Path as MP
    O_ = poly(PH_OPEN); inside = MP(O_).contains_points(zy).astype(float)
    import scipy.ndimage as nd
    h -= side * SLOT_D * inside; occ *= 1 - side * 0.8 * inside
    top = np.clip((y - 12.0) / 2.0, 0, 1)
    for (a, b, r) in PH_TOPSLOT:
        A_ = poly([a, b]); zz = np.stack([z, y], 1)
        # crown slot: in profile it sits on the centre line -> use (z) span and |x| < 1.2
        za, zb = sorted([A_[0][0], A_[1][0]])
        inside = sm((1.1 - ax) / 0.3) * sm((z - za) / 0.3) * sm((zb - z) / 0.3) * top
        h -= SLOT_D * inside; occ *= 1 - 0.75 * inside
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok


# NB50: features traced on the flat Patriots F7 illustration (1dd0c31e...png, 800 px, front = right), mapped with
# helmet_fit.ill_to_helmet (the same transform as the fitted silhouette).  (px, py) polylines / polygons.
IL_SLITS = [  # (polyline, half-width cm, |x| threshold)
    ([(335, 64), (380, 64), (425, 68)], 0.22, 2.0),          # crown slit
    ([(487, 213), (520, 219), (548, 224)], 0.13, 4.0),       # front slot, thin lead-in
    ([(548, 222), (578, 209)], 0.36, 4.0),                   # front slot, open end
    ([(46, 290), (80, 314)], 0.24, 4.0),                     # rear slit
]
IL_VENT = [(258, 427), (276, 412), (398, 457), (393, 467), (330, 483)]   # big side vent (black)
IL_GROOVES = [
    [(510, 72), (532, 86), (565, 108), (600, 132), (626, 166), (645, 198)],   # front panel line
    [(28, 245), (100, 271), (190, 322), (272, 372)],                         # long diagonal crease from the back
    [(50, 440), (125, 470), (215, 520)],                                     # lower crease above the rear bumper
]
IL_GROOVE_D, IL_GROOVE_W, IL_SLOT_D = 0.12, 0.20, 0.35


def features_ill(pos, nor, tf):
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]; x, y, z = p.T; ax = np.abs(x)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    zy = np.stack([z, y], 1)
    def poly(pts):
        Z, Y = tf([a for a, b in pts], [b for a, b in pts]); return list(zip(Z, Y))
    def side(th):
        return sm((ax - th) / 2.0)
    for pts in IL_GROOVES:
        dd = poly_dist(zy, poly(pts)); g = np.exp(-(dd / IL_GROOVE_W) ** 2) * side(4.0)
        h -= IL_GROOVE_D * g; occ *= 1 - 0.30 * g
    for pts, r, th in IL_SLITS:
        dd = poly_dist(zy, poly(pts)); inside = sm((r - dd) / 0.12) * side(th)
        h -= IL_SLOT_D * inside; occ *= 1 - 0.85 * inside
    from matplotlib.path import Path as MP
    V = poly(IL_VENT); mp = MP(V)
    ins = mp.contains_points(zy).astype(float)
    dd = poly_dist(zy, V + [V[0]]); soft = np.where(ins > 0, sm(dd / 0.12), 0)
    inside = soft * side(4.0)
    h -= IL_SLOT_D * inside; occ *= 1 - 0.85 * inside
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok


# NB54 (user, GS132: add the front-top detail, back ledge more pronounced, side texture not like the real thing --
# the slot rims were cut so steeply in the normal map that they lit up as white streaks).  Slots are now dark
# (occlusion) with only a shallow bevel; grooves softer; the rear crease is a real step (geometry in helmet_fit +
# a crisp edge here); new front-centre slot above the brow and two long slots along the crown.
V2_SLOT_D, V2_SLOT_SOFT = 0.07, 0.10
V2_GROOVE_D, V2_GROOVE_W = 0.07, 0.28
V2_LEDGE_STEP, V2_LEDGE_SOFT = 0.18, 0.18
FRONT_SLOT = dict(y=12.9, half_x=2.4, half_h=0.22, zmin=7.0)            # front-centre slot above the brow bumper
TOP_SLOTS = dict(x=3.3, z0=-1.5, z1=7.5, half_w=0.26, ymin=14.0)      # two long crown slots either side of centre
TOP_PANEL = dict(half_x=2.9, z0=-6.0, z1=9.5, h=0.08)                 # raised centre strip between them


def features_v2(pos, nor, tf, ledge_px=None, ill_slots=True):
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]; x, y, z = p.T; ax = np.abs(x)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    zy = np.stack([z, y], 1)
    def poly(pts):
        Z, Y = tf([a for a, b in pts], [b for a, b in pts]); return list(zip(Z, Y))
    def side(th):
        return sm((ax - th) / 2.0)
    # grooves: front panel line and the lower crease (the rear crease becomes the ledge step below)
    for pts in (IL_GROOVES[0], IL_GROOVES[2]):
        dd = poly_dist(zy, poly(pts)); g = np.exp(-(dd / V2_GROOVE_W) ** 2) * side(4.0)
        h -= V2_GROOVE_D * g; occ *= 1 - 0.18 * g
    # rear ledge: crisp step along the crease, lower side down
    if ledge_px is not None:
        L = poly(ledge_px); Lz = np.array([a for a, b in L]); Ly = np.array([b for a, b in L]); o = np.argsort(Lz); Lz, Ly = Lz[o], Ly[o]
        slope = (Ly[1] - Ly[0]) / (Lz[1] - Lz[0])
        yl = np.where(z < Lz[0], Ly[0] + slope * (z - Lz[0]), np.interp(z, Lz, Ly))
        wz = sm((Lz[-1] + 1.0 - z) / 2.0)                     # fades out just past the front end of the crease
        below = sm((yl - y) / V2_LEDGE_SOFT + 0.5)
        h -= V2_LEDGE_STEP * below * wz
        edge = np.exp(-((yl - y) / 0.35) ** 2) * wz
        occ *= 1 - 0.25 * edge * (yl > y - 0.2)
    # slots from the illustration (dark, shallow)
    for pts, r, th in (IL_SLITS if ill_slots else []):
        dd = poly_dist(zy, poly(pts)); inside = sm((r - dd) / V2_SLOT_SOFT) * side(th)
        h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    from matplotlib.path import Path as MP
    V = poly(IL_VENT); ins = MP(V).contains_points(zy).astype(float) * ill_slots
    dd = poly_dist(zy, V + [V[0]]); inside = np.where(ins > 0, sm(dd / V2_SLOT_SOFT), 0) * side(4.0)
    h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    # front-centre slot (front view: x, y), front-facing surface only
    fs = FRONT_SLOT
    dx = np.maximum(ax - fs['half_x'], 0); dy = np.abs(y - fs['y'])
    dd = np.hypot(dx, np.maximum(dy - fs['half_h'], 0))
    inside = sm((0.12 - dd) / 0.12 + 0.5) * sm((z - fs['zmin']) / 1.5)
    h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    # crown: raised centre strip + two long slots (top view: x, z)
    TS_ON = ill_slots
    ts, tp = TOP_SLOTS, TOP_PANEL
    top = sm((y - ts['ymin']) / 1.5)
    strip = sm((tp['half_x'] - ax) / 0.2 + 0.5) * sm((z - tp['z0']) / 1.0) * sm((tp['z1'] - z) / 1.0)
    h += tp['h'] * strip * top
    dzs = np.maximum(np.maximum(ts['z0'] - z, z - ts['z1']), 0)
    dd = np.hypot(np.abs(ax - ts['x']), dzs)
    inside = sm((ts['half_w'] - dd) / 0.1 + 0.5) * top * TS_ON
    h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok


# NB55 (user, GS133: the sides need the raised / bevelled panels of the real helmet, creases much more pronounced).
# Layout traced on the clean side-view product render (353a6a41...png, front = right; px = crop + (140, 180)),
# mapped with helmet_fit.render_to_helmet.  Panel edges are real steps with a bevel + a dark corner (AO) on the low
# side; slots are dark with a shallow rim.
def _o(pts): return [(x + 140, y + 180) for x, y in pts]
R_SLOTS = [  # (polyline px, half-width px, |x| threshold cm)
    (_o([(565, 122), (635, 148)]), 6, 1.5),          # crown, front
    (_o([(360, 88), (430, 92)]), 6, 1.5),            # crown, rear
    (_o([(395, 226), (530, 291)]), 7, 3.0),          # upper side, inside the upper-band crease (NB57)
    (_o([(385, 323), (455, 358)]), 8, 3.0),          # mid side, inside its own crease (NB57)
    (_o([(160, 375), (235, 415)]), 7, 3.0),          # rear side, inside the mid-band crease (NB57)
    (_o([(302, 452), (318, 530)]), 7, 3.0),          # vertical slot by the ear opening
]
R_EAR = _o([(352, 488), (378, 486), (392, 556), (468, 576), (462, 602), (398, 598), (362, 580)])   # L-shaped opening
R_STEPS = [  # (polyline px from back to front, height cm: + = the side ABOVE / behind the line is raised)
    (_o([(230, 140), (330, 190), (420, 232), (560, 300), (605, 330), (760, 334)]), 0.40),   # upper band (crown panel)
    (_o([(80, 430), (250, 540), (400, 630), (470, 705), (530, 660), (585, 600), (600, 560)]), -0.40),  # lower jaw panel (V)
    (_o([(85, 330), (200, 390), (300, 445)]), 0.30),                                          # mid band, rear
    (_o([(350, 300), (490, 370)]), 0.25),                                                     # NB57: crease holding the mid slit
]
STEP_BEVEL, STEP_AO, STEP_AO_W = 0.16, 0.45, 0.30


def _signed_poly(p, pts):
    """distance to the polyline, side (+1 = left of travel = above for back->front), and how far the point lies
    beyond either end of the line (0 when it projects onto it)."""
    pts = np.asarray(pts, float); best = np.full(len(p), np.inf); sgn = np.ones(len(p))
    n = len(pts) - 1; beyond = np.zeros(len(p))
    for k, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
        ab = b - a; L2 = ab @ ab; t0 = ((p - a) @ ab) / L2; t = np.clip(t0, 0, 1); q = a + t[:, None] * ab
        d = np.linalg.norm(p - q, axis=1); cr = ab[0] * (p[:, 1] - a[1]) - ab[1] * (p[:, 0] - a[0])
        m = d < best; best[m] = d[m]; sgn[m] = np.where(cr[m] >= 0, 1.0, -1.0)
        L = np.sqrt(L2); bz = np.zeros(len(p))
        if k == 0: bz = np.maximum(bz, -t0 * L)
        if k == n - 1: bz = np.maximum(bz, (t0 - 1) * L)
        beyond[m] = bz[m]
    return best, sgn, beyond


def features_v3(pos, nor, tf_ill, tf_r, ledge_px=None):
    H0, O0, ok = features_v2(pos, nor, tf_ill, ledge_px, ill_slots=False)
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    def poly(pts):
        Z, Y = tf_r([a for a, b in pts], [b for a, b in pts]); return np.stack([Z, Y], 1)
    def side(th):
        return sm((ax - th) / 1.5)
    px_cm = np.hypot(*np.diff(np.stack(tf_r([0, 1], [0, 0]), 1), axis=0)[0])
    for pts, hgt in R_STEPS:
        P_ = poly(pts)
        # direction of travel in (z, y): back -> front = +z; 'above' = left of travel
        d, sg, bey = _signed_poly(zy, P_)
        hi = sm(sg * d / STEP_BEVEL + 0.5)                  # 1 on the raised side
        reach = sm((1.4 - d) / 0.9) * sm((0.8 - bey) / 0.8)   # local: a bevelled edge, fading off the line ends
        h += abs(hgt) * (hi - 0.5) * np.sign(hgt) * reach * side(4.0)
        low = np.where(hgt > 0, sg < 0, sg > 0)
        occ *= 1 - STEP_AO * np.exp(-(d / STEP_AO_W) ** 2) * low * side(4.0) * sm((0.6 - bey) / 0.6)
    # remove the large constant offsets so only the edges matter (slopes are what the normal map sees)
    for pts, r, th in R_SLOTS:
        P_ = poly(pts); d = poly_dist(zy, [tuple(q) for q in P_]); rr = r * px_cm
        inside = sm((rr - d) / 0.1 + 0.5) * side(th)
        h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    from matplotlib.path import Path as MP
    E = poly(R_EAR); ins = MP(E).contains_points(zy).astype(float)
    dd = poly_dist(zy, [tuple(q) for q in np.vstack([E, E[:1]])])
    inside = np.where(ins > 0, sm(dd / 0.12), 0) * side(4.0)
    h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    H = H0.copy(); O = O0.copy(); H[ok] += h; O[ok] *= occ
    return H, O, ok


# NB56 (user: front shelf -- raised brow plateau above the bumper, stepping down at the sides; slits run parallel
# to the creases, so one above each lower side segment).  Front view (x, y), front-facing surface only.
SHELF = dict(yc=11.9, xc=4.6, ys=10.2, xs_end=10.5, step_w=1.0, h=0.35)
SHELF_SLITS = dict(y=9.95, x0=6.4, x1=9.6, half_h=0.2)


def features_v4(pos, nor, tf_ill, tf_r, ledge_px=None):
    H, O, ok = features_v3(pos, nor, tf_ill, tf_r, ledge_px)
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x); n = nor[ok]
    front = sm((n[:, 2] / (np.linalg.norm(n, axis=1) + 1e-9) - 0.25) / 0.3) * sm((z - 4.0) / 2.0)
    S = SHELF
    t = sm((ax - S['xc']) / S['step_w'] + 0.5)
    yline = S['yc'] * (1 - t) + S['ys'] * t
    fade = sm((S['xs_end'] - ax) / 1.5)
    d = y - yline
    hi = sm(d / 0.16 + 0.5)
    h = S['h'] * (hi - 0.5) * front * fade * sm((1.6 - np.abs(d)) / 0.8)
    occ = 1 - 0.45 * np.exp(-(d / 0.3) ** 2) * (d < 0) * front * fade
    SS = SHELF_SLITS
    dx = np.maximum(np.maximum(SS['x0'] - ax, ax - SS['x1']), 0); dy = np.maximum(np.abs(y - SS['y']) - SS['half_h'], 0)
    inside = sm((0.1 - np.hypot(dx, dy)) / 0.1 + 0.5) * front
    h = h - V2_SLOT_D * inside; occ = occ * (1 - 0.85 * inside)
    H = H.copy(); O = O.copy(); H[ok] += h; O[ok] *= occ
    return H, O, ok


# NB57 (user, GS135: the shelf's shape/placement is wrong -- it is convex): the brow shelf protrudes; the step line
# runs ~1.3 cm above the bumper across the middle, drops at |x| ~3 to bumper-top level and slopes down toward the
# facemask clips.  Raised = BELOW the line.  Side slits sit in the crease just above the side segments.
FRONT_SLOT['y'] = 12.3
SHELF2 = dict(yc=11.2, xc=3.0, step_w=0.9, ys0=9.9, ys1=8.2, x_end=10.5, h=0.38)


def _shelf_line(ax):
    S = SHELF2
    t = sm((ax - S['xc']) / S['step_w'] + 0.5)
    side = S['ys0'] + (S['ys1'] - S['ys0']) * np.clip((ax - S['xc'] - 0.5) / (S['x_end'] - S['xc'] - 0.5), 0, 1)
    return S['yc'] * (1 - t) + side * t


def features_v5(pos, nor, tf_ill, tf_r, ledge_px=None):
    H, O, ok = features_v3(pos, nor, tf_ill, tf_r, ledge_px)
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x); n = nor[ok]
    front = sm((n[:, 2] / (np.linalg.norm(n, axis=1) + 1e-9) - 0.15) / 0.3) * sm((z - 3.0) / 2.0)
    S = SHELF2
    d = y - _shelf_line(ax)                                   # > 0 above the line
    fade = sm((S['x_end'] + 0.5 - ax) / 1.5)
    hi = sm(-d / 0.16 + 0.5)                                  # 1 on the raised (lower) side
    h = S['h'] * (hi - 0.5) * front * fade * sm((1.6 - np.abs(d)) / 0.8)
    occ = 1 - 0.45 * np.exp(-(d / 0.3) ** 2) * (d > 0) * front * fade   # dark corner on the upper (recessed) side
    # slits in the crease above the side segments
    inside = sm((0.22 - np.abs(d - 0.28)) / 0.08 + 0.5) * sm((ax - 4.8) / 0.3 + 0.5) * sm((9.0 - ax) / 0.3 + 0.5) * front
    h = h - V2_SLOT_D * inside; occ = occ * (1 - 0.85 * inside)
    H = H.copy(); O = O.copy(); H[ok] += h; O[ok] *= occ
    return H, O, ok


# NB58 (user photos: white F7 front + Maye side): the shelf is a trapezoid -- flat top edge right under the front
# slot, sides running diagonally down/out to the bumper corners, then continuing toward the facemask clips.
SHELF_PTS = [(0.0, 12.0), (3.2, 12.0), (7.0, 9.6), (10.5, 8.2)]   # (|x|, y) of the step line; raised below
SHELF_SLIT_X = (7.4, 9.8)


def _shelf_line(ax):
    xs = [a for a, b in SHELF_PTS]; ys = [b for a, b in SHELF_PTS]
    return np.interp(ax, xs, ys)


_fv5 = features_v5


def features_v5(pos, nor, tf_ill, tf_r, ledge_px=None):
    H, O, ok = features_v3(pos, nor, tf_ill, tf_r, ledge_px)
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x); n = nor[ok]
    front = sm((n[:, 2] / (np.linalg.norm(n, axis=1) + 1e-9) - 0.15) / 0.3) * sm((z - 3.0) / 2.0)
    yl = _shelf_line(ax)
    # perpendicular-ish distance: scale the vertical offset by the line slope
    slope = np.gradient(np.interp(np.linspace(0, 11, 111), [a for a, b in SHELF_PTS], [b for a, b in SHELF_PTS]), 0.1)
    sl = np.interp(ax, np.linspace(0, 11, 111), slope)
    d = (y - yl) / np.sqrt(1 + sl * sl)                       # > 0 above the line
    fade = sm((11.0 - ax) / 1.5)
    hi = sm(-d / 0.16 + 0.5)
    h = SHELF2['h'] * (hi - 0.5) * front * fade * sm((1.6 - np.abs(d)) / 0.8)
    occ = 1 - 0.45 * np.exp(-(d / 0.3) ** 2) * (d > 0) * front * fade
    a0, a1 = globals()["SHELF_SLIT_X"]
    inside = sm((0.22 - np.abs(d - 0.28)) / 0.08 + 0.5) * sm((ax - a0) / 0.3 + 0.5) * sm((a1 - ax) / 0.3 + 0.5) * front
    h = h - V2_SLOT_D * inside; occ = occ * (1 - 0.85 * inside)
    H = H.copy(); O = O.copy(); H[ok] += h; O[ok] *= occ
    return H, O, ok


# NB59 (user: black F7 renders, front 3/4 + side): shelf top edge sits ~1/3 of the way from the crown top down to
# the bumper, front slot just above it; sides angle down/out and run into the side crease.
SHELF_PTS[:] = [(0.0, 12.8), (4.0, 12.8), (7.5, 10.2), (10.5, 8.6)]
FRONT_SLOT['y'] = 13.6
SHELF_SLIT_X = (7.9, 10.0)


# NB60 (user: the upper-band crease and the shelf edge must not intersect).  The upper band now ends as a short
# chevron tail (~z 8, y 10.9); the shelf edge keeps going back along the side at y 8.6 (below it, parallel) to z ~3.5.
R_STEPS[0] = (_o([(230, 140), (330, 190), (420, 232), (560, 300), (605, 330), (658, 333)]), 0.40)
SHELF_SIDE_Z = 3.5


def features_v5(pos, nor, tf_ill, tf_r, ledge_px=None):
    H, O, ok = features_v3(pos, nor, tf_ill, tf_r, ledge_px)
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x)
    reg = sm((z - SHELF_SIDE_Z) / 1.5) * sm((y - 6.0) / 1.0) * sm((SHELF_X_END - ax) / 0.8)
    yl = _shelf_line(ax)
    xs = np.linspace(0, 12, 121); ys = _shelf_line(xs); sl = np.interp(ax, xs, np.gradient(ys, xs))
    d = (y - yl) / np.sqrt(1 + sl * sl)
    hi = sm(-d / 0.45 + 0.5)
    h = SHELF2['h'] * (hi - 0.5) * reg * sm((1.6 - np.abs(d)) / 0.8)
    occ = 1 - 0.0 * np.exp(-(d / 0.3) ** 2) * (d > 0) * reg
    a0, a1 = SHELF_SLIT_X
    inside = sm((0.22 - np.abs(d - 0.28)) / 0.08 + 0.5) * sm((ax - a0) / 0.3 + 0.5) * sm((a1 - ax) / 0.3 + 0.5) * reg
    h = h - V2_SLOT_D * inside; occ = occ * (1 - 0.85 * inside)
    H = H.copy(); O = O.copy(); H[ok] += h; O[ok] *= occ
    return H, O, ok


# NB61 (user, preview markup vs the black F7 render): no crease above the long side slit (smooth curve up from it);
# the crease is just BELOW the slit (raised below), and both bend from the diagonal into a rounded horizontal run
# toward the front.  The short shelf-side slits are gone; the shelf drop is shorter/steeper with rounded corners.
def _chaikin(pts, n=3):
    P = np.asarray(pts, float)
    for _ in range(n):
        Q = [P[0]]
        for a, b in zip(P[:-1], P[1:]):
            Q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        Q.append(P[-1]); P = np.array(Q)
    return [tuple(q) for q in P]


_BAND = [(230, 140), (330, 190), (420, 232), (560, 300), (610, 326), (680, 334)]
def _off(pts, dy): return [(x, y + dy) for x, y in pts]
R_STEPS[0] = (_o(_chaikin(_off(_BAND, 30))), -0.40)                         # crease below the slit, raised below
R_SLOTS[2] = (_o(_chaikin([(380, 205), (420, 225), (560, 293), (610, 318), (665, 326)])), 6, 3.0)   # curved slit
SHELF_SLIT_X = (99.0, 99.5)                                                  # (off)
SHELF_PTS[:] = [(0.0, 12.8), (4.2, 12.8), (4.8, 12.4), (5.6, 10.0), (6.4, 9.2), (10.5, 8.6)]


# NB62 (user markup on the white F7 photo): drop the crease next to the long side slit; that slit shortened to its
# upper/back part; crown slits = two long front-to-back slots beside the centre strip following the dome (flaring
# slightly at the front) instead of short side-profile dashes; shelf sides ~45 deg, smaller drop.
R_STEPS[0] = (R_STEPS[0][0], 0.0)
R_SLOTS[2] = (_o(_chaikin([(380, 205), (420, 225), (500, 268)])), 6, 3.0)
R_SLOTS[0] = (R_SLOTS[0][0], 0, 99.0)       # old crown dashes off
R_SLOTS[1] = (R_SLOTS[1][0], 0, 99.0)
CROWN_SLOTS = dict(x0=2.9, flare=0.6, z0=-4.0, z1=9.0, half_w=0.24, ymin=12.5)
SHELF_PTS[:] = [(0.0, 12.8), (4.0, 12.8), (4.6, 12.5), (6.1, 11.0), (6.8, 10.7), (10.5, 9.9)]
SHELF_SIDE_Z = 5.0
_fv5_nb61 = features_v5


def features_v5(pos, nor, tf_ill, tf_r, ledge_px=None):
    H, O, ok = _fv5_nb61(pos, nor, tf_ill, tf_r, ledge_px)
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x)
    c = CROWN_SLOTS
    xc = c['x0'] + c['flare'] * sm((z - 3.0) / 6.0)
    dz = np.maximum(np.maximum(c['z0'] - z, z - c['z1']), 0)
    d = np.hypot(np.abs(ax - xc), dz)
    inside = sm((c['half_w'] - d) / 0.1 + 0.5) * sm((y - c['ymin']) / 1.0)
    h = -V2_SLOT_D * inside; occ = 1 - 0.85 * inside
    H = H.copy(); O = O.copy(); H[ok] += h; O[ok] *= occ
    return H, O, ok


# NB63 (user: lose the crossing line; extend the ridges below; the snow photos show rounder ridges).  The old
# upper-band step (and its dark edge) and the illustration's front panel groove are removed; the mid crease and the
# rear band now curve round into a horizontal run toward the front.
del R_STEPS[0]
IL_GROOVES[0] = [(0, 0), (0, 1)]          # off (zero-length at the back, below the shell)
R_STEPS[2] = (_o(_chaikin([(300, 272), (350, 300), (470, 360), (530, 384), (600, 392)])), 0.25)   # mid crease
R_STEPS[1] = (_o(_chaikin([(85, 330), (200, 390), (300, 445), (360, 470), (440, 478)])), 0.30)    # rear band
R_SLOTS[3] = (_o(_chaikin([(385, 320), (455, 352), (500, 368)])), 7, 3.0)                         # mid slit in it


# NB64 (user, GS136 in game: creases too deep, trapezoid should be a raised shape not a deep crease, black marks too
# prominent).  Global softening applied at bake time.
RELIEF_SCALE = 0.5
DARK_SCALE = 0.5

# NB65 (user: trapezoid is one surface; no extra ridge running back from its corners)
SHELF_X_END = 7.0


# NB66 (user: use the wireframes -- clean topology).  One continuous upper line B (forehead trapezoid top edge ->
# 45 deg corner -> horizontal along the side -> diagonal up to the crown at the back), a parallel lower line C, the
# jaw V, crown slots, forehead slot, ledge.  Raised side = below each line.  Lines traced on the side render
# (353a6a41...png, original px) and mapped with helmet_fit.render_to_helmet.
W_B = [(300, 270), (440, 350), (600, 440), (675, 482), (720, 506), (760, 509), (900, 507)]
W_C = [(250, 430), (300, 460), (460, 545), (560, 600), (640, 650), (700, 668)]
W_SLOTS = [([(530, 386), (668, 470)], 7), ([(302, 478), (380, 548)], 7)]   # just above B / C diagonals
W_STEP_H, W_BEVEL, W_JAW_H = 0.30, 0.30, 0.30
B_FRONT_Z = 7.5


def features_v6(pos, nor, tf_ill, tf_r, ledge_px=None):
    global IL_GROOVES
    IL_GROOVES[2] = [(0, 0), (0, 1)]
    H0, O0, ok = features_v2(pos, nor, tf_ill, ledge_px, ill_slots=False)
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    def poly(pts):
        Z, Y = tf_r([a for a, b in pts], [b for a, b in pts]); return np.stack([Z, Y], 1)
    side = sm((ax - 3.0) / 1.5)
    def step(line_zy, hgt, w):
        d, sg, bey = _signed_poly(zy, line_zy)            # sg > 0 above the line
        hi = sm(-sg * d / W_BEVEL + 0.5)
        reach = sm((1.5 - d) / 0.8) * sm((0.6 - bey) / 0.6)
        return hgt * (hi - 0.5) * reach * w
    # B: side part (blends into the forehead part toward the front)
    wf = sm((z - B_FRONT_Z) / 1.5)
    h += step(poly(W_B), W_STEP_H, side * (1 - wf))
    # B: forehead part = trapezoid top edge, front view (x, y)
    xs = np.linspace(0, 12, 121); ys = _shelf_line(xs)
    yl = _shelf_line(ax); sl = np.interp(ax, xs, np.gradient(ys, xs))
    d = (y - yl) / np.sqrt(1 + sl * sl)
    hi = sm(-d / W_BEVEL + 0.5)
    h += W_STEP_H * (hi - 0.5) * sm((1.5 - np.abs(d)) / 0.8) * wf * sm((y - 6.0) / 1.0)
    # C
    h += step(poly(W_C), W_STEP_H, side)
    # jaw V (lower panel)
    h += step(poly(R_STEPS[0][0]), -W_JAW_H, side)
    # slots
    for pts, r in W_SLOTS:
        P_ = poly(pts); dd = poly_dist(zy, [tuple(q) for q in P_]); rr = r * 0.0345
        inside = sm((rr - dd) / 0.1 + 0.5) * side
        h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    for pts, r, th in R_SLOTS[5:6]:                      # vertical slot by the ear opening
        P_ = poly(pts); dd = poly_dist(zy, [tuple(q) for q in P_]); rr = r * 0.0345
        inside = sm((rr - dd) / 0.1 + 0.5) * side
        h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    from matplotlib.path import Path as MP
    E = poly(R_EAR); ins = MP(E).contains_points(zy).astype(float)
    dd = poly_dist(zy, [tuple(q) for q in np.vstack([E, E[:1]])])
    inside = np.where(ins > 0, sm(dd / 0.12), 0) * side
    h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    # crown slots (top view)
    c = CROWN_SLOTS
    xc = c['x0'] + c['flare'] * sm((z - 3.0) / 6.0)
    dz = np.maximum(np.maximum(c['z0'] - z, z - c['z1']), 0)
    dd = np.hypot(np.abs(ax - xc), dz)
    inside = sm((c['half_w'] - dd) / 0.1 + 0.5) * sm((y - c['ymin']) / 1.0)
    h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    H = H0.copy(); O = O0.copy(); H[ok] += h; O[ok] *= occ
    return H, O, ok


# NB68 (wireframes): wide raised crown plate between the two long crown slots; the slots run over the crown and
# down the back (top view x, z); vertical slots on the back corners.
CROWN_SLOTS.update(z0=-9.5, ymin=9.0)
CROWN_PLATE_H = 0.25
BACK_SLOTS = dict(x=6.6, y0=4.5, y1=9.5, half_w=0.28, zmax=-6.0)


def features_v7(pos, nor, tf_ill, tf_r, ledge_px=None):
    H, O, ok = features_v6(pos, nor, tf_ill, tf_r, ledge_px)
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x)
    c = CROWN_SLOTS
    xc = c['x0'] + c['flare'] * sm((z - 3.0) / 6.0)
    zin = sm((z - c['z0']) / 1.0) * sm((c['z1'] - z) / 1.0)
    plate = sm((xc - c['half_w'] - ax) / 0.3 + 0.5) * zin * sm((y - c['ymin']) / 1.0)
    h = CROWN_PLATE_H * plate
    b = BACK_SLOTS
    dy = np.maximum(np.maximum(b['y0'] - y, y - b['y1']), 0)
    d = np.hypot(np.abs(ax - b['x']), dy)
    inside = sm((b['half_w'] - d) / 0.1 + 0.5) * sm((b['zmax'] - z) / 1.0)
    h = h - V2_SLOT_D * inside; occ = 1 - 0.85 * inside
    H = H.copy(); O = O.copy(); H[ok] += h; O[ok] *= occ
    return H, O, ok


# NB69 (wireframe check): crown slots ~5 cm either side of centre (wide centre plate), nearly parallel (slight
# narrowing toward the back); back-corner slots lower and further out, just above the bumper band.
CROWN_SLOTS.update(x0=4.3, flare=0.7)
BACK_SLOTS.update(x=7.2, y0=3.2, y1=7.2)


# NB70 (user: compare closely with the wireframes).  The wireframes show SEAMS (narrow bevelled grooves) between
# panels, not one-sided steps.  Topology:
#   forehead groove across at the front-slot height (slot sits in it); at each corner it splits into
#     - the crown groove (top view |x| ~ 4.3) running over the crown and down the back to the upper back band,
#       with two crown slots set in it,
#     - the side groove: 45 deg down, horizontal back along the side, diagonally up to the crown at the back,
#       with the long side slot in the diagonal;
#   the lower side line C wraps round the back at y ~12 (the ledge), the jaw-V line below; tall back-corner slots
#   between the back band and the lower band.  Panels (forehead trapezoid, side shields, crown plate) are smooth and
#   very slightly domed toward their middles.
SEAM_D, SEAM_W = 0.10, 0.20       # groove depth / half-width (cm)
SEAM_DARK = 0.25
PANEL_PUFF = 0.10
CROWN_G = dict(x0=4.3, flare=0.5, ymin=11.8)
CROWN_SLOT_SEGS = [(1.5, 8.0), (-8.5, -1.5)]          # z ranges of the two crown slots in the groove
BACK_SLOTS.update(x=6.6, y0=5.5, y1=10.5)
FRONT_SLOT.update(y=12.55)
TOP_PANEL['h'] = 0.0


def features_v8(pos, nor, tf_ill, tf_r, ledge_px=None):
    global IL_GROOVES
    IL_GROOVES[0] = [(0, 0), (0, 1)]; IL_GROOVES[2] = [(0, 0), (0, 1)]
    H0, O0, ok = features_v2(pos, nor, tf_ill, ledge_px, ill_slots=False)   # ledge step + forehead slot
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1); n = nor[ok]
    nz = n[:, 2] / (np.linalg.norm(n, axis=1) + 1e-9)
    D = np.full(len(p), 9.9)                     # distance to the nearest seam
    def poly(pts):
        Z, Y = tf_r([a for a, b in pts], [b for a, b in pts]); return np.stack([Z, Y], 1)
    side = sm((ax - 3.0) / 1.5)
    # forehead groove + 45 deg drops (front view)
    xs = np.linspace(0, 12, 121); ys = _shelf_line(xs); sl = np.interp(ax, xs, np.gradient(ys, xs))
    df = np.abs(y - _shelf_line(ax)) / np.sqrt(1 + sl * sl)
    wf = sm((z - 7.0) / 1.5) * sm((y - 6.0) / 1.0) * sm((7.5 - ax) / 0.8)
    D = np.minimum(D, np.where(wf > 0.5, df, 9.9))
    # side groove (B) -- side view, behind the front corner
    d, sg, bey = _signed_poly(zy, poly(W_B))
    D = np.minimum(D, np.where((side > 0.5) & (wf <= 0.5) & (bey < 0.3), d, 9.9))
    # lower line C and the jaw V (side view)
    for L in (W_C, R_STEPS[0][0]):
        d, sg, bey = _signed_poly(zy, poly(L))
        D = np.minimum(D, np.where((side > 0.5) & (bey < 0.3), d, 9.9))
    # crown grooves (top view x, z), from the forehead corner over the top and down the back
    c = CROWN_G
    xc = c['x0'] + c['flare'] * sm((z - 3.0) / 6.0)
    dc = np.abs(ax - xc)
    D = np.minimum(D, np.where(y > c['ymin'], dc, 9.9))
    g = np.exp(-(D / SEAM_W) ** 2)
    h = -SEAM_D * g + PANEL_PUFF * sm(D / 1.5)
    occ = 1 - SEAM_DARK * g
    # slots: crown (in the crown grooves), long side slot (in B), rear side slot (in C), back corners, ear
    for z0, z1 in CROWN_SLOT_SEGS:
        dz = np.maximum(np.maximum(z0 - z, z - z1), 0)
        inside = sm((0.24 - np.hypot(dc, dz)) / 0.1 + 0.5) * (y > c['ymin'])
        h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    for pts, r in W_SLOTS:
        P_ = poly(pts); dd = poly_dist(zy, [tuple(q) for q in P_]); rr = r * 0.0345
        inside = sm((rr - dd) / 0.1 + 0.5) * side
        h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    for pts, r, th in R_SLOTS[5:6]:
        P_ = poly(pts); dd = poly_dist(zy, [tuple(q) for q in P_]); rr = r * 0.0345
        inside = sm((rr - dd) / 0.1 + 0.5) * side
        h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    b = BACK_SLOTS
    dy = np.maximum(np.maximum(b['y0'] - y, y - b['y1']), 0)
    inside = sm((b['half_w'] - np.hypot(np.abs(ax - b['x']), dy)) / 0.1 + 0.5) * sm((b['zmax'] - z) / 1.0)
    h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    from matplotlib.path import Path as MP
    E = poly(R_EAR); ins = MP(E).contains_points(zy).astype(float)
    dd = poly_dist(zy, [tuple(q) for q in np.vstack([E, E[:1]])])
    inside = np.where(ins > 0, sm(dd / 0.12), 0) * side
    h -= V2_SLOT_D * inside; occ *= 1 - 0.85 * inside
    H = H0.copy(); O = O0.copy(); H[ok] += h; O[ok] *= occ
    return H, O, ok


# NB71 (user, GS142: stray black marks near the facemask clip and on the back not tied to any groove).  Only slots
# that sit in a seam stay: forehead, two crown slots, long side slot.  Painted L / vertical ear slot / back-corner
# slots / rear side slot removed; the real ear hole gets a soft dark rim instead.
W_SLOTS[:] = W_SLOTS[:1]
R_SLOTS[5] = (R_SLOTS[5][0], 0, 99.0)
R_EAR[:] = []
BACK_SLOTS.update(half_w=0.0)
EAR_RIM = dict(c=(-1.5, 1.2), r0=1.6, r1=2.6, dark=0.45)


def features_v9(pos, nor, tf_ill, tf_r, ledge_px=None):
    # v8 without the ear polygon (empty R_EAR would break MP), then the ear rim
    global R_EAR
    keepE = R_EAR
    R_EAR = [(0, 0), (1, 0), (1, 1)]          # degenerate, off the helmet
    try:
        H, O, ok = features_v8(pos, nor, tf_ill, tf_r, ledge_px)
    finally:
        R_EAR = keepE
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x)
    e = EAR_RIM; d = np.hypot(z - e['c'][0], y - e['c'][1])
    rim = sm((e['r1'] - d) / 0.6) * sm((ax - 6.0) / 1.0)
    O = O.copy(); O[ok] *= 1 - e['dark'] * rim
    return H, O, ok
EAR_RIM.update(c=(-1.2, 1.0), r1=2.8)
