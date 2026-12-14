"""NB31 (user: turf tape only a patch on the elbow -- players run it up and down the arm): the elbow-tape pieces
(the short draws wrapped round the elbow, x 37..53) are stretched along the arm by TAPE_STRETCH about their
middle.  Each vertex keeps its angle round the arm and its height above the skin, so after stretching it is put
back that far above the skin at its new place; its skin weights are copied from the nearest arm-skin vertex so it
bends with the arm there.  UVs stay (the tape texture stretches with it)."""
import struct
import numpy as np
import shoulder_reshape as SR

TAPE_STRETCH = 2.0
TAPE_MIN_OFF = 0.7      # cm above the (smoothed) skin -- below this the skin poked through


def _pieces(P, dr):
    tape, skin = {1: [], -1: []}, {1: [], -1: []}
    for k, w in enumerate(dr):
        if not w[6]:
            continue
        Q = P[w[5]:w[5] + w[6]]; sg = 1 if Q[:, 0].mean() > 0 else -1; ax = np.abs(Q[:, 0])
        if ax.min() > 35 and ax.max() < 55 and ax.max() - ax.min() > 8 and Q[:, 1].min() > 20 and w[6] < 200:
            tape[sg].append(k)
        elif ax.min() < 30 and ax.max() > 65 and w[6] > 200:
            skin[sg].append(k)
    return tape, skin


def apply(d, out, stretch=TAPE_STRETCH):
    n, m, s0, C, S, P0, dr, idx = SR._mesh(d)
    P = SR._mesh(bytes(out))[5]                    # current (already reshaped) positions
    V = m['vertex_count']; s1 = m['streams'][1]
    BW = np.frombuffer(bytes(out), np.uint8, V * 24, s1['start']).reshape(V, 24)[:, 16:24].copy()
    tape, skin = _pieces(P, dr)
    rep = {}
    for sg in (1, -1):
        if not tape[sg] or not skin[sg]:
            continue
        sk = np.concatenate([np.arange(dr[k][5], dr[k][5] + dr[k][6]) for k in skin[sg]])
        tv = np.concatenate([np.arange(dr[k][5], dr[k][5] + dr[k][6]) for k in tape[sg]])
        SP = P[sk]; ax_s = np.abs(SP[:, 0])
        def _sel(x):
            for wdt in (1.5, 3.0, 5.0, 8.0):
                s = np.abs(ax_s - x) < wdt
                if s.sum() >= 8:
                    return s
            return np.abs(ax_s - x) < 20
        def centre(x):
            return SP[_sel(x)][:, 1:].mean(0)
        def skin_r(x, th):
            # smooth radius: cosine-weighted mean of the skin radius round the arm at this x (no spikes)
            s = _sel(x); c = SP[s][:, 1:].mean(0); rel = SP[s][:, 1:] - c
            a = np.arctan2(rel[:, 1], rel[:, 0]); r = np.hypot(rel[:, 0], rel[:, 1])
            dth = np.abs((a - th + np.pi) % (2 * np.pi) - np.pi)
            near = dth < np.radians(35)
            return float(np.percentile(r[near], 85)) if near.sum() >= 3 else float(np.percentile(r, 85)), c
        xs = np.abs(P[tv, 0]); xm = (xs.min() + xs.max()) / 2
        newP = P[tv].copy()
        for j, v in enumerate(tv):
            x = abs(P[v, 0]); c0 = centre(x)
            rel = P[v, 1:] - c0; th = np.arctan2(rel[1], rel[0]); r = np.hypot(*rel)
            r0, _ = skin_r(x, th); off = r - r0
            x2 = xm + (x - xm) * stretch
            r1, c1 = skin_r(x2, th)
            yz = c1 + (r1 + float(np.clip(off, TAPE_MIN_OFF, 1.2))) * np.array([np.cos(th), np.sin(th)])
            newP[j] = [sg * x2, yz[0], yz[1]]
            near = sk[np.argmin(np.linalg.norm(P[sk] - newP[j], axis=1))]
            BW[v] = BW[near]
        for j, v in enumerate(tv):
            qq = np.clip(np.round((newP[j] - C) / S * 32767), -32767, 32767)
            struct.pack_into('>3h', out, s0['start'] + v * 8, *map(int, qq))
            out[s1['start'] + v * 24 + 16:s1['start'] + v * 24 + 24] = bytes(BW[v])
        rep[sg] = (tape[sg], round(float(np.abs(newP[:, 0]).min()), 1), round(float(np.abs(newP[:, 0]).max()), 1))
    return rep
