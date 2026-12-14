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
        cx = 4.6; cphi = 92.0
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
