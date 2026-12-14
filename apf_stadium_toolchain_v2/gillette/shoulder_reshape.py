#!/usr/bin/env python3
"""NB16: modern, straight-across shoulder pads for the player models (global.iff 'player' / 'player_lo').

Instead of adding bumps / drops, the stock top-of-shoulder line is MEASURED from the model's own torso (back and
front separately) and every column of the upper body is remapped so that line becomes the target: flat at H from
the neck out to the shoulder edge, then the stock fall-off over the arm.  Every vertex in a column (jersey, pads,
sleeve tops, collar, number plate...) uses the same mapping, so the layers keep their order (no poke-through).
The collar ring drops rigidly with the back; the back-of-neck skin piece (and the low model's built-in head neck)
stretch down from a fixed top so the neck stays attached.  Shoulders are also pulled in (SLIM)."""
from __future__ import annotations
import struct, sys
from pathlib import Path
import numpy as np
import apf_scene  # noqa

H_BACK = 52.5        # NB18 (GS85A strength)
# was H_BACK = 55.0        # target height of the back / shoulder line (stock: collar 59, pad caps ~57)
H_FRONT = 53.0
Y0 = 38.0            # below this nothing moves vertically
NECK_TOP = 65.5      # neck pieces above this stay put (head attachment)
SLIM = 0.13
HEAD_DROP = 5.0      # NB22: back to 5 -- the head's neck sits deeper in the collar (front-side gap)
_HEAD_DROP_NB20 = 4.0      # NB20: head bone lowered (5 in NB19; collar now drops less)
COLLAR_LIFT = 1.5    # NB36: back to GS101 (was 4)
_COLLAR_LIFT_NB20 = 1.5    # NB20 (user): collar area this much above the shoulder line so it reads straight across
FRONT_RAISE = 0.0    # NB28 (user: front half of the shoulder still bulges) -- was 2.0
_FRONT_RAISE_NB20 = 2.0    # NB20: front jersey beside the collar (outside the V) may rise up to this much
CAP_TILT = 3.0       # NB38: pad line slopes down 3 cm to the edge (user: fine with subtly sloping down)
_CAP_TILT_NB26 = 0.0       # NB26: replaced by PAD_COMP (the x ramp also lowered the thorax-skinned area by the neck -> the dip)
_CAP_TILT_NB24 = 4.0       # NB24 (user: droop the ends a bit more -- was 2.5)
_CAP_TILT_NB22 = 2.5       # NB22 (user: ends still flare up in game -- arms-down pose lifts the pad caps): bind-pose
                     # line tilts down this much from |x| 12 to the shoulder edge so it reads level in game
COLLAR_TIGHTEN = 3.0 # NB22 (user: neck gap): collar opening pulled in at the front sides (40-60 deg from the chest)
SLEEVE = True        # NB24: neck card -> inner sleeve (see reshape)
SLEEVE_SPAN = 132.0  # NB29 (was 125; 150 showed in the V)
_SLEEVE_SPAN_NB24 = 125.0  # deg from the back, each side
SLEEVE_ZC = -2.3     # neck centre z (reference head, bone lowered 5)
SLEEVE_R = [(0, 8.4), (40, 7.4), (60, 7.0), (80, 6.2), (100, 5.5), (130, 5.6)]   # neck radius - ~1.2
SLEEVE_X = [None]
SLEEVE_TOP_IN = 1.5  # NB29
SLEEVE_TOP_UP = 2.5  # NB36 (user: the taller neck fill undid the low pads at some angles) -- back to GS101 (was 7)
_SLEEVE_TOP_UP_NB31 = 3.5  # NB31 (user: still a gap at the neck base; was 2.5, 4 before that)
FRONT_NECK_DROP = 0.0  # NB29: superseded by FRONT_COLLAR_X
COLLAR_SMOOTH = False
FRONT_COLLAR_X = (10.0, 16.0)  # NB29: front stays stock at the collar, eases to the flat line by |x| 16
_FRONT_NECK_DROP_TRIED = 2.0  # NB29 (user: front of the shoulder still bumps up by the neck): front line slopes down to the collar
STUB_TUCK = 3.0      # NB20: back-of-neck card moved forward inside the head's neck (was a flat panel)
NECK_KEEP = None     # NB19: collar drops with the pads again (the head comes down instead)
# NB18 NECK_KEEP = 1.0      # NB18 (user: giraffe neck): collar / neck area only lowered this much; shoulders take the full drop
NECK_X0, NECK_X1 = 9.0, 14.0   # |x| over which the neck allowance blends into the shoulder line


def _mesh(d):
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; s0 = m['streams'][0]
    C = np.array(m['position']['center']); S = np.array(m['position']['scale'])
    P = np.frombuffer(d, '>i2', m['vertex_count'] * 4, s0['start']).reshape(-1, 4)[:, :3] / 32767 * S + C
    dr = [struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30) for k in range(n['draw_record_count'])]
    idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset'])
    return n, m, s0, C, S, P, dr, idx


