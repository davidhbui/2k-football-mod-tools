"""SL1 (user 2026-10-26): modern arm gear on the player models (hi + lo), same topology.
  sleeve field 1/2/3 -> short-sleeve undershirt (the long-sleeve piece now ends a few inches below the jersey sleeve)
  wrist 8           -> long white turf tape, per arm (wrist up to just below the elbow)
  wrist 9/10        -> FULL arm sleeve, per arm (black / team)
  elbow 12          -> long turf tape (Kamara style): full wrap from ~8 cm above the elbow to the wrist, over any sleeve
                       (elbow 1-11 also become long pieces - the old pads are retired)
Each piece is re-seated on the arm skin: a vertex keeps its angle round the arm and its relative place along the
piece, sits OFFSET cm above max(arm skin, base-game long-sleeve shell), takes the skin weights of the nearest shell vertex, and gets
fresh normals/tangents from the new surface.  Arm frame: a smooth (cubic) centreline fitted to the arm skin.  Slanted piece ends are squared off (t is normalised per angle).  Draw roles are found by shape."""
import struct, numpy as np
import shoulder_reshape as SR
from apf_scne_mesh_writer import expand_strip

# (|x| start, |x| end, cm above skin)
PIECES = {'undershirt': (26.0, 38.5, 0.55), 'sleeve_a': (27.0, 66.5, 0.30), 'sleeve_b': (27.0, 66.5, 0.32),
          'elbow': (47.0, 66.0, 0.62)}


def roles(P, dr):
    """per side: skin draws, and the undershirt / sleeve_a / sleeve_b / elbow draws."""
    out = {1: {}, -1: {}}
    for sg in (1, -1):
        arm = [(k, P[w[5]:w[5] + w[6]]) for k, w in enumerate(dr) if w[6] and np.sign(P[w[5]:w[5] + w[6], 0].mean()) == sg]
        ext = {k: (np.abs(Q[:, 0]).min(), np.abs(Q[:, 0]).max(), len(Q)) for k, Q in arm}
        skin = [k for k, (a, b, n) in ext.items() if a < 27 and b > 78 and n > 200]
        assert len(skin) == 1, (sg, skin)
        r = {'skin': skin + [k for k, (a, b, n) in ext.items() if a > 62 and b > 78 and n > 300 and k == skin[0] + 7]}
        ls = [k for k, (a, b, n) in ext.items() if a < 27 and 66 < b < 71 and 90 < n < 300]
        fa = sorted(k for k, (a, b, n) in ext.items() if 43 < a < 46 and 68 < b < 71)
        el = sorted(k for k, (a, b, n) in ext.items() if 36 < a < 39 and 51 < b < 54 and n > 30)
        assert len(ls) == 1 and len(fa) == 2 and len(el) == 2, (sg, ls, fa, el)
        r.update(undershirt=ls[0], sleeve_a=fa[0], sleeve_b=fa[1], elbow=el[0])
        out[sg] = r
    return out


def _tris(dr, idx, k, V):
    w = dr[k]; t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3)
    return t[(t < V).all(1)]


