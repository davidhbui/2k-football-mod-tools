"""SF39: Soldier Field model -> APF 2K8 game frame (for the Metro Stadium donor, scenes 248 / 1104 / 543).

Game frame (checked on Metro's own data): centimetres, Y up, right-handed, front faces CCW
(cross(b - a, c - a) points at the viewer, matching the stored normals), field long axis = Z,
field centre at the origin.  Metro's banner/sign textures read correctly in a right-handed view, so
the model (metres, +x west, +z north, right-handed) goes in unmirrored: game = model * 100.

Every triangle is turned toward the side the game cameras see (orient.py); planar neighbours
(a quad's two halves, a seat row) decide together.  Parts come out as GPart objects with
arrays(dx) -> (P cm, N, UV, T) like the Cleveland pipeline's Sub."""
import sys, os, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, '/home/claude/sf'); sys.path.insert(0, HERE)
import soldier_model as sm
import orient

FIELD_X = 0.0
GRASS_Y = -4.0          # cm: our ground sits under the game's own field (Cleveland rule)
WORLD_TILE = 400.0      # cm per texture tile for world-projected UVs


class GPart:
    def __init__(self, P, N, UV, T, const=False):
        self.P, self.N, self.UV, self.T, self.const = P, N, UV, T, const

    def arrays(self, dx=0.0):
        P = self.P.copy(); P[:, 0] += dx
        return P, self.N, self.UV, self.T


def _uf_groups(T, nrm, cos_min=0.95):
    """Union triangles that share an edge and lie (nearly) in the same plane (sign-free)."""
    n = len(T)
    par = np.arange(n)

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    un = nrm / (np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12)
    edges = {}
    for i, (a, b, c) in enumerate(T):
        for e in ((a, b), (b, c), (c, a)):
            edges.setdefault((min(e), max(e)), []).append(i)
    for tl in edges.values():
        for k in range(1, len(tl)):
            i, j = tl[0], tl[k]
            if abs(un[i] @ un[j]) >= cos_min:
                ri, rj = find(i), find(j)
                if ri != rj:
                    par[ri] = rj
    return np.array([find(i) for i in range(n)])


FIELD_HOLE = (2621.0, 5669.0)   # SF42: our ground runs from the wall right up to the field: the hole is only the
                                # field itself plus its 6 ft (183 cm) white border, half sizes in cm.  The game's
                                # field does not win the depth test against our ground, so the hole must stay open.


def _clip(poly, nx, nz, d):
    """Keep the part of a convex polygon (list of xyz) with nx*x + nz*z <= d."""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        fa, fb = nx * a[0] + nz * a[2] - d, nx * b[0] + nz * b[2] - d
        if fa <= 0:
            out.append(a)
        if (fa < 0 < fb) or (fb < 0 < fa):
            t = fa / (fa - fb)
            out.append(a + (b - a) * t)
    return out


def cut_field_hole(P, T, hole=FIELD_HOLE):
    """Remove the rectangle |x| < hx, |z| < hz from a triangle mesh (cm); returns a new (P, T)."""
    hx, hz = hole
    regions = [[(1, 0, -hx)], [(-1, 0, -hx)],                      # x <= -hx ; x >= hx
               [(-1, 0, hx), (1, 0, hx), (0, -1, -hz)],            # |x| <= hx, z >= hz
               [(-1, 0, hx), (1, 0, hx), (0, 1, -hz)]]             # |x| <= hx, z <= -hz
    Ps, Ts = [], []
    for t in T:
        tri = [P[i].astype(float) for i in t]
        n0 = np.cross(tri[1] - tri[0], tri[2] - tri[0])
        for reg in regions:
            poly = tri
            for nx, nz, d in reg:
                poly = _clip(poly, nx, nz, d)
                if len(poly) < 3:
                    break
            if len(poly) < 3:
                continue
            base = len(Ps)
            Ps += poly
            for j in range(1, len(poly) - 1):
                tt = [base, base + j, base + j + 1]
                if np.dot(np.cross(Ps[tt[1]] - Ps[tt[0]], Ps[tt[2]] - Ps[tt[0]]), n0) < 0:
                    tt = [tt[0], tt[2], tt[1]]
                Ts.append(tt)
    return np.array(Ps), np.array(Ts, int)


def world_uv(P, N):
    ax = np.argmax(np.abs(N), axis=1)
    U = np.where(ax == 0, P[:, 2], P[:, 0])
    V = np.where(ax == 1, P[:, 2], P[:, 1])
    return np.stack([U, V], 1) / WORLD_TILE