def _roles(P, dr):
    """torso / collar / neck-skin / head draws, by shape (hi and lo models order them differently)."""
    r = {}
    for k, w in enumerate(dr[:8]):
        Q = P[w[5]:w[5] + w[6]]
        if len(Q) == 0:
            continue
        lo, hi = Q.min(0), Q.max(0)
        if hi[0] > 33 and lo[1] < 5 and 58 < hi[1] < 60.5:
            r['torso'] = k
        elif hi[1] > 70:
            r['head'] = k                                   # low model only
        elif 62 < hi[1] < 64 and hi[0] > 9.5 and lo[1] > 45:
            r['collar'] = k
        elif w[6] < 60 and lo[1] > 54 and hi[1] > 65 and hi[2] < 0:
            r['stub'] = k
        elif 'vskin' not in r and w[6] < 40 and lo[1] > 45 and hi[1] < 58.5 and hi[2] > 5:
            r['vskin'] = k                                  # NB22: front V of skin under the collar
    return r


def _profiles(P, dr, idx, torso):
    from apf_scne_mesh_writer import expand_strip
    w = dr[torso]
    t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3)
    t = t[(t < len(P)).all(1)]
    A, B, Cc = P[t[:, 0]], P[t[:, 1]], P[t[:, 2]]
    pts = []
    for a in np.linspace(0, 1, 9):
        for b in np.linspace(0, 1 - a, max(2, int(9 * (1 - a)))):
            pts.append(A + (B - A) * a + (Cc - A) * b)
    Q = np.concatenate(pts)
    xs = np.arange(0, 40.01, 0.5)
    prof = {}
    for side, sel in (('b', Q[:, 2] < -1.0), ('f', Q[:, 2] > 1.0)):
        R = Q[sel]; ax = np.abs(R[:, 0]); y = np.full(len(xs), np.nan)
        for i, x in enumerate(xs):
            s = np.abs(ax - x) < 0.6
            if s.any():
                y[i] = R[s, 1].max()
        ok = ~np.isnan(y); y = np.interp(xs, xs[ok], y[ok])
        y = np.convolve(np.pad(y, 2, mode='edge'), np.ones(5) / 5, mode='valid')
        prof[side] = y
    return xs, prof


def _target(xs, T0, H, keep=None):
    """flat at H out to the shoulder edge, then the stock fall-off, joined with a rounded corner."""
    edge = xs[np.nonzero((T0 >= H - 0.5) & (xs <= 32))[0].max()] if np.any((T0 >= H - 0.5) & (xs <= 32)) else 26.0
    Tt = np.where(xs <= edge, H, np.minimum(T0, H))
    Tt = np.convolve(np.pad(Tt, 4, mode='edge'), np.ones(9) / 9, mode='valid')      # round the corner (~4 units)
    Tt[xs <= edge - 4] = H
    if keep is not None:                                   # NB18: neck area stays near stock (no long neck)
        b = np.clip((xs - NECK_X0) / (NECK_X1 - NECK_X0), 0, 1); b = b * b * (3 - 2 * b)
        Tt = (T0 - keep) * (1 - b) + Tt * b
    return np.minimum(Tt, T0), edge                       # only ever lowers (keeps the front V-neck)


ARM_GATE = True      # NB25: arm-skinned vertices are not reshaped
ARM_CLEAR = 1.0      # NB28 (was 0.6)
ARM_POSES = (30.0, 55.0, 75.0)   # NB32: back to GS101
ARM_BIND_TEST = False
CAP_Y = 45.5         # NB38 (47 kept a small horn, 44 let the arm show)
CAP_CLEAR = 0.3
CAP_BIND_ONLY = True   # NB38
CLEAR_TEST = 'nearest'
CAP_FREE = True
SHARED_W = [None]
ARM_SMOOTH = 6.0
_ARM_CLEAR_NB25 = 0.6      # NB25: jersey kept this far outside the arm surface (bind pose)