class Arm:
    """arm centreline = polyline through slice centroids of the arm skin (refined twice with slices perpendicular to
    the line), with a parallel-transported frame.  Points <-> (t arc length, theta round the arm, rho from the line)."""
    def __init__(self, SP, sg, x0=24.5, x1=66.0, step=1.5):
        ax = np.abs(SP[:, 0]); xs = np.arange(x0, x1 + 1e-6, step)
        cs = np.array([SP[np.abs(ax - x) < step].mean(0) for x in xs if (np.abs(ax - x) < step).sum() >= 5])
        self.sg = sg; self._fit(cs, x0 - 2.0, x1 + 8.0)
        for _ in range(2):                                    # re-slice perpendicular to the line, refit
            t, _, _, _ = self._project(SP)
            cs = [SP[np.abs(t - tc) < step].mean(0) for tc in np.arange(0.5, self.L, step) if (np.abs(t - tc) < step).sum() >= 5]
            self._fit(np.array(cs), x0 - 2.0, x1 + 8.0)

    def _fit(self, cs, xa, xb):
        """smooth centreline: cubic in |x| for y and z (no wobble -> no fold-over at sleeve radius)."""
        ax = np.abs(cs[:, 0]); xx = np.arange(xa, xb + 1e-6, 1.0)
        y = np.polyval(np.polyfit(ax, cs[:, 1], 3), xx); z = np.polyval(np.polyfit(ax, cs[:, 2], 3), xx)
        self._build(np.c_[self.sg * xx, y, z], smooth=False)

    def _build(self, pts, smooth=True):
        from scipy.ndimage import gaussian_filter1d
        if smooth: pts = gaussian_filter1d(pts, 1.0, axis=0, mode='nearest')
        self.pts = pts; d = np.diff(pts, axis=0); self.seglen = np.linalg.norm(d, axis=1)
        self.dirs = d / self.seglen[:, None]; self.cum = np.r_[0, np.cumsum(self.seglen)]; self.L = self.cum[-1]
        up = np.array([0, 1.0, 0]); e1 = up - (up @ self.dirs[0]) * self.dirs[0]; e1 /= np.linalg.norm(e1); E1 = [e1]
        for i in range(1, len(self.dirs)):
            u, v = self.dirs[i - 1], self.dirs[i]; k = np.cross(u, v); sn = np.linalg.norm(k); cs_ = u @ v
            if sn > 1e-9:
                k /= sn; e1 = e1 * cs_ + np.cross(k, e1) * sn + k * (k @ e1) * (1 - cs_)
            e1 = e1 - (e1 @ v) * v; e1 /= np.linalg.norm(e1); E1.append(e1)
        self.E1 = np.array(E1); self.E2 = np.cross(self.dirs, self.E1)

    def _project(self, P):
        P = np.atleast_2d(P); best = np.full(len(P), np.inf); T = np.zeros(len(P)); SEG = np.zeros(len(P), int); REL = np.zeros_like(P)
        for i in range(len(self.dirs)):
            v = P - self.pts[i]; s_ = np.clip(v @ self.dirs[i], 0, self.seglen[i]); r = v - s_[:, None] * self.dirs[i]
            dd = np.linalg.norm(r, axis=1); m = dd < best
            best[m] = dd[m]; T[m] = self.cum[i] + s_[m]; SEG[m] = i; REL[m] = r[m]
        return T, best, REL, SEG

    def coords(self, P):
        T, rho, REL, SEG = self._project(P)
        th = np.arctan2((REL * self.E2[SEG]).sum(1), (REL * self.E1[SEG]).sum(1))
        return T, th, rho

    def _seg(self, t):
        return int(np.clip(np.searchsorted(self.cum, t, side='right') - 1, 0, len(self.dirs) - 1))

    def point(self, t, th, rho):
        i = self._seg(t); c = self.pts[i] + (t - self.cum[i]) * self.dirs[i]
        return c + rho * (np.cos(th) * self.E1[i] + np.sin(th) * self.E2[i]), c

    def axis_at(self, t):
        return self.dirs[self._seg(t)]

    def t_at_x(self, x):
        ax = np.abs(self.pts[:, 0]); i = int(np.argmin(np.abs(ax - x))); return float(self.cum[i])

    def set_skin(self, P, T, dt=0.5, dth=8.0):
        """radius map R[t, theta] = outermost skin surface (dense samples of the skin triangles), dilated a cell."""
        import scipy.ndimage as nd
        w = np.random.default_rng(0).dirichlet((1, 1, 1), 24)                    # 24 samples per triangle + corners
        Q = np.concatenate([np.einsum('sk,tkd->tsd', w, P[T]).reshape(-1, 3), P[np.unique(T)]])
        t, th, rho = self.coords(Q); keep = t < self.t_wrist - 0.3
        self.dt, self.dth = dt, np.radians(dth); nt, na = int(self.L / dt) + 2, int(round(2 * np.pi / self.dth))
        R = np.zeros((nt, na)); it = np.clip((t[keep] / dt).astype(int), 0, nt - 1); ia = ((th[keep] + np.pi) / self.dth).astype(int) % na
        np.maximum.at(R, (it, ia), rho[keep])
        for _ in range(6):                                                     # fill empty cells from neighbours
            m = R == 0
            if not m.any(): break
            Rm = nd.maximum_filter(R, size=3, mode=('nearest', 'wrap')); R[m] = Rm[m]
        self.R = nd.maximum_filter(R, size=(3, 3), mode=('nearest', 'wrap'))

    def radius(self, t, th, win=0.0, awin=0.0):
        """outermost skin within +-win cm along the arm and +-awin rad round it (keeps the straight edges between
        sleeve vertices outside the skin)."""
        t = min(t, self.t_wrist - 1.0)
        it = int(np.clip(t / self.dt, 0, self.R.shape[0] - 1)); na = self.R.shape[1]; ia = int((th + np.pi) / self.dth) % na
        w = int(round(win / self.dt)); wa = int(round(awin / self.dth))
        cols = [(ia + k) % na for k in range(-wa, wa + 1)]
        return float(self.R[max(0, it - w):it + w + 1][:, cols].max())