def vertex_normals(V, T):
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, T[:, k], fn)
    L = np.linalg.norm(N, axis=1, keepdims=True)
    bad = L[:, 0] < 1e-9
    N[~bad] /= L[~bad]
    N[bad] = (0, 1, 0)
    return N


CONST_PARTS = {'seat_blue', 'seat_red', 'seat_yellow', 'steel', 'pole', 'dark', 'lamps', 'sign', 'wall', 'grass',
               'limestone_flat', 'glass_flat', 'roof_tile'}
WORLD_PARTS = {'concrete', 'slope', 'limestone', 'building', 'bleacher', 'terrace_top', 'bare', 'glass'}
MERGE = {'lux_ceil': 'concrete', 'lux_floor': 'dark', 'lux_part': 'concrete',   # SF88: skybox interiors
         'scoreboard': 'dark', 'sb_face': 'dark', 'sb_case': 'concrete',   # SF67: board casing light grey
         'wall': 'concrete',      # SF74 (user): field wall in the tunnels' concrete instead of navy pads
         'bleacher_dark': 'dark', 'glass': 'dark',   # SF65: the few other windows -> dark (61 is the see-through skybox glass now)
        
         'bleacher': 'concrete', 'terrace_top': 'concrete', 'bare': 'concrete'}     # SF47: 'slope' is its own part (step texture)
DROP = {'field'}
# SF78 (user: some skyboxes show the outside through the glass): 10 room back walls on the south curve came out
# facing away from the field (wrong visibility vote) and the game culled them; these parts always face the field.
FACE_FIELD = {'lux_room', 'lux_glass'}
FACE_DOWN, FACE_UP, KEEP_WINDING = {'lux_ceil'}, {'lux_floor'}, {'lux_part'}   # SF88: fixed facings inside the skyboxes


def ad_uv(V, T, panels=10):
    """Each ad board (a planar group) shows one whole panel of the donor's 2 x 5 ad atlas, reading
    left to right for a viewer in front of its (oriented) face."""
    nrm = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    g = _uf_groups(T, nrm, 0.99)
    UV = np.zeros((len(V), 2))
    for gi, root in enumerate(np.unique(g)):
        tri = np.nonzero(g == root)[0]
        vid = np.unique(T[tri])
        n = nrm[tri].sum(0); n /= np.linalg.norm(n) + 1e-12
        right = np.cross(-n, [0, 1, 0]); right /= np.linalg.norm(right) + 1e-12
        p = V[vid]
        s = (p @ right); y = p[:, 1]
        s = (s - s.min()) / max(s.max() - s.min(), 1e-6); t = (y.max() - y) / max(y.max() - y.min(), 1e-6)
        k = gi % panels; col, row = k % 2, k // 2
        UV[vid, 0] = (col + 0.02 + 0.96 * s) / 2
        UV[vid, 1] = (row + 0.04 + 0.92 * t) / 5
    return UV


