"""SF1: SpeedFlex surface detail.  Vents traced on the side product render (front = left, px) and mapped with
helmet_sf.render_to_helmet; panel / band seams from helmet_sf's flex panel and ledge definitions."""
import numpy as np
import f7_paint as FP
import helmet_sf as HS
sm = FP.sm
SLOT_D = 0.07
SEAM_D, SEAM_W, SEAM_DARK = 0.08, 0.18, 0.22
VENTS = [
    [(1075, 100), (1130, 112), (1225, 140), (1222, 152), (1130, 128), (1072, 112)],   # crown slot
    [(770, 238), (800, 236), (850, 282), (925, 300), (920, 312), (840, 300)],         # upper chevron vent
    [(1362, 250), (1378, 250), (1470, 375), (1462, 400), (1418, 400), (1385, 330)],   # rear triangle vent
    [(1475, 615), (1545, 600), (1550, 622), (1490, 640)],                             # rear-lower slot
    [(935, 700), (1000, 692), (1140, 700), (1150, 735), (1020, 740), (940, 728)],     # jaw vent
]
NOTCH_R = 0.45             # round notches at the flex panel's rear corners


def poly(pts):
    Z, Y = HS.render_to_helmet([a for a, b in pts], [b for a, b in pts]); return np.stack([Z, Y], 1)


def features(pos, nor):
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    D = np.full(len(p), 9.9)
    # flex panel outline (geometry raises the inside; the seam gives the crisp gap)
    fd = np.abs(HS.flex_dist(p)); D = np.minimum(D, np.where(HS.phi(p) > 20, fd, 9.9))
    # crown band seams: |x| = 6.3 widening to 8 down the back, from the panel's rear (phi 92) to the ledge
    f = HS.phi(p); xb = 6.3 + 1.7 * sm((f - 110) / 50)
    D = np.minimum(D, np.where((f > 92) & (y > HS.ledge_y(z) + 0.3), np.abs(ax - xb), 9.9))
    # ledge seam (back, fading toward the jaw)
    dl = np.abs(y - HS.ledge_y(z)); D = np.minimum(D, np.where(z < 3.5, dl, 9.9))
    g = np.exp(-(D / SEAM_W) ** 2)
    h -= SEAM_D * g; occ *= 1 - SEAM_DARK * g
    # notches at the panel's rear corners
    k = None
    for sgn in (1, -1):
        cx = globals().get('NOTCH_X', 4.6); cphi = 92.0
        r = np.linalg.norm(p[:, 1:] - HS.HC[1:], axis=1)
        dd = np.hypot(ax - cx, np.radians(f - cphi) * r)
        inside = sm((NOTCH_R - dd) / 0.12 + 0.5)
        h -= SLOT_D * inside; occ *= 1 - 0.7 * inside
        break
    side = sm((ax - 4.0) / 1.5)
    from matplotlib.path import Path as MP
    for V in VENTS:
        P_ = poly(V); ins = MP(P_).contains_points(zy).astype(float)
        dd = FP.poly_dist(zy, [tuple(q) for q in np.vstack([P_, P_[:1]])])
        inside = np.where(ins > 0, sm(dd / 0.12), 0) * side
        h -= SLOT_D * inside; occ *= 1 - 0.85 * inside
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok


# SF1c: jaw vent wrapped round the real ear hole (centre z -1.2, y 1.0, r ~1.6) so the hole reads as part of it.
JAW_ZY = [(-3.4, 0.0), (-2.6, 2.7), (2.0, 2.7), (3.4, 1.4), (2.6, -0.4), (-2.6, -0.6)]
_features_a = features


def features(pos, nor):
    v = VENTS.pop(4) if len(VENTS) == 5 else None
    try:
        H, O, ok = _features_a(pos, nor)
    finally:
        if v is not None: VENTS.insert(4, v)
    p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1)
    from matplotlib.path import Path as MP
    P_ = np.array(JAW_ZY); ins = MP(P_).contains_points(zy).astype(float)
    dd = FP.poly_dist(zy, [tuple(q) for q in np.vstack([P_, P_[:1]])])
    inside = np.where(ins > 0, sm(dd / 0.15), 0) * sm((ax - 6.0) / 1.0)
    H = H.copy(); O = O.copy(); H[ok] -= SLOT_D * inside; O[ok] *= 1 - 0.85 * inside
    return H, O, ok