def arm_fraction(d, P, dr):
    """Per vertex: share of skin weight on bones used only by the arm draws (not by the torso draw)."""
    n, m = _mesh(d)[:2]
    V = m['vertex_count']; B = np.frombuffer(d, np.uint8, V * 24, m['streams'][1]['start']).reshape(-1, 24)[:, 16:24]
    w = dr[_roles(P, dr)['torso']]
    tb = set(int(B[i, j]) for i in range(w[5], w[5] + w[6]) for j in range(4) if B[i, 4 + j] > 0)
    arms = [k for k, w_ in enumerate(dr) if w_[6] and np.abs(P[w_[5]:w_[5] + w_[6], 0]).max() > 60 and P[w_[5]:w_[5] + w_[6], 1].min() > 0]
    ab_all = set(int(B[i, j]) for k in arms for i in range(dr[k][5], dr[k][5] + dr[k][6]) for j in range(4) if B[i, 4 + j] > 0)
    ab = ab_all - tb
    # NB28 (user: distance model arms): in player_lo the upper-arm bones are shared with the torso draw -- a shared
    # bone counts as an arm bone when most of the vertices it drives are in the arm draws
    shared = set()
    tr = range(w[5], w[5] + w[6]); arm_v = [i for k in arms for i in range(dr[k][5], dr[k][5] + dr[k][6])]
    for b in ab_all & tb:
        nt = sum(1 for i in tr if any(B[i, j] == b and B[i, 4 + j] > 40 for j in range(4)))
        na = sum(1 for i in arm_v if any(B[i, j] == b and B[i, 4 + j] > 40 for j in range(4)))
        if na > nt:
            shared.add(b)
    ab = list(ab)
    f = np.zeros(V)
    for j in range(4):
        f += np.isin(B[:, j], ab) * B[:, 4 + j] / 255.0
    if shared:                                       # shared upper-arm bones hold only the arm skin, not the sleeve
        sh = list(shared); g = np.zeros(V)
        for j_ in range(4):
            g += np.isin(B[:, j_], sh) * B[:, 4 + j_] / 255.0
        SHARED_W[:] = [g.copy()]
        g[w[5]:w[5] + w[6]] = 0
        f = f + g
    else:
        SHARED_W[:] = [np.zeros(V)]
    return np.clip(f, 0, 1)


SLEEVE_PUFF = 1.5
SLIM_Y = (43.0, 50.0)   # NB41 (user: sleeves too narrow -- pads jut out, arms poke through); was (30, 45)
RESHAPE_SLIM = 0.09   # NB39 (user: pads maybe too small now; arms tear the sleeve in the throw) -- was 0.13
FLOOR = None
CORR = None
GAME_LEVEL = False     # NB32 (user: GS102 shoulders worse) -- off again
GAME_H = {'b': 54.3, 'f': 54.0}
GAME_X = (8.0, 26.0)
PAD_COMP = False     # NB33: not needed once the pad-top bones are re-skinned (pad_reskin)
_PAD_COMP_NB26 = True      # NB26 (user: dip between neck and shoulders, ends shrug up): in game the shoulder-pad bones tip
PAD_PIVOT = 20.5     # up about their root (|x| ~20): outer part rises, the part toward the neck drops -- a seesaw.
PAD_TAN = 0.5        # Pre-tip the pad-skinned jersey the other way in the model, by skin weight: dy = -tan*w*(|x|-pivot)


def pad_fraction(d, P, dr):
    """Per vertex: share of skin weight on the torso draw's off-centre bones (pads / shoulders, centroid |x| > 12)."""
    n, m = _mesh(d)[:2]
    V = m['vertex_count']; B = np.frombuffer(d, np.uint8, V * 24, m['streams'][1]['start']).reshape(-1, 24)[:, 16:24]
    w = dr[_roles(P, dr)['torso']]
    own = {}
    for i in range(w[5], w[5] + w[6]):
        for j in range(4):
            if B[i, 4 + j] > 40:
                own.setdefault(int(B[i, j]), []).append(i)
    pads = [b for b, ids in own.items() if abs(P[ids, 0].mean()) > 12]
    f = np.zeros(V)
    for j in range(4):
        f += np.isin(B[:, j], pads) * B[:, 4 + j] / 255.0
    return np.clip(f, 0, 1), sorted(pads)
LEVEL = False        # NB26: tried, superseded by the pad-rotation compensation
_LEVEL_TRIED = True         # NB26 (user: dip between the neck and the shoulders): see reshape_level
LEVEL_X = (9.0, 30.0)


def _game_profile(d, new):
    """shoulder line after the game's pad tip (seesaw about |x| PAD_PIVOT, tan PAD_TAN by pad weight)."""
    n, m, s0, C, S, P, dr, idx = _mesh(d); t = _roles(P, dr)['torso']
    pf, _ = pad_fraction(d, P, dr)
    Q = _mesh(new)[5].copy(); ax = np.abs(Q[:, 0])
    Q[:, 1] += PAD_TAN * pf * (ax - PAD_PIVOT) * np.clip((P[:, 1] - 38) / 6, 0, 1)
    return _profiles(Q, dr, idx, t)


def reshape_level(d, out, **kw):
    """NB31 (user: the tips swoop up again): build, measure the shoulder line as the game will pose it, and
    correct the target so that line is level (GAME_H) from |x| GAME_X[0] to GAME_X[1]; 4 passes."""
    global CORR
    CORR = None
    if not GAME_LEVEL:
        return _reshape_level0(d, out, **kw)
    xs = np.arange(0, 40.01, 0.5)
    corr = {'b': np.zeros(len(xs)), 'f': np.zeros(len(xs))}
    wnd = np.clip((xs - GAME_X[0] + 3) / 3, 0, 1) * np.clip((GAME_X[1] + 3 - xs) / 3, 0, 1)
    for _ in range(6):
        CORR = corr
        tmp = bytearray(d); _reshape_level0(d, tmp, **kw)
        _, G = _game_profile(d, bytes(tmp))
        for k in ('b', 'f'):
            e = (G[k] - GAME_H[k]) * wnd
            e = np.convolve(np.pad(e, 6, mode='edge'), np.ones(13) / 13, mode='valid')
            corr[k] = corr[k] + e
    CORR = corr
    try:
        return _reshape_level0(d, out, **kw)
    finally:
        CORR = None


