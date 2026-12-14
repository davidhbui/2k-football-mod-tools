"""NB53 (user, GS131: brown patch through the upper sleeve).  Draws 5/14 (and mirrors) of the hi player model are
small cards normally hidden just under the sleeve; the reshaped (slimmer, lower) sleeve left them outside.  Each card
vertex now takes the reshape displacement of the nearest sleeve vertices (stock -> new), plus a small push inward."""
import sys, numpy as np
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
import shoulder_reshape as SR
from scipy.spatial import cKDTree
INSET = 0.4
K = 6


def cards(P0, dr, torso):
    out = []
    for k, w in enumerate(dr):
        if k == torso or not w[6]: continue
        Q = P0[w[5]:w[5] + w[6]]; ax = np.abs(Q[:, 0])
        if ax.min() > 15 and ax.max() < 33 and Q[:, 1].min() > 35 and Q[:, 1].max() < 54.5:
            out.append(k)
    return out


def apply(src, out):
    n, m, s0, C, S, P0, dr, idx = SR._mesh(src)
    P = SR._mesh(bytes(out))[5]; V = len(P)
    torso = SR._roles(P0, dr)['torso']; w = dr[torso]
    tv = np.arange(w[5], w[5] + w[6]); tv = tv[np.abs(P0[tv, 0]) > 12]
    ks = cards(P0, dr, torso)
    if not ks: return {'cards': []}
    cv = np.concatenate([np.arange(dr[k][5], dr[k][5] + dr[k][6]) for k in ks])
    tree = cKDTree(P0[tv]); dd, ii = tree.query(P0[cv], K)
    wgt = 1 / np.maximum(dd, 0.3); wgt /= wgt.sum(1, keepdims=True)
    disp = ((P[tv][ii] - P0[tv][ii]) * wgt[..., None]).sum(1)
    # inward = toward the nearest sleeve vertices' centre line: use the sleeve normal approx (card -> body centre in y/z)
    newP = P.copy(); newP[cv] = P0[cv] + disp
    ctr = np.array([0, 0, 0.0])
    for i, v in enumerate(cv):
        sg = np.sign(P0[v, 0]); c = np.array([P0[v, 0], 40.0, 0.0])      # arm-ish centre line at the same x
        d = newP[v] - c; d[0] = 0; L = np.linalg.norm(d)
        if L > 1e-6: newP[v] -= d / L * INSET
    q = np.clip(np.round((newP - C) / S * 32767), -32767, 32767)
    raw = np.frombuffer(bytes(out), '>i2', V * 4, s0['start']).reshape(-1, 4).copy()
    raw[cv, :3] = q[cv]
    out[s0['start']:s0['start'] + V * 8] = raw.astype('>i2').tobytes()
    return {'cards': ks, 'n': int(len(cv)), 'max_disp': round(float(np.linalg.norm(newP[cv] - P[cv], axis=1).max()), 2)}