T_MAP = {}                    # role -> f(u in 0..1, T0, T1, arm) -> t   (non-uniform row spacing)
OFF_FN = {}                   # role -> f(t, theta, arm, side) -> extra cm above the envelope
WEIGHTS_INTERP = set()       # roles whose skin weights are interpolated from the shell surface under each vertex
THETA_MAP = {}                # role -> f(theta, arm, side) -> new theta (set by tape_t2)
UNDERSHIRT_BELOW_HEM = 6.0     # cm of undershirt showing below the jersey sleeve
SLEEVE_OFF = 0.15             # cm above the skin envelope for the full sleeve / tape (compression fit)
SLEEVE_WIN = 1.5              # cm: max window along the arm for sleeve / tape (keeps chords outside without bulking)
TAPE_ABOVE_ELBOW = 8.0       # cm: elbow tube (elbow 12 = turf tape) runs from here above the elbow down to the wrist
# The elbow tube only shows where its UV falls in the value's window: elbow 12 = the G band of elbowpad_00_color
# (u 0.733-0.971, back of the arm) and roughly the top half of v.  Squeeze every tube vertex's UV into that window
# so the whole tube shows -> a full wrap from above the elbow to the wrist.
ELBOW_U = (0.75, 0.93)
ELBOW_V = (0.06, 0.40)
TAPE_BELOW_ELBOW = 3.0       # cm: long turf tape (wrist 8) starts this far below the elbow
WRIST_X = 63.5                  # |x| where the hand starts (sleeves / tape end here)


def ranges(arm):
    """piece -> (t start, t end, offset cm) on this arm."""
    tw = arm.t_at_x(WRIST_X); t0 = max(arm.t_hem - 9.0, 0.5)
    return {'undershirt': (t0, arm.t_hem + UNDERSHIRT_BELOW_HEM, 0.60), 'sleeve_a': (arm.t_elbow + TAPE_BELOW_ELBOW, tw, SLEEVE_OFF),
            'sleeve_b': (t0, tw, SLEEVE_OFF), 'elbow': (arm.t_elbow - TAPE_ABOVE_ELBOW, tw - 0.3, SLEEVE_OFF + 0.45)}


def arms_from_hi(hi):
    """centreline + jersey-hem position per side, from the hi 'player' model (the lo model shares its bind pose)."""
    n, m, s0, C, S, P, dr, idx = SR._mesh(hi); RL = roles(P, dr); arms = {}
    torso = P[dr[0][5]:dr[0][5] + dr[0][6]]
    for sg, r in RL.items():
        sk = np.concatenate([np.arange(dr[k][5], dr[k][5] + dr[k][6]) for k in r['skin'][:1]])
        arm = Arm(P[sk], sg); arm.t_wrist = arm.t_at_x(WRIST_X)
        tt, th, rr = arm.coords(torso[np.sign(torso[:, 0]) == sg]); near = (rr < 10) & (tt < arm.t_at_x(44.0))
        arm.t_hem = float(np.percentile(tt[near], 99)); arms[sg] = arm
        ev = P[dr[r['elbow']][5]:dr[r['elbow']][5] + dr[r['elbow']][6]]; arm.t_elbow = float(np.median(arm.coords(ev)[0]))   # stock elbow tube is centred on the elbow
    return arms