# SF2: notches at the smaller panel's rear corners; jaw vent true size (~5.8 x 2.1 cm, wider than tall) still
# containing the real ear hole.
NOTCH_X = 3.9
JAW_ZY[:] = [(-3.0, -0.4), (-2.6, 2.3), (1.6, 2.4), (3.2, 1.3), (2.6, -0.5)]
_features_b = features


def features(pos, nor):
    H, O, ok = _features_b(pos, nor)
    return H, O, ok


# SF3 (user: centre ridges in the wrong place; rear wireframe 0005).  The crown band edge IS the inner edge of the rear
# triangle vents (|x| 6.1); at the vent bottoms it turns outward horizontally.  Rear vents and the two lower slots
# are defined in the rear view (|x|, y) for the back of the shell.
BAND_X, BAND_Y0 = 6.1, 10.2
REAR_VENT = [(6.1, 14.6), (6.6, 14.9), (8.8, 10.6), (8.5, 10.2), (6.1, 10.2)]
REAR_SLOT = [(3.6, 6.7), (6.3, 6.9), (6.5, 6.4), (3.9, 6.2)]
del VENTS[2:4]                 # side-render rear vent / rear-low slot replaced


def features(pos, nor):
    import helmet_sf as HS2
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    f = HS2.phi(p)
    D = np.full(len(p), 9.9)
    D = np.minimum(D, np.where(f > 20, np.abs(HS2.flex_dist(p)), 9.9))                          # flex panel gap
    D = np.minimum(D, np.where((f > 92) & (y > BAND_Y0), np.abs(ax - BAND_X), 9.9))              # crown band edges
    D = np.minimum(D, np.where((ax > BAND_X) & (ax < 10.0) & (z < -3.0), np.abs(y - BAND_Y0), 9.9))   # turn-out under the vents
    D = np.minimum(D, np.where(z < 3.5, np.abs(y - HS2.ledge_y(z)), 9.9))                         # ledge
    g = np.exp(-(D / SEAM_W) ** 2) * sm((10.5 - ax) / 1.0 + (z < -3.0) * 9)
    h -= SEAM_D * g; occ *= 1 - SEAM_DARK * g
    r = np.linalg.norm(p[:, 1:] - HS2.HC[1:], axis=1)
    dd = np.hypot(ax - NOTCH_X, np.radians(f - 92.0) * r)
    inside = sm((NOTCH_R - dd) / 0.12 + 0.5); h -= SLOT_D * inside; occ *= 1 - 0.7 * inside
    from matplotlib.path import Path as MP
    def cut(inside):
        nonlocal h, occ
        h -= SLOT_D * inside; occ *= 1 - 0.85 * inside
    side = sm((ax - 4.0) / 1.5)
    for V in VENTS:
        P_ = poly(V); ins = MP(P_).contains_points(zy).astype(float)
        dd = FP.poly_dist(zy, [tuple(q) for q in np.vstack([P_, P_[:1]])]); cut(np.where(ins > 0, sm(dd / 0.12), 0) * side)
    back = sm((-3.0 - z) / 1.5)
    xy = np.stack([ax, y], 1)
    for V in (REAR_VENT, REAR_SLOT):
        P_ = np.array(V); ins = MP(P_).contains_points(xy).astype(float)
        dd = FP.poly_dist(xy, [tuple(q) for q in np.vstack([P_, P_[:1]])]); cut(np.where(ins > 0, sm(dd / 0.12), 0) * back)
    P_ = np.array(JAW_ZY); ins = MP(P_).contains_points(zy).astype(float)
    dd = FP.poly_dist(zy, [tuple(q) for q in np.vstack([P_, P_[:1]])]); cut(np.where(ins > 0, sm(dd / 0.15), 0) * sm((ax - 6.0) / 1.0))
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok


# SF4: defined shapes -- panel edges as crisp bevelled steps (raised side up, dark corner on the low side), full
# depth; slots with a dark bevelled rim; rear triangle vents ~60 % of SF3 (they read far too big in game).
STEP_H, STEP_W, CORNER_DARK = 0.30, 0.22, 0.45
SLOT_D2 = 0.18
REAR_VENT[:] = [(6.1, 13.9), (6.4, 14.1), (7.9, 11.1), (7.7, 10.8), (6.1, 10.8)]
REAR_SLOT[:] = [(3.9, 6.65), (5.9, 6.8), (6.1, 6.45), (4.1, 6.3)]


def features(pos, nor):
    import helmet_sf as HS2
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    def step(sd, mask=1.0):
        """sd: signed distance, + on the raised side."""
        nonlocal h, occ
        hi = sm(sd / STEP_W + 0.5)
        near = sm((1.2 - np.abs(sd)) / 0.6)
        h += STEP_H * (hi - 0.5) * near * mask
        occ *= 1 - CORNER_DARK * np.exp(-((sd + 0.15) / 0.22) ** 2) * (sd < 0.1) * mask
    f = HS2.phi(p)
    step(HS2.raised_dist(p), sm((f - 20) / 6))   # SF6: flex + band as one surface
    step(HS2.flex_open_dist(p), sm((f - 20) / 6) * HS2.flex_fade(p))   # SF6b: flex plate on the band, open back
    back = sm((HS2.LEDGE_Z[0] - z) / (HS2.LEDGE_Z[0] - HS2.LEDGE_Z[1]))
    step(HS2.ledge_y(z) - y, back * sm((y + 2.5) / 1.0))
    r = np.linalg.norm(p[:, 1:] - HS2.HC[1:], axis=1)
    from matplotlib.path import Path as MP
    def cut(inside, rim):
        nonlocal h, occ
        h -= SLOT_D2 * inside; occ *= (1 - 0.9 * inside) * (1 - 0.35 * rim)
    def poly_cut(P_, q, mask):
        ins = MP(P_).contains_points(q).astype(float)
        dd = FP.poly_dist(q, [tuple(t) for t in np.vstack([P_, P_[:1]])])
        cut(np.where(ins > 0, sm(dd / 0.12), 0) * mask, np.exp(-(dd / 0.18) ** 2) * mask)
    dd = np.hypot(ax - NOTCH_X, np.radians(f - 92.0) * r)
    cut(sm((NOTCH_R - dd) / 0.12 + 0.5), 0 * dd)
    side = sm((ax - 4.0) / 1.5)
    for V in VENTS: poly_cut(poly(V), zy, side)
    backv = sm((-3.0 - z) / 1.5); xy = np.stack([ax, y], 1)
    for V in (REAR_VENT, REAR_SLOT): poly_cut(np.array(V), xy, backv)
    poly_cut(np.array(JAW_ZY), zy, sm((ax - 6.0) / 1.0))
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok
STEP_H = 0.40