def _reshape_level0(d, out, **kw):
    """NB26: the pad caps cannot come down past the arm (ARM_CLEAR), so a flat target leaves the area between
    neck and cap lower than the caps -- a dip.  Run once, measure the shoulder line actually achieved, and raise
    the target between |x| 9 and 30 to the highest point still to come further out (a level line to the cap)."""
    global FLOOR
    FLOOR = None
    if not LEVEL:
        return reshape(d, out, **kw)
    tmp = bytearray(d); reshape(d, tmp, **kw)
    n, m, s0, C, S, P, dr, idx = _mesh(d)
    torso = _roles(P, dr)['torso']
    xs, Ta = _profiles(_mesh(bytes(tmp))[5], dr, idx, torso)
    fl = {}
    for k in ('b', 'f'):
        f = np.full(len(xs), -1e9)
        inr = (xs >= LEVEL_X[0]) & (xs <= LEVEL_X[1])
        seg = Ta[k][inr]
        f[inr] = np.maximum.accumulate(seg[::-1])[::-1]
        fl[k] = f
    FLOOR = fl
    try:
        return reshape(d, out, **kw)
    finally:
        FLOOR = None


def reshape(d, out, h_back=54.5, h_front=55.0,   # NB40 (user: lift the whole pad top a bit, less neck) -- was 53.0 / 53.5
             slim=RESHAPE_SLIM, report=None):
    n, m, s0, C, S, P, dr, idx = _mesh(d)
    roles = _roles(P, dr)
    xs, T0 = _profiles(P, dr, idx, roles['torso'])
    Tb, eb = _target(xs, T0['b'], h_back, NECK_KEEP)
    Tf, ef = _target(xs, T0['f'], h_front, NECK_KEEP)
    lift = COLLAR_LIFT * np.clip((14.0 - xs) / 5.0, 0, 1)            # full inside |x| 9, gone by 14
    Tb = np.minimum(Tb + lift, T0['b'])
    flatf = np.where(xs <= ef - 4, h_front, Tf)                       # NB20: front may rise toward the line beside the V
    rise = np.clip(flatf + lift - T0['f'], 0, FRONT_RAISE) * np.clip((xs - 5.0) / 3.0, 0, 1)
    Tf = np.where(rise > 0, np.maximum(Tf, T0['f'] + rise), Tf)    # NB29 BUG FIX: was max(Tf, T0+rise) -- with rise 0 that kept the whole front at stock height (the front bump since NB20)
    Tf = Tf - FRONT_NECK_DROP * np.clip((20.0 - xs) / 7.0, 0, 1) * np.clip((xs - 10.0) / 3.0, 0, 1)   # outside the collar ring
    bfc = np.clip((xs - FRONT_COLLAR_X[0]) / (FRONT_COLLAR_X[1] - FRONT_COLLAR_X[0]), 0, 1); bfc = bfc * bfc * (3 - 2 * bfc)
    Tf = T0['f'] * (1 - bfc) + Tf * bfc
    tilt = CAP_TILT * np.clip((xs - 12.0) / 16.0, 0, 1)
    Tb = Tb - tilt; Tf = Tf - tilt
    if CORR is not None:                                              # NB31: in-game-level correction (reshape_level)
        Tb = np.minimum(Tb - CORR['b'], T0['b']); Tf = np.minimum(Tf - CORR['f'], T0['f'])
    if FLOOR is not None:                                             # NB26: level-out pass (reshape_level)
        Tb = np.maximum(Tb, np.minimum(FLOOR['b'], T0['b'])); Tf = np.maximum(Tf, np.minimum(FLOOR['f'], T0['f']))
    owner = np.full(len(P), -1)
    for k, w in enumerate(dr):
        owner[w[5]:w[5] + w[6]] = k
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ax = np.abs(x)
    wb = np.clip((1.5 - z) / 3.0, 0, 1)
    T0v = wb * np.interp(ax, xs, T0['b']) + (1 - wb) * np.interp(ax, xs, T0['f'])
    Ttv = wb * np.interp(ax, xs, Tb) + (1 - wb) * np.interp(ax, xs, Tf)
    shift = Ttv - T0v
    f = (Ttv - Y0) / np.maximum(T0v - Y0, 1e-3)
    ny = np.where(y > Y0, Y0 + (y - Y0) * f, y)                          # column remap
    above = y > T0v + 0.3
    ny = np.where(above, y + shift, ny)                                  # things sitting on the surface ride along
    if PAD_COMP:
        pf, _pads = pad_fraction(d, P, dr)
        dyp = -PAD_TAN * pf * (ax - PAD_PIVOT) * np.clip((y - 38.0) / 6.0, 0, 1)
        # NB27 (user: GS94 front bulges up by the neck): the raise near the neck only on the back -- that is where
        # the dip showed; the front just gets the outer drop.  Never above the stock surface.
        wback = np.clip((-1.0 - z) / 3.0, 0, 1)            # back only (full from z -4), none on the ridge or the chest
        dyp = np.where(dyp > 0, dyp * wback, dyp)
        ny = np.minimum(ny + np.clip(dyp, -5.0, 2.5), np.maximum(ny, y))
    coll = owner == roles.get('collar', -9)                             # collar ring: rides rigidly (no fold)
    cs = shift.copy()
    if coll.any() and COLLAR_SMOOTH:                                     # NB29: smooth the collar's shift (V-notch) -- off
        from scipy.spatial import cKDTree
        ci = np.nonzero(coll)[0]; tr = cKDTree(P[ci]); nbr = tr.query_ball_point(P[ci], 4.0)
        v = shift[ci].copy()
        for _ in range(12):
            v = np.array([v[nb].mean() for nb in nbr])
        cs[ci] = v
    ny = np.where(coll, y + cs, ny)
    # NB19: back-of-neck skin piece: bottom follows the lowered collar, top follows the lowered head bone
    stub = owner == roles.get('stub', -9)
    nz = z.copy()
    ny = np.where(owner == roles.get('head', -9), y, ny)    # lo head: moved by its bone, not by geometry
    # slim (x), as before: full at y >= 45, none below 30, arms move with the shoulder
    sy = np.clip((y - SLIM_Y[0]) / (SLIM_Y[1] - SLIM_Y[0]), 0, 1); sy = sy * sy * (3 - 2 * sy)   # NB41: sleeves (below the cap) keep stock width
    g = np.where(ax <= 34, ax, np.where(ax <= 45, 34.0, 34.0 * np.clip((60 - ax) / 15.0, 0, 1)))
    nx = x - np.sign(x) * slim * g * sy
    nx = np.where(owner == roles.get('head', -9), x, nx)
    if SLEEVE_PUFF:
        # NB41 (user: sleeves sit inside the pad corners and the arm pokes through): sleeve tube (torso draw, below
        # the cap) pushed outward, full from y 32 to 42, fading to none by y 47 and below y 26
        tor = owner == roles['torso']
        wy_ = np.clip((y - 26.0) / 6.0, 0, 1) * np.clip((47.0 - y) / 5.0, 0, 1)
        wx_ = np.clip((ax - 20.0) / 4.0, 0, 1)
        nx = nx + np.sign(x) * SLEEVE_PUFF * wy_ * wx_ * tor
    # NB22: tighten the collar opening at the front sides (where the lowered head's neck left a gap)
    nz = nz.copy()
    coll_like = coll | (owner == roles.get('vskin', -9))
    if COLLAR_TIGHTEN and coll.any():
        zc = float(z[coll].mean())
        r = np.hypot(nx, nz - zc); ang = np.degrees(np.arctan2(np.abs(nx), nz - zc))
        bins = np.round(ang[coll] / 5).astype(int); rmin = {}
        for b_, rr in zip(bins, r[coll]):
            rmin[b_] = min(rmin.get(b_, 1e9), rr)
        rm = np.array([rmin.get(int(round(a / 5)), 1e9) for a in ang])
        A = COLLAR_TIGHTEN * np.clip((ang - 32) / 10, 0, 1) * np.clip((72 - ang) / 14, 0, 1)
        w = np.clip(1 - (r - rm) / 2.5, 0, 1) * coll_like
        k = np.where(r > 1e-3, (r - A * w) / np.maximum(r, 1e-3), 1.0)
        nx = nx * k; nz = zc + (nz - zc) * k
    if stub.any() and SLEEVE:
        # NB24 (user: flat card visible at the back of the bare neck; see-through gap between neck and collar
        # when the head turns): the back-of-neck card becomes an inner sleeve, wrapped from the back round to
        # +-SLEEVE_SPAN deg.  Bottom row: just inside the collar's inner edge, 6.5 below the collar top.  Top row:
        # 4 above the collar top, inside both the head's neck (reference hi_head, bone lowered 5) and the collar.
        # Hidden normally; any gap shows skin instead of the field.
        cm = coll & (ny > ny[coll].max() - 3.0)
        ctop = float(ny[coll].max())
        ca = np.degrees(np.arctan2(np.abs(nx[cm]), -(nz[cm] - SLEEVE_ZC))); cr = np.hypot(nx[cm], nz[cm] - SLEEVE_ZC)
        def rc(t):
            sel = np.abs(ca - t) < 8
            return float(cr[sel].min()) if sel.any() else 99.0
        th = np.arctan2(x[stub], -(z[stub] - SLEEVE_ZC))
        top = y[stub] > 61.0
        tmax = np.where(top, np.abs(th[top]).max(), np.abs(th[~top]).max())    # each row spans the full sleeve
        th2 = np.radians(SLEEVE_SPAN) * th / tmax
        td = np.degrees(np.abs(th2))
        rcol = np.array([rc(t) for t in td]) - 0.4
        rneck = np.interp(td, *zip(*SLEEVE_R))
        top = y[stub] > 61.0
        # NB29 (user: the flat card shows above the collar on thin necks): top row tighter, inside even a thin neck
        rr = np.where(top, np.minimum(rneck - SLEEVE_TOP_IN, rcol), np.minimum(rcol, rneck + 2.5))
        nx[stub] = rr * np.sin(th2); nz[stub] = SLEEVE_ZC - rr * np.cos(th2)
        ny[stub] = np.where(top, ctop + SLEEVE_TOP_UP, ctop - 6.5)
    if ARM_GATE:
        # NB25 (user: pads stick out / arms too far inside): vertices skinned to the arm bones stay where they
        # are -- moving them in bind pose slides the skin along the arm once the arm hangs down in game
        af = arm_fraction(d, P, dr)
        keep = 1.0 - af
        nx = x + (nx - x) * keep; ny = y + (ny - y) * keep; nz = z + (nz - z) * keep
        # ... and the jersey must stay outside the (unmoved) arm: per vertex, scale its move back until it is
        # >= ARM_CLEAR outside the arm surface, then smooth that scale over 3 cm so no creases form
        from scipy.spatial import cKDTree
        Nrm = np.frombuffer(d, '>i2', m['vertex_count'] * 12, m['streams'][1]['start']).reshape(-1, 12)[:, :3] / 32767.0
        A = af > 0.5
        # NB28 (user: arms poke through the sides in game): test against the arm in several hanging poses too
        # (arm verts rotated down about the shoulder joint by their arm weight), not just the bind pose
        APs, ANs = [P[A]], [Nrm[A]]
        for ang in ARM_POSES:
            a_ = np.radians(ang); Q_ = P[A].copy(); N_ = Nrm[A].copy()
            for sg in (1, -1):
                sel = np.sign(Q_[:, 0]) == sg
                J_ = np.array([22.0 * sg, 45.0, -1.0]); c_, s_ = np.cos(-sg * a_), np.sin(-sg * a_)
                rel = Q_[sel] - J_; w_ = af[A][sel][:, None]
                rot = np.stack([rel[:, 0] * c_ - rel[:, 1] * s_, rel[:, 0] * s_ + rel[:, 1] * c_, rel[:, 2]], 1)
                Q_[sel] = Q_[sel] + (rot - rel) * w_
                nn = N_[sel]; N_[sel] = np.stack([nn[:, 0] * c_ - nn[:, 1] * s_, nn[:, 0] * s_ + nn[:, 1] * c_, nn[:, 2]], 1)
            APs.append(Q_); ANs.append(N_)
        # NB31: the cap tops (y >= CAP_Y) are tested against the hanging poses only -- with the arm straight out they
        # could not come down past it, so the tips stuck up in game; the sleeve sides/underside keep the bind pose too
        AP_all = np.concatenate(APs); An_all = np.concatenate(ANs); tree_all = cKDTree(AP_all)
        AP = np.concatenate(APs[1:]); An = np.concatenate(ANs[1:]); tree = cKDTree(AP)
        tree0 = cKDTree(P[A]); sw_ = SHARED_W[0]
        # NB28: lo model -- jersey verts that follow the (held) upper-arm bone keep only part of the x slim, faded
        # by that weight, so the sleeve does not step against the arm
        if sw_.any():
            ks = 1.0 - np.clip(sw_ * 1.5, 0, 1)
            nx = x + (nx - x) * ks
        mv = (np.abs(nx - x) + np.abs(ny - y) + np.abs(nz - z) > 1e-3) & ~A & (np.abs(x) > 15)
        ids = np.nonzero(mv)[0]
        t = np.ones(len(P))
        D = np.stack([nx - x, ny - y, nz - z], 1)   # (after the lo sleeve fade)
        for i in ids:
            lo_, hi_ = 0.0, 1.0
            if sw_[i] > 0.2:
                tr_, AP_, An_ = tree0, P[A], Nrm[A]      # sleeve that follows the upper-arm bone: resting arm only
            elif CAP_BIND_ONLY and P[i, 1] >= CAP_Y:
                tr_, AP_, An_ = tree0, P[A], Nrm[A]          # NB38: cap tops only kept clear of the resting arm --
                                                             # the hanging-pose check held the outer ends up (flare)
            else:
                tr_, AP_, An_ = tree_all, AP_all, An_all     # NB32: bind pose + hanging poses for everything (GS101)
            clr = CAP_CLEAR if P[i, 1] >= CAP_Y else ARM_CLEAR   # NB32: pad tops may come closer to the arm (tips)
            if CAP_FREE and P[i, 1] >= CAP_Y:
                continue                                  # NB38: cap tops not held up by the arm at all
            def ok(tt):
                q = P[i] + D[i] * tt
                if CLEAR_TEST == 'nearest':
                    # NB38 BUG FIX: the 4-neighbour test flagged cap points ABOVE the arm as inside (neighbours'
                    # normals point sideways), which held the pad ends up -- the flare.  Nearest arm point only.
                    dist, jj = tr_.query(q, k=1)
                    return dist > 2.5 or (q - AP_[jj]) @ An_[jj] >= clr
                dd, j = tr_.query(q, k=4)
                return all((q - AP_[jj]) @ An_[jj] >= clr or dist > 4.0 for dist, jj in zip(dd, j))
            if ok(1.0):
                continue
            for _ in range(8):
                mid = (lo_ + hi_) / 2
                lo_, hi_ = (mid, hi_) if ok(mid) else (lo_, mid)
            t[i] = lo_
        nb = cKDTree(P)
        ts = t.copy()
        for i in np.nonzero(t < 1)[0]:
            for j in nb.query_ball_point(P[i], ARM_SMOOTH):
                ts[j] = min(ts[j], t[i] + np.linalg.norm(P[j] - P[i]) / ARM_SMOOTH)   # NB28: wider, gentler (jagged tips)
        ts = np.where(A, 1.0, np.clip(ts, 0, 1))
        nx = x + (nx - x) * ts; ny = y + (ny - y) * ts; nz = z + (nz - z) * ts
        if report is not None:
            report['arm_clear_limited'] = int((ts < 0.999).sum())
    moved = 0
    for i in np.nonzero((np.abs(nx - x) > 1e-4) | (np.abs(ny - y) > 1e-4) | (np.abs(nz - z) > 1e-4))[0]:
        q = np.array([nx[i], ny[i], nz[i]])
        qq = np.clip(np.round((q - C) / S * 32767), -32767, 32767)
        struct.pack_into('>3h', out, s0['start'] + i * 8, int(qq[0]), int(qq[1]), int(qq[2])); moved += 1
    if report is not None:
        report.update(roles=roles, edge_back=float(eb), edge_front=float(ef), moved=moved,
                      stock_back=[round(float(v), 1) for v in T0['b'][::4]],
                      target_back=[round(float(v), 1) for v in Tb[::4]])
    return moved