def _interp_weights(p, T, X, W, kd, kmax):
    """skin weights at the shell surface point closest to p: barycentric blend of that triangle's 3 vertex weights,
    the strongest kmax bones kept, quantised to sum 255 (the model's format: 4 index bytes + 4 weight bytes)."""
    best = None
    for ti in kd.query(p, k=min(12, len(T)))[1]:
        a, b, c = X[T[ti]]; ab, ac, ap = b - a, c - a, p - a
        d1, d2 = ab @ ap, ac @ ap; d3, d4 = ab @ (p - b), ac @ (p - b); d5, d6 = ab @ (p - c), ac @ (p - c)
        # closest point on triangle (Ericson) -> barycentric (u, v, w)
        va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
        if d1 <= 0 and d2 <= 0: bc = (1, 0, 0)
        elif d3 >= 0 and d4 <= d3: bc = (0, 1, 0)
        elif d6 >= 0 and d5 <= d6: bc = (0, 0, 1)
        elif vc <= 0 and d1 >= 0 and d3 <= 0: v_ = d1 / (d1 - d3); bc = (1 - v_, v_, 0)
        elif vb <= 0 and d2 >= 0 and d6 <= 0: w_ = d2 / (d2 - d6); bc = (1 - w_, 0, w_)
        elif va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0: w_ = (d4 - d3) / ((d4 - d3) + (d5 - d6)); bc = (0, 1 - w_, w_)
        else: dn = 1 / (va + vb + vc); v_ = vb * dn; w_ = vc * dn; bc = (1 - v_ - w_, v_, w_)
        q = bc[0] * a + bc[1] * b + bc[2] * c; dd = float(np.linalg.norm(p - q))
        if best is None or dd < best[0]: best = (dd, ti, bc)
    _, ti, bc = best; acc = {}
    for corner, f in zip(T[ti], bc):
        for bi, bw in zip(W[corner][:4], W[corner][4:]):
            if bw: acc[int(bi)] = acc.get(int(bi), 0.0) + f * bw
    top = sorted(acc.items(), key=lambda kv: -kv[1])[:kmax]; tot = sum(w for _, w in top)
    q = [int(round(w / tot * 255)) for _, w in top]; q[0] += 255 - sum(q)
    out = np.zeros(8, np.uint8)
    for i, ((bi, _), w) in enumerate(zip(top, q)): out[i] = bi; out[4 + i] = w
    return out


def _ends(t, th, nb=12):
    """per-vertex piece start/end along the arm at that vertex's angle (circular interpolation of per-sector min/max)."""
    b = ((th + np.pi) / (2 * np.pi / nb)).astype(int) % nb; lo = np.full(nb, np.nan); hi = np.full(nb, np.nan)
    for i in range(nb):
        if (b == i).any(): lo[i], hi[i] = t[b == i].min(), t[b == i].max()
    c = -np.pi + (np.arange(nb) + 0.5) * 2 * np.pi / nb; ok = ~np.isnan(lo)
    cc = np.r_[c[ok] - 2 * np.pi, c[ok], c[ok] + 2 * np.pi]
    f = lambda v: np.interp(th, cc, np.r_[v[ok], v[ok], v[ok]])
    return f(lo), f(hi)


