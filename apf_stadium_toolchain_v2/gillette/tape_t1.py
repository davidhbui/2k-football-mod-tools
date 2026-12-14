"""T1 (user 2026-10-26): elbow 12 turf tape -> long turf tape (Kamara look).  Same topology.
The turf tape is the small elbow PATCH draw (hi 11 right / 29 left, lo 12 / 31; ~4 columns x 5 rows covering ~90 deg on
the back of the elbow) - NOT the elbow tube (SL1-SL5 edited the tube by mistake).  Here each patch vertex keeps its
row/column: rows are spread from ~7 cm above the elbow down to the wrist (rows round the elbow stay near it so the bend
still folds), the columns are spread wider round the back/outside of the arm (x WIDEN), and every vertex sits OFFSET cm
outside max(arm skin, stock long sleeve, stock forearm sleeves) so the tape also lies over any sleeve.  Skin weights come
from the nearest arm-skin vertex (snapshot); normals/tangents are rebuilt.  Arm gear other than the tape stays stock."""
import struct, numpy as np
import shoulder_reshape as SR
import sleeves_sl1 as SL

ABOVE_ELBOW = 7.0      # cm of tape above the elbow
WRIST_GAP = 0.5        # cm short of the wrist line
WIDEN = 1.4            # angular spread factor round the arm (90 deg -> ~125 deg)
OFFSET = 0.35          # cm above the envelope
OFFSET_LO = 0.7


def _patch_draws(P, dr):
    """per side: (patch, skin, [envelope draws])."""
    RL = SL.roles(P, dr); out = {}
    for sg, r in RL.items():
        el = r['elbow']; cand = [k for k in (el + 2, el + 3) if k < len(dr) and dr[k][6] in (24, 12)]
        assert len(cand) == 1, (sg, el, cand); out[sg] = (cand[0], r['skin'][0], [r['undershirt'], r['sleeve_a'], r['sleeve_b']])
    return out


def apply(d, arms, ref=None):
    n, m, s0, C, S, P, dr, idx = SR._mesh(d); V = m['vertex_count']; s1 = m['streams'][1]
    out = bytearray(d); st1 = np.frombuffer(bytes(out), np.uint8, V * 24, s1['start']).reshape(V, 24).copy()
    off = OFFSET if V > 4000 else OFFSET_LO; rep = {}
    for sg, (k, ks, env) in _patch_draws(P, dr).items():
        arm = arms[sg]; V0 = P.copy()
        sk = np.arange(dr[ks][5], dr[ks][5] + dr[ks][6]); SP = V0[sk]; SW = st1[sk, 16:24].copy()
        arm.set_skin(V0, SL._tris(dr, idx, ks, V)); R = arm.R.copy()
        for ke in env:
            arm.set_skin(V0, SL._tris(dr, idx, ke, V)); R = np.maximum(R, arm.R)
        arm.R = R
        v0, nv = dr[k][5], dr[k][6]; Q = V0[v0:v0 + nv]; t, th, _ = arm.coords(Q)
        tw = arm.t_wrist - WRIST_GAP; te = arm.t_elbow
        src = [t.min(), te, t.max()]; dst = [te - ABOVE_ELBOW, te, tw]      # rows spread evenly above/below the elbow
        tn = np.interp(t, src, dst)
        c = np.angle(np.exp(1j * th).mean()); thn = c + np.angle(np.exp(1j * (th - c))) * WIDEN
        T = SL._tris(dr, idx, k, V); T = T[(T >= v0).all(1) & (T < v0 + nv).all(1)] - v0
        # angular half-span per vertex (keep flat facets outside the skin) and along-arm half-span
        dth = np.abs(np.angle(np.exp(1j * (thn[T[:, [0, 1, 2]]] - thn[T[:, [1, 2, 0]]]))))
        dtt = np.abs(tn[T[:, [0, 1, 2]]] - tn[T[:, [1, 2, 0]]])
        aw = np.zeros(nv); tw_ = np.zeros(nv)
        for cc in range(3):
            np.maximum.at(aw, T[:, cc], np.maximum(dth[:, cc], dth[:, (cc + 2) % 3]))
            np.maximum.at(tw_, T[:, cc], np.maximum(dtt[:, cc], dtt[:, (cc + 2) % 3]))
        new = np.zeros_like(Q); cen = np.zeros_like(Q)
        for j in range(nv):
            rr = arm.radius(tn[j], thn[j], min(tw_[j] * 0.5, 6.0), min(aw[j] * 0.5, np.radians(40))) + off
            new[j], cen[j] = arm.point(tn[j], thn[j], rr)
        P[v0:v0 + nv] = new
        N = np.zeros((nv, 3)); fn = np.cross(new[T[:, 1]] - new[T[:, 0]], new[T[:, 2]] - new[T[:, 0]])
        for cc in range(3): np.add.at(N, T[:, cc], fn)
        outw = new - cen; N = np.where(((N * outw).sum(1) < 0)[:, None], -N, N)
        N = np.where((np.linalg.norm(N, axis=1) < 1e-9)[:, None], outw, N); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
        ax = np.array([arm.axis_at(q) for q in tn]); Tg = ax - (ax * N).sum(1, keepdims=True) * N; Tg /= np.linalg.norm(Tg, axis=1, keepdims=True) + 1e-12
        for j in range(nv):
            q = np.clip(np.round((new[j] - C) / S * 32767), -32767, 32767)
            struct.pack_into('>3h', out, s0['start'] + (v0 + j) * 8, *map(int, q))
            st1[v0 + j, 16:24] = SW[np.argmin(np.linalg.norm(SP - new[j], axis=1))]
            struct.pack_into('>3h', st1[v0 + j], 0, *map(int, np.round(N[j] * 32767)))
            struct.pack_into('>3h', st1[v0 + j], 8, *map(int, np.round(Tg[j] * 32767)))
        rep[sg] = (k, nv, round(float(tn.min()), 1), round(float(tn.max()), 1), round(float(np.degrees(np.ptp(np.unwrap(thn)))), 0))
    out[s1['start']:s1['start'] + V * 24] = st1.tobytes()
    return bytes(out), rep
