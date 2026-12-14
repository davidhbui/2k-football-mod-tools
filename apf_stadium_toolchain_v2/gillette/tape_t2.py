"""T2 (user 2026-10-26): long turf tape from the two forearm pieces (wrist 8 = white, wrist 9 = black, wrist 10 = team).
The forearm pieces (hi 15/16 right, 33/34 left; lo 14/15, 33/34) have ~130-146 vertices - about as dense as the arm skin
over the same stretch - so moving them to run from TAPE_ABOVE_ELBOW cm above the elbow to just past the wrist stretches
them only ~10%.  Placement / fit / skin weights use sleeves_sl1.apply (smooth centreline, envelope = arm skin, angular +
along-arm windows so the flat facets stay outside the skin, weights from a snapshot of the stock sleeve shell).
Only these two pieces per side are touched.
T3: the tape covers only the BACK of the arm (ARC degrees, centred where the stock elbow-12 patch sits): every vertex's
angle round the arm is squeezed into that arc, the piece's closing edge becomes a chord through the inside of the arm
(hidden by the skin, excluded from shading)."""
import numpy as np
import sleeves_sl1 as SL

TAPE_ABOVE_ELBOW = 7.0
START_BELOW_HEM = None    # T5 far model: start at the short sleeve's hem (set by the build)
PAST_WRIST = 1.5          # cm: runs under the glove cuff so no skin gap at the wrist
OFF = 0.15
ARC = 100.0               # T6 (T3: 180, T4/T5: 150)
_T5_ARC = 150.0               # degrees of the arm the tape covers (back/outside)  (T3: 180)
ELBOW_DENSITY = 0.0       # (T4 tried 2.0: worse in the bend test)
ELBOW_SIGMA = 6.0
INTERP_WEIGHTS = True     # T4: skin weights blended from the skin under each vertex (not copied from the nearest one)
ELBOW_LIFT = 0.0         # (T4 tried 0.35-0.6: no real gain; the hi model uses tape_paint instead)


def ranges(arm):
    t0 = max(arm.t_elbow - TAPE_ABOVE_ELBOW, arm.t_hem + START_BELOW_HEM if START_BELOW_HEM is not None else -1e9) if START_BELOW_HEM is None else arm.t_hem + START_BELOW_HEM; t1 = arm.t_wrist + PAST_WRIST
    return {'sleeve_a': (t0, t1, OFF), 'sleeve_b': (t0, t1, OFF)}


def _centres(d, arms):
    """per side: angle round the arm of the stock elbow-12 patch (the back of the arm, where turf tape goes)."""
    import shoulder_reshape as SR, tape_t1 as TT
    P, dr = SR._mesh(d)[5:7]; out = {}
    for sg, (k, ks, env) in TT._patch_draws(P, dr).items():
        _, th, _ = arms[sg].coords(P[dr[k][5]:dr[k][5] + dr[k][6]]); out[sg] = float(np.angle(np.exp(1j * th).mean()))
    return out


def apply(d, arms, arc=ARC):
    cen = _centres(d, arms)
    def squeeze(th, arm, sg):
        c = cen[sg]; rel = (th - (c + np.pi)) % (2 * np.pi)              # 0..2pi starting at the FRONT of the arm
        return c - np.radians(arc) / 2 + rel * (np.radians(arc) / (2 * np.pi))
    def tmap(u, T0, T1, arm):
        # rows spread by a density that peaks at the elbow: invert the cumulative density
        tt = np.linspace(T0, T1, 400); dens = 1 + ELBOW_DENSITY * np.exp(-((tt - arm.t_elbow) / ELBOW_SIGMA) ** 2)
        cdf = np.concatenate([[0], np.cumsum((dens[1:] + dens[:-1]) / 2 * np.diff(tt))]); cdf /= cdf[-1]
        return float(np.interp(u, cdf, tt))
    def lift(t, th, arm, sg):
        back = np.cos(np.angle(np.exp(1j * (th - cen[sg]))))
        return ELBOW_LIFT * np.exp(-((t - arm.t_elbow) / ELBOW_SIGMA) ** 2) * max(back, 0.0)
    orig = SL.ranges
    try:
        SL.ranges = ranges
        if arc < 359: SL.THETA_MAP.update(sleeve_a=squeeze, sleeve_b=squeeze)
        if ELBOW_DENSITY: SL.T_MAP.update(sleeve_a=tmap, sleeve_b=tmap)
        if ELBOW_LIFT: SL.OFF_FN.update(sleeve_a=lift, sleeve_b=lift)
        if INTERP_WEIGHTS: SL.WEIGHTS_INTERP.update({'sleeve_a', 'sleeve_b'})
        return SL.apply(d, arms=arms)
    finally:
        SL.ranges = orig; SL.THETA_MAP.clear(); SL.T_MAP.clear(); SL.OFF_FN.clear(); SL.WEIGHTS_INTERP.clear()