HEAD_DROP_ = 5.0     # (see HEAD_DROP above): lower the head bone (and so the head + helmet of every player) this much


def lower_head_bone(d, out, drop=HEAD_DROP):
    """player_lo hierarchy: 'def_head' local offset (vector_b) y -= drop.  The bind position (vector_a) is kept,
    so anything skinned / attached to the head bone is drawn `drop` lower (if the game builds bones from the
    stored local offsets).  Returns the record or None (hi model has no head bone)."""
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    h = [x for x in sc['nodes'] if x['meshes']][0].get('hierarchy') or {}
    for r in h.get('records', []):
        if r['name'] == 'def_head':
            o = r['offset']
            # record layout: find vector_b (4 floats) by value after vector_a
            vb = struct.pack('>4f', *r['vector_b'])
            k = bytes(d).find(vb, o, o + 0x30)
            assert k > 0, 'vector_b not found'
            y = struct.unpack_from('>f', d, k + 4)[0]
            struct.pack_into('>f', out, k + 4, y - drop)
            return (r['name'], round(y, 2), round(y - drop, 2), hex(k))
    return None


CAP_RESKIN = 1.0      # NB37
CAP_RESKIN_Y = (44.0, 50.0)
PAD_RESKIN = 1.0      # NB33


def pad_reskin(d, out, frac=PAD_RESKIN):
    """NB33 (user: the outer shoulder still kinks up in game, whatever the bind shape): the game raises the
    shoulder-pad-top bones in its poses.  Move that skin weight onto the thorax bone, so the pad tops stay with the
    chest.  Pad-top bones: bones of the torso draw centred off the middle (|x| > 12) and high (y > 48); thorax: the
    highest centred (|x| < 5) torso bone.  Sleeve/upper-arm bones (lower) keep their weights, so sleeves still
    follow the arms."""
    n, m, s0, C, S, P, dr, idx = _mesh(d)
    V = m['vertex_count']; st = m['streams'][1]['start']
    B = np.frombuffer(bytes(out), np.uint8, V * 24, st).reshape(-1, 24)[:, 16:24].copy()
    w = dr[_roles(P, dr)['torso']]; own = {}
    for i in range(w[5], w[5] + w[6]):
        for j in range(4):
            if B[i, 4 + j] > 40:
                own.setdefault(int(B[i, j]), []).append(i)
    cen = {b: P[v].mean(0) for b, v in own.items()}
    pads = [b for b, c in cen.items() if abs(c[0]) > 12 and c[1] > 48]
    thor = max((b for b, c in cen.items() if abs(c[0]) < 5), key=lambda b: cen[b][1])
    # NB37 (user: the outer pad ends still flare up in game): the lower off-centre shoulder bones (hi 132/168,
    # lo 30/90/33/93) also lift the cap ends.  On the jersey (not the arm draws) their weight is moved to the
    # thorax too, ramped by height: none below y 44, all above y 50 -- the sleeve below still follows the arm.
    side = [b for b, c in cen.items() if abs(c[0]) > 12 and b not in pads]
    arms = set(k for k, w_ in enumerate(dr) if w_[6] and np.abs(P[w_[5]:w_[5] + w_[6], 0]).max() > 60 and P[w_[5]:w_[5] + w_[6], 1].min() > 0)
    in_arm = np.zeros(V, bool)
    for k in arms:
        in_arm[dr[k][5]:dr[k][5] + dr[k][6]] = True
    ramp = np.clip((P[:, 1] - CAP_RESKIN_Y[0]) / (CAP_RESKIN_Y[1] - CAP_RESKIN_Y[0]), 0, 1); ramp = ramp * ramp * (3 - 2 * ramp)
    changed = 0
    for i in range(V):
        ws = {}
        for j in range(4):
            if B[i, 4 + j]:
                ws[int(B[i, j])] = ws.get(int(B[i, j]), 0) + int(B[i, 4 + j])
        fr = {b: frac for b in pads}
        if CAP_RESKIN and not in_arm[i]:
            fr.update({b: CAP_RESKIN * ramp[i] for b in side})
        moved = sum(ws.get(b, 0) * f_ for b, f_ in fr.items())
        if moved <= 0:
            continue
        for b, f_ in fr.items():
            if b in ws:
                ws[b] *= (1 - f_)
        ws[thor] = ws.get(thor, 0) + moved
        items = sorted(((b, v) for b, v in ws.items() if v > 0.5), key=lambda t: -t[1])[:4]
        tot = sum(v for _, v in items); q = [int(round(v * 255 / tot)) for _, v in items]
        q[0] += 255 - sum(q)
        # NB35 BUG FIX: the game packs influences at the END of the 4 slots (stock: [0,0,81,6, 0,0,77,178]); writing
        # them first left the used slots empty -> those vertices collapsed to the origin (spikes to midfield, GS104/105)
        items = items[::-1]
        idx_ = [0] * (4 - len(items)) + [b for b, _ in items]; wq = [0] * (4 - len(items)) + q[::-1]
        out[st + i * 24 + 16:st + i * 24 + 24] = bytes(idx_ + wq); changed += 1
    return {'pads': pads, 'thorax': thor, 'vertices': changed}