# SF7: one outline for flex + band (union), band edges converge to the notches; belt edge fades toward the face;
# ledge: raised ABOVE the line (overhang).
def features(pos, nor):
    import helmet_sf as HS2
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    def step(sd, mask=1.0):
        nonlocal h, occ
        hi = sm(sd / STEP_W + 0.5); near = sm((1.2 - np.abs(sd)) / 0.6)
        h += STEP_H * (hi - 0.5) * near * mask
        occ *= 1 - CORNER_DARK * np.exp(-((sd + 0.15) / 0.22) ** 2) * (sd < 0.1) * mask
    f = HS2.phi(p)
    fd = HS2.flex_dist(p); nd = np.minimum(HS2.band_x(p) - ax, (f - 70.0) * 0.3); bd = HS2.belt_y(p) - y
    sd = np.maximum(np.maximum(fd, nd), bd)
    mask = sm((f - 20) / 6) * np.where(bd >= np.maximum(fd, nd), HS2.belt_fade(p), 1.0)
    step(sd, mask)
    back = sm((HS2.LEDGE_Z[0] - z) / (HS2.LEDGE_Z[0] - HS2.LEDGE_Z[1]))
    step(y - HS2.ledge_y(z), back * sm((y + 2.5) / 1.0))
    r = np.linalg.norm(p[:, 1:] - HS2.HC[1:], axis=1)
    from matplotlib.path import Path as MP
    def cut(inside, rim):
        nonlocal h, occ
        h -= SLOT_D2 * inside; occ *= (1 - 0.9 * inside) * (1 - 0.35 * rim)
    def poly_cut(P_, q, m):
        ins = MP(P_).contains_points(q).astype(float)
        dd = FP.poly_dist(q, [tuple(t) for t in np.vstack([P_, P_[:1]])])
        cut(np.where(ins > 0, sm(dd / 0.12), 0) * m, np.exp(-(dd / 0.18) ** 2) * m)
    dd = np.hypot(ax - NOTCH_X, np.radians(f - 92.0) * r)
    cut(sm((NOTCH_R - dd) / 0.12 + 0.5), 0 * dd)
    side = sm((ax - 4.0) / 1.5)
    for V in VENTS: poly_cut(poly(V), zy, side)
    backv = sm((-3.0 - z) / 1.5); xy = np.stack([ax, y], 1)
    for V in (REAR_VENT, REAR_SLOT): poly_cut(np.array(V), xy, backv)
    poly_cut(np.array(JAW_ZY), zy, sm((ax - 6.0) / 1.0))
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok


# SF8: flex plate = separate piece.  Recessed dark gap along its sides + front (not across the back), ending in a
# hook ring at each rear corner; ridge edge step everywhere except under the plate.
GAP_W, GAP_D, GAP_DARK = 0.22, 0.22, 0.55
HOOK_R, HOOK_C = 0.42, (3.55, 92.0)
_features_sf7 = features


def features(pos, nor):
    import helmet_sf as HS2
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    def step(sd, mask=1.0):
        nonlocal h, occ
        hi = sm(sd / STEP_W + 0.5); near = sm((1.2 - np.abs(sd)) / 0.6)
        h += STEP_H * (hi - 0.5) * near * mask
        occ *= 1 - CORNER_DARK * np.exp(-((sd + 0.15) / 0.22) ** 2) * (sd < 0.1) * mask
    f = HS2.phi(p); r = np.linalg.norm(p[:, 1:] - HS2.HC[1:], axis=1)
    fd = HS2.flex_dist(p); fo = HS2.flex_open_dist(p)
    nd = np.minimum(HS2.band_x(p) - ax, (f - 70.0) * 0.3); bd = HS2.belt_y(p) - y
    sdb = np.maximum(nd, bd)
    under = sm((fo + 0.6) / 0.4) * sm((95 - f) / 4)                      # inside / at the plate: no ridge step
    step(sdb, sm((f - 20) / 6) * (1 - under) * np.where(bd >= nd, HS2.belt_fade(p), 1.0))
    # plate: gap along sides + front (open back), then hook rings
    gap = np.abs(fo) * (f < 92.5) + 9.9 * (f >= 92.5)
    hd = np.abs(np.hypot(ax - HOOK_C[0], np.radians(f - HOOK_C[1]) * r) - HOOK_R)
    hook_half = (f >= 90.0)
    gap = np.minimum(gap, np.where(hook_half, hd, 9.9))
    g = np.exp(-(gap / GAP_W) ** 2) * sm((f - 20) / 6)
    h += 0.10 * sm(fo / 0.2 + 0.5) * HS2.flex_fade(p) - GAP_D * g
    occ *= 1 - GAP_DARK * g
    back = sm((HS2.LEDGE_Z[0] - z) / (HS2.LEDGE_Z[0] - HS2.LEDGE_Z[1]))
    step(y - HS2.ledge_y(z), back * sm((y + 2.5) / 1.0))
    from matplotlib.path import Path as MP
    def cut(inside, rim):
        nonlocal h, occ
        h -= SLOT_D2 * inside; occ *= (1 - 0.9 * inside) * (1 - 0.35 * rim)
    def poly_cut(P_, q, m):
        ins = MP(P_).contains_points(q).astype(float)
        dd = FP.poly_dist(q, [tuple(t) for t in np.vstack([P_, P_[:1]])])
        cut(np.where(ins > 0, sm(dd / 0.12), 0) * m, np.exp(-(dd / 0.18) ** 2) * m)
    side = sm((ax - 4.0) / 1.5)
    for V in VENTS: poly_cut(poly(V), zy, side)
    backv = sm((-3.0 - z) / 1.5); xy = np.stack([ax, y], 1)
    for V in (REAR_VENT, REAR_SLOT): poly_cut(np.array(V), xy, backv)
    poly_cut(np.array(JAW_ZY), zy, sm((ax - 6.0) / 1.0))
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok


# SF9: clean.  Flex plate: dark gap round sides + front, open back (no hooks).  Centre band on the back only: soft
# painted step between the rear vents (straight edges from the plate's rear corners out to the vents).  Ledge step.
# Vents.  Wide soft bevels so edges stay straight through the stock UV stretch.
def features(pos, nor):
    import helmet_sf as HS2
    ok = ~np.isnan(pos[..., 0]); p = pos[ok]; x, y, z = p.T; ax = np.abs(x); zy = np.stack([z, y], 1)
    h = np.zeros(len(p)); occ = np.ones(len(p))
    f = HS2.phi(p)
    def step(sd, mask, hgt=0.25, w=0.35, dark=0.25):
        nonlocal h, occ
        hi = sm(sd / w + 0.5); near = sm((1.5 - np.abs(sd)) / 0.7)
        h += hgt * (hi - 0.5) * near * mask
        occ *= 1 - dark * np.exp(-((sd + 0.2) / 0.3) ** 2) * (sd < 0.1) * mask
    # flex plate gap (sides + front), fades out over the plate's back edge
    fd = HS2.flex_dist(p)
    g = np.exp(-(np.abs(fd) / 0.2) ** 2) * sm((84.0 - f) / 3.0) * sm((f - 30.0) / 5.0)
    h += 0.15 * sm(fd / 0.25 + 0.5) * sm((88.0 - f) / 4.0) - 0.20 * g; occ *= 1 - 0.55 * g
    # centre band (back): half-width 3.0 at the plate's rear corners (z ~1) to 6.1 at z -9, straight
    bx = 3.0 + 3.1 * np.clip((1.0 - z) / 10.0, 0, 1)
    sd = bx - ax
    step(sd, sm((f - 86.0) / 4.0) * sm((y - HS2.ledge_y(z) - 0.3) / 0.6))
    # ledge (overhang: raised above the line)
    back = sm((HS2.LEDGE_Z[0] - z) / (HS2.LEDGE_Z[0] - HS2.LEDGE_Z[1]))
    step(y - HS2.ledge_y(z), back * sm((y + 2.5) / 1.0), hgt=0.35, dark=0.35)
    from matplotlib.path import Path as MP
    def poly_cut(P_, q, m):
        nonlocal h, occ
        ins = MP(P_).contains_points(q).astype(float)
        dd = FP.poly_dist(q, [tuple(t) for t in np.vstack([P_, P_[:1]])])
        inside = np.where(ins > 0, sm(dd / 0.15), 0) * m
        h -= SLOT_D2 * inside; occ *= 1 - 0.9 * inside
    side = sm((ax - 4.0) / 1.5)
    for V in VENTS: poly_cut(poly(V), zy, side)
    backv = sm((-3.0 - z) / 1.5); xy = np.stack([ax, y], 1)
    for V in (REAR_VENT, REAR_SLOT): poly_cut(np.array(V), xy, backv)
    poly_cut(np.array(JAW_ZY), zy, sm((ax - 6.0) / 1.0))
    H = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2]); H[ok] = h; O[ok] = occ
    return H, O, ok
