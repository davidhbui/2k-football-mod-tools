import sys, numpy as np
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
import posed, shoulder_reshape as SR
from apf_scne_mesh_writer import expand_strip
_T = {}
def tris(d):
    n, m, s0, C, S, P, dr, idx = SR._mesh(d); out = []
    for w in dr:
        t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3)
        out.append(t[(t < len(P)).all(1)])
    return np.concatenate(out)
def profile(d, ang=60, xs=np.arange(10, 40, 1.0)):
    Q = posed.posed_tris(d, ang); T = tris(d)
    A, B, C = Q[T[:, 0]], Q[T[:, 1]], Q[T[:, 2]]
    pts = [A + (B - A) * a + (C - A) * b for a in np.linspace(0, 1, 7) for b in np.linspace(0, 1 - a, max(2, int(7 * (1 - a))))]
    R = np.concatenate(pts); R = R[(R[:, 1] > 30) & (R[:, 1] < 70)]
    ax = np.abs(R[:, 0]); y = []
    for x in xs:
        s = np.abs(ax - x) < 0.5
        y.append(R[s, 1].max() if s.any() else np.nan)
    return xs, np.array(y)