POSED_LEVEL = False    # NB38 (no effect)
POSED_ANGLE = 60.0


def posed_level(src, out, iters=5, drop=1.5, x0=14.0, x1=27.0):
    """NB38 (user: ends still flare up in game): pose the edited body with the arms down (posed.py model: arm +
    humerus-weighted vertices rotated about the shoulder), and wherever the shoulder top rises above a straight
    line sloping down `drop` cm from |x| x0 to x1 (then the stock fall-off), lower those vertices in the bind pose.
    Torso / pad / stripe draws only; arm-only vertices untouched.  Corrections smoothed over 3 cm."""
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'player_tools'))
    import posed
    from scipy.spatial import cKDTree
    n, m, s0, C, S, P0, dr, idx = _mesh(src)
    af = arm_fraction(src, P0, dr)
    arms = set(k for k, w_ in enumerate(dr) if w_[6] and np.abs(P0[w_[5]:w_[5] + w_[6], 0]).max() > 60)
    elig = np.zeros(len(P0), bool)
    for k, w_ in enumerate(dr):
        if k not in arms:
            elig[w_[5]:w_[5] + w_[6]] = True
    elig &= (af < 0.5) & (np.abs(P0[:, 0]) > x0 - 4) & (P0[:, 1] > 40)
    tree = cKDTree(P0); nb = tree.query_ball_point(P0, 3.0)
    rep = []
    for it in range(iters):
        Pc = _mesh(bytes(out))[5]
        Q = posed.posed_tris(bytes(out), POSED_ANGLE)
        ax = np.abs(Q[:, 0])
        y0 = np.median(Q[elig & (np.abs(ax - x0) < 1.0), 1].max() if (elig & (np.abs(ax - x0) < 1.0)).any() else 52.0)
        line = y0 - drop * np.clip((ax - x0) / (x1 - x0), 0, 1)
        exc = np.where(elig & (ax > x0), np.maximum(Q[:, 1] - line, 0), 0.0)
        # smooth (max-preserving-ish): average with neighbours
        ex2 = np.array([exc[j].mean() if len(j) else 0 for j in nb]); ex2 = np.maximum(ex2, exc * 0.6)
        ex2[~elig] = 0
        rep.append(round(float(exc.max()), 2))
        if exc.max() < 0.15:
            break
        Pn = Pc.copy(); Pn[:, 1] -= ex2 * 0.9
        q = np.clip(np.round((Pn - C) / S * 32767), -32767, 32767)
        for i in np.nonzero(ex2 > 1e-4)[0]:
            struct.pack_into('>3h', out, s0['start'] + i * 8, *map(int, q[i]))
    return rep