def build(p=None, verbose=True):
    p = dict(sm.P) if p is None else p
    m = sm.build(p)
    arr = m.arrays(); uvs = m.uv_arrays()
    names, Vs, Ts, offs = [], [], [], [0]
    for k, (V, I) in arr.items():
        if k in DROP:
            continue
        names.append(k); Vs.append(V.astype(float)); Ts.append(I.reshape(-1, 3).astype(int))
    # orientation on everything together (occlusion is shared)
    Tall = np.concatenate([V[T] for V, T in zip(Vs, Ts)])
    flip_raw, vote = orient.orient(Tall)
    parts, o = {}, 0
    RAW = {}
    for k, V, T in zip(names, Vs, Ts):
        n = len(T); v = vote[o:o + n]; o += n
        nrm = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        g = _uf_groups(T, nrm)
        # group decision: sum of votes measured in a common sign (relative to the group's first triangle)
        ref = {}
        sgn = np.ones(n)
        for i in range(n):
            r = g[i]
            if r not in ref:
                ref[r] = nrm[i]
            sgn[i] = 1.0 if nrm[i] @ ref[r] >= 0 else -1.0
        tot = {}
        for i in range(n):
            tot[g[i]] = tot.get(g[i], 0.0) + v[i] * sgn[i]
        cen = V[T].mean(1)
        tgt = np.stack([np.zeros(n), np.full(n, 8.0), np.clip(cen[:, 2], -50, 50)], 1)
        fb = np.einsum('ij,ij->i', nrm, tgt - cen)
        flip = np.zeros(n, bool)
        for i in range(n):
            t_ = tot[g[i]] * sgn[i]
            flip[i] = (t_ < 0) if t_ != 0 else (fb[i] < 0)
        if k in FACE_FIELD:                       # SF78: always face the field (no vote)
            # SF85: faces side-on to the field (the skybox glass end panels, modelled both ways round) keep their winding
            cos_ = fb / (np.linalg.norm(nrm, axis=1) * np.linalg.norm(tgt - cen, axis=1) + 1e-12)
            flip = (fb < 0) & (np.abs(cos_) > 0.3)
        if k in FACE_DOWN:                        # SF88: ceilings seen from the room below
            flip = nrm[:, 1] > 0
        elif k in FACE_UP:
            flip = nrm[:, 1] < 0
        elif k in KEEP_WINDING:                   # modelled both ways round
            flip = np.zeros(len(T), bool)
        T = T.copy(); T[flip] = T[flip][:, [0, 2, 1]]
        P = V * 100.0
        if k == 'grass':
            hx, hz = FIELD_HOLE
            if ((np.abs(P[:, 0]) < hx - 1) & (np.abs(P[:, 2]) < hz - 1)).any():   # the model already cuts it (SF42)
                P, T = cut_field_hole(P, T)
            P[:, 1] = GRASS_Y
        N = vertex_normals(P, T)
        if k == 'adboard':
            UV = ad_uv(P, T)
        elif k in uvs and MERGE.get(k, k) == k:      # SF74: a part merged into another group takes that group's UVs
            UV = uvs[k].astype(float)
        else:
            UV = world_uv(P, N)
        RAW[k] = (P, T)
        key = MERGE.get(k, k)
        const = key in CONST_PARTS
        if key in parts:
            q = parts[key]; base = len(q.P)
            parts[key] = GPart(np.vstack([q.P, P]), np.vstack([q.N, N]), np.vstack([q.UV, UV]), np.vstack([q.T, T + base]), q.const)
        else:
            parts[key] = GPart(P, N, UV, T, const)
        if verbose:
            print(f'{k:14s} -> {key:10s} tris {n:6d} flipped {flip.mean():.2f} unseen {np.mean(v == 0):.2f}')
    extra = {'seats': p.get('_SEATS'), 'banks': lamp_banks(*_join(RAW, ('lamps', 'tower_lamps'))), 'scoreboard': scoreboard(*RAW['sb_face'], p),
             'seat_spans': p.get('_SEAT_SPANS'), 'p': p}
    return parts, extra


def _join(RAW, keys):
    Ps, Ts, b = [], [], 0
    for k in keys:
        if k in RAW:
            P, T = RAW[k]; Ps.append(P); Ts.append(T + b); b += len(P)
    return np.vstack(Ps), np.vstack(Ts)


def lamp_banks(P, T):
    """One bank per lamp quad (4 consecutive vertices): centre, right/up/face unit vectors, size (cm)."""
    banks = []
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    for q in range(len(P) // 4):
        v = P[4 * q:4 * q + 4]
        tri = np.nonzero((T >= 4 * q).all(1) & (T < 4 * q + 4).all(1))[0]
        f = fn[tri].sum(0); f /= np.linalg.norm(f)
        c = v.mean(0)
        up = np.array([0.0, 1.0, 0.0]); up = up - f * (up @ f); up /= np.linalg.norm(up)
        r = np.cross(f, up)          # right-handed: right of a viewer facing the lamp's front... any in-plane axis works
        w = np.ptp(v @ r); h = np.ptp(v @ up)
        banks.append({'centre': c, 'right': r, 'up': up, 'face': f, 'w': float(w), 'h': float(h)})
    return banks


def scoreboard(P, T, p):
    """Scoreboard face quad: centre and facing; 'inside' is a point inside the board box."""
    fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]).sum(0)
    f = fn / np.linalg.norm(fn)
    c = P.mean(0)
    return {'board_centre': c, 'face': f, 'inside': c - f * 150.0, 'w': float(np.ptp(P[:, 0])), 'h': float(np.ptp(P[:, 1]))}


if __name__ == '__main__':
    parts, extra = build()
    tot = 0
    for k, g in parts.items():
        print(f'{k:12s} verts {len(g.P):6d} tris {len(g.T):6d}'); tot += len(g.P)
    print('total', tot)
