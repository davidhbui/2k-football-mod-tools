"""NB52 (user, GS131: arm skin shows through the sleeve at the shoulder -- the slimmed sleeve slopes in toward the
arm).  Upper-arm skin that sits under the sleeve is pulled in toward the arm's centre line far enough to stay
inside the sleeve in bind pose and in the pseudo game poses (arm lowered 30/55/75 deg).  Only hidden skin moves:
the pull fades out before the sleeve hem."""
import sys, struct, numpy as np
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
import shoulder_reshape as SR
from scipy.spatial import cKDTree
from apf_scne_mesh_writer import expand_strip

MARGIN = 1.0
ANGS = (0.0, 30.0, 55.0, 75.0)
HEM_FADE = 1.0          # fade the pull to zero over this many cm inside the sleeve hem
MAX_PULL = 5.0
PEN_MAX = 4.0
HX = [None]
COV = [None]
RAW = [None]


def _tris(idx, w, V):
    t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3)
    return t[(t < V).all(1)]


def _pose(P, f, ang, J):
    a = np.radians(ang); Q = P.copy()
    for sg in (1, -1):
        sel = (np.sign(P[:, 0]) == sg) & (f > 0); Jc = J * [sg, 1, 1]; rel = P[sel] - Jc
        c, s = np.cos(-sg * a), np.sin(-sg * a)
        rot = np.stack([rel[:, 0] * c - rel[:, 1] * s, rel[:, 0] * s + rel[:, 1] * c, rel[:, 2]], 1)
        Q[sel] = P[sel] + (rot - rel) * f[sel, None]
    return Q


def apply(src, out):
    """src: stock SCNE (roles / weights), out: bytearray with the reshaped mesh (edited in place)."""
    import posed
    n, m, s0, C, S, P0, dr, idx = SR._mesh(src)
    P = SR._mesh(bytes(out))[5]; V = len(P)
    torso = SR._roles(P0, dr)['torso']
    arms = [k for k, w in enumerate(dr) if w[6] and np.abs(P0[w[5]:w[5] + w[6], 0]).max() > 60 and P0[w[5]:w[5] + w[6], 1].min() > 0]
    T = _tris(idx, dr[torso], V)
    hem = np.abs(P[np.unique(T), 0]).max()
    sk = np.unique(np.concatenate([np.arange(dr[k][5], dr[k][5] + dr[k][6]) for k in arms]))
    sk = sk[np.abs(P[sk, 0]) < hem + 1.0]
    ax = np.zeros((len(sk), 3))
    for i, v in enumerate(sk):
        s = sk[(np.abs(np.abs(P[sk, 0]) - abs(P[v, 0])) < 1.0) & (np.sign(P[sk, 0]) == np.sign(P[v, 0]))]
        ax[i] = P[s].mean(0); ax[i, 0] = P[v, 0]
    f, _ = posed.armfrac(src)
    need = np.zeros(len(sk)); cov = np.zeros(len(sk))
    for a in ANGS:
        Q = _pose(P, f, a, posed.J) if a else P.copy()
        Pa = P.copy(); Pa[sk] = ax; Qa = _pose(Pa, f, a, posed.J) if a else Pa
        Pd = P.copy(); Pd[sk] = ax + np.sign(P[sk, 0])[:, None] * [1.0, 0, 0]
        Qd = _pose(Pd, f, a, posed.J) if a else Pd
        A, B, Cc = Q[T[:, 0]], Q[T[:, 1]], Q[T[:, 2]]
        pts = np.concatenate([A + (B - A) * u + (Cc - A) * v for u in np.linspace(0, 1, 10)
                              for v in np.linspace(0, 1 - u, max(2, int(10 * (1 - u))))])
        tree = cKDTree(pts)
        for i, v in enumerate(sk):
            c0 = Qa[v]; dax = Qd[v] - c0; dax /= np.linalg.norm(dax) + 1e-9
            rv = Q[v] - c0; rv_ax = rv @ dax; rv_perp = rv - rv_ax * dax; Lv = np.linalg.norm(rv_perp)
            if Lv < 1e-6: continue
            uv = rv_perp / Lv
            cand = tree.query_ball_point(Q[v], 6.0)
            if not cand: continue
            rs = pts[cand] - c0; ra = rs @ dax; rp = rs - ra[:, None] * dax; Ls = np.linalg.norm(rp, axis=1)
            ok = (np.abs(ra - rv_ax) < 0.6) & ((rp @ uv) > 0.985 * Ls)
            if not ok.any(): continue
            pen = Lv - Ls[ok].max()            # outermost layer along this direction = the sleeve
            if pen > PEN_MAX: continue          # nothing over the skin here (only the body side inside)
            cov[i] = 1
            need[i] = max(need[i], pen + MARGIN)
    RAW[:] = [need.copy(), sk.copy(), ax.copy()]
    need = np.clip(need, 0, None)
    tr = cKDTree(P[sk]); nb = tr.query_ball_point(P[sk], 2.0)
    need = np.array([need[j].max() for j in nb]); need = np.array([need[j].mean() for j in nb])
    covs = np.array([cov[j].mean() for j in nb])
    need = np.minimum(need, MAX_PULL) * np.where(cov > 0, 1.0, np.clip(covs * 2 - 1, 0, 1))
    COV[:] = [cov]
    need = need * np.clip((hem - 0.5 - np.abs(P[sk, 0])) / 1.5, 0, 1)
    r = P[sk] - ax; L = np.linalg.norm(r, axis=1)
    pull = np.minimum(need, np.maximum(L - 1.0, 0))
    newP = P.copy(); newP[sk] = P[sk] - r / np.maximum(L, 1e-9)[:, None] * pull[:, None]
    q = np.clip(np.round((newP - C) / S * 32767), -32767, 32767).astype('>i2')
    raw = np.frombuffer(bytes(out), '>i2', V * 4, s0['start']).reshape(-1, 4).copy()
    raw[sk, :3] = q[sk, :3]
    out[s0['start']:s0['start'] + V * 8] = raw.astype('>i2').tobytes()
    return {'moved': int((pull > 0.01).sum()), 'max_pull': round(float(pull.max()), 2), 'hem': round(float(hem), 1)}


def apply_n(src, out, n=3):
    return [apply(src, out) for _ in range(n)]