def apply(d, roles_from=None, arms=None):
    n, m, s0, C, S, P, dr, idx = SR._mesh(d)
    RL = roles(*(SR._mesh(roles_from)[5:7] if roles_from else (P, dr)))
    out = bytearray(d); V = m['vertex_count']; s1 = m['streams'][1]
    st1 = np.frombuffer(bytes(out), np.uint8, V * 24, s1['start']).reshape(V, 24).copy()
    rep = {}
    for sg, r in RL.items():
        sk = np.concatenate([np.arange(dr[k][5], dr[k][5] + dr[k][6]) for k in r['skin']]); SP = P[sk].copy()
        arm = arms[sg]
        # envelope = max(arm skin, the base game's full long sleeve).  That sleeve shell is known to ride cleanly on every
        # body size in game, so every re-seated piece sits just outside it and copies its skin weights.
        k_sh = r['undershirt']; sh = np.arange(dr[k_sh][5], dr[k_sh][5] + dr[k_sh][6]); SH = P[sh].copy(); SW = st1[sh, 16:24].copy()
        from scipy.spatial import cKDTree
        k_sk = r['skin'][0]; skv = np.arange(dr[k_sk][5], dr[k_sk][5] + dr[k_sk][6])     # interp weights come from the arm SKIN
        skX = P[skv].copy(); skW = st1[skv, 16:24].copy(); skT = _tris(dr, idx, k_sk, V) - skv[0]; kdT = cKDTree(skX[skT].mean(1))   # snapshot: the undershirt (= the shell) is re-weighted first
        arm.set_skin(P, np.concatenate([_tris(dr, idx, k, V) for k in r['skin'][:1]])); Rskin = arm.R.copy()
        arm.set_skin(P, _tris(dr, idx, k_sh, V)); arm.R = np.maximum(arm.R, Rskin)
        for role, (T0, T1, off) in ranges(arm).items():
            if V < 4000: off += 0.6 if role in ('undershirt', 'elbow') else 0.25   # lo model: coarser rings sag more
            k = r[role]; v0, nv = dr[k][5], dr[k][6]; Q = P[v0:v0 + nv].copy()
            t, th, _ = arm.coords(Q); a0, a1 = _ends(t, th, int(np.clip(nv // 24, 3, 12)))
            if role in THETA_MAP: th = THETA_MAP[role](th, arm, sg)      # e.g. squeeze a tube onto one side of the arm
            new = np.zeros_like(Q); cen = np.zeros_like(Q)
            T_ = _tris(dr, idx, k, V); T_ = T_[(T_ >= v0).all(1) & (T_ < v0 + nv).all(1)] - v0
            edt = np.abs(np.concatenate([t[T_[:, 0]] - t[T_[:, 1]], t[T_[:, 1]] - t[T_[:, 2]], t[T_[:, 2]] - t[T_[:, 0]]]))
            ring = float(np.percentile(edt, 90)) * (T1 - T0) / max(float(np.median(a1 - a0)), 1e-6)       # longest edges along the arm, remapped
            win = float(np.clip(ring * 0.6, 0.5, SLEEVE_WIN))
            dth = np.abs((th[T_[:, [0, 1, 2]]] - th[T_[:, [1, 2, 0]]] + np.pi) % (2 * np.pi) - np.pi)
            aw = np.zeros(nv)
            for c in range(3): np.maximum.at(aw, T_[:, c], np.maximum(dth[:, c], dth[:, (c + 2) % 3]))
            aw = np.clip(aw * 0.5, 0, np.radians(30))
            if role == 'undershirt': win = 4.0                 # same envelope as the full sleeve, so it always sits over it
            for j in range(nv):
                u_ = float(np.clip((t[j] - a0[j]) / max(a1[j] - a0[j], 1e-6), 0, 1))
                tn = T_MAP[role](u_, T0, T1, arm) if role in T_MAP else T0 + u_ * (T1 - T0)
                xo = OFF_FN[role](tn, th[j], arm, sg) if role in OFF_FN else 0.0
                new[j], cen[j] = arm.point(tn, th[j], arm.radius(tn, th[j], win, aw[j]) + off + xo)
            P[v0:v0 + nv] = new
            T = _tris(dr, idx, k, V); T = T[(T >= v0).all(1) & (T < v0 + nv).all(1)]
            N = np.zeros((nv, 3)); fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
            span = np.abs((th[T[:, [0, 1, 2]] - v0] - th[T[:, [1, 2, 0]] - v0] + np.pi) % (2 * np.pi) - np.pi).max(1)
            fn[span > np.pi / 2] = 0                                       # chords across the inside (squeezed tubes): no shading
            for c in range(3): np.add.at(N, T[:, c] - v0, fn)
            outw = new - cen
            N = np.where(((N * outw).sum(1) < 0)[:, None], -N, N)
            N = np.where((np.linalg.norm(N, axis=1) < 1e-9)[:, None], outw, N); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
            axis = np.array([arm.axis_at(tq) for tq in arm.coords(new)[0]])
            Tg = axis - (axis * N).sum(1, keepdims=True) * N; Tg /= np.linalg.norm(Tg, axis=1, keepdims=True) + 1e-12
            for j in range(nv):
                q = np.clip(np.round((new[j] - C) / S * 32767), -32767, 32767)
                struct.pack_into('>3h', out, s0['start'] + (v0 + j) * 8, *map(int, q))
                st1[v0 + j, 16:24] = (_interp_weights(new[j], skT, skX, skW, kdT, 3 if V > 4000 else 2) if role in WEIGHTS_INTERP
                                      else SW[np.argmin(np.linalg.norm(SH - new[j], axis=1))])
                struct.pack_into('>3h', st1[v0 + j], 0, *map(int, np.round(N[j] * 32767)))
                struct.pack_into('>3h', st1[v0 + j], 8, *map(int, np.round(Tg[j] * 32767)))
                if role == 'elbow':
                    u0, = struct.unpack_from('>h', st1[v0 + j], 6); w0, = struct.unpack_from('>h', st1[v0 + j], 14)
                    u = ELBOW_U[0] + np.clip(u0 / 16384, 0, 1) * (ELBOW_U[1] - ELBOW_U[0])
                    w = ELBOW_V[0] + np.clip(w0 / 16384, 0, 1) * (ELBOW_V[1] - ELBOW_V[0])
                    struct.pack_into('>h', st1[v0 + j], 6, int(round(u * 16384))); struct.pack_into('>h', st1[v0 + j], 14, int(round(w * 16384)))
            rep[(sg, role)] = (k, nv, round(float(T0), 1), round(float(T1), 1), 'win', round(win, 1))
        rep[(sg, 'arm')] = (round(arm.L, 1), round(arm.t_hem, 1), round(arm.t_wrist, 1))
    out[s1['start']:s1['start'] + V * 24] = st1.tobytes()
    return bytes(out), rep
