"""FM1: replace helmet_00 cage_NN_grp facemasks with Madden facemask exports (same Madden helmet frame as the
F7 Pro shell -> placed with sf_model's madden fit), written IN PLACE: vertex / index counts of each slot are kept
(unused vertices duplicate vertex 0, unused indices repeat the last one = degenerate)."""
import sys, struct, numpy as np
from pathlib import Path
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
import apf_scene, fbx_read as FR
HERE = Path(__file__).resolve().parent
FM_DIR = Path('/sessions/affectionate-busy-carson/mnt/Facemasks')
FIT = HERE / 'data' / 'madden_f7pro' / 'fit.npy'


def load_mask(name):
    geo, _, _, _ = FR.geometries(FM_DIR / f'helmet_facemask_{name}_mesh.fbx')
    out = []
    for g in geo.values():
        lod = 0 if 'lod0' in g['name'] else 1 if 'lod1' in g['name'] else 2
        out.append((lod, g['V'].astype(float), g['T']))
    return sorted(out, key=lambda x: x[0])


def to_game(V, scale_all, hc=np.array([0.0, 4.0, 1.5])):
    import sf_model as SM
    p = np.load(FIT)
    zs = SM.ZSIGN
    s, pitch, tx, ty, tz, cx, cy, cz = p
    q = (V - [cx, cy, cz]) * [1, 1, 1]
    a = np.radians(pitch); Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    X = s * q @ Rx.T + [tx, ty, tz]
    return hc + (X - hc) * scale_all


def weld(V, T, tol=1e-6):
    key = np.round(V / tol).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    T2 = inv.ravel()[T]
    T2 = T2[(T2[:, 0] != T2[:, 1]) & (T2[:, 1] != T2[:, 2]) & (T2[:, 0] != T2[:, 2])]
    return V[first], T2


def stripify(T):
    """greedy strips keeping winding; joined with degenerates.  Returns index list."""
    from collections import defaultdict
    edge = defaultdict(list)
    for i, (a, b, c) in enumerate(T):
        for e in ((a, b), (b, c), (c, a)): edge[e].append(i)     # directed edge as it appears in the triangle
    used = np.zeros(len(T), bool); deg = np.zeros(len(T), int)
    for i, (a, b, c) in enumerate(T):
        for x, y in ((b, a), (c, b), (a, c)): deg[i] += len(edge[(x, y)])
    strips = []
    order = np.argsort(deg)
    for s in order:
        if used[s]: continue
        used[s] = True
        a, b, c = T[s]; st = [a, b, c]
        while True:
            u, v = st[-2], st[-1]
            k = len(st) - 3                      # index of the triangle just added (0-based)
            # next triangle k+1 = (st[k+1], st[k+2], new); odd ones are wound reversed -> need directed edge
            # (new tri) contains edge (v, u) if k+1 is odd else (u, v)... resolve by checking both orientations
            cand = None
            want = (v, u) if (k + 1) % 2 == 1 else (u, v)   # directed edge that the next original triangle must contain
            for t in edge.get(want, []):
                if not used[t]: cand = t; break
            if cand is None: break
            w = [x for x in T[cand] if x != u and x != v]
            if len(w) != 1: break
            used[cand] = True; st.append(w[0])
        strips.append(st)
    out = []
    for st in strips:
        if out:
            out += [out[-1], st[0]]
            if len(out) % 2 == 1: out.append(st[0])
        out += st
    return out


def check_strip(idx, T):
    tri = set()
    for i in range(len(idx) - 2):
        a, b, c = idx[i:i + 3]
        if a == b or b == c or a == c: continue
        tri.add((a, b, c) if i % 2 == 0 else (b, a, c))
    canon = lambda t: min((t[0], t[1], t[2]), (t[1], t[2], t[0]), (t[2], t[0], t[1]))
    got = {canon(t) for t in tri}; want = {canon(tuple(t)) for t in T}
    return len(want - got), len(got - want)


def vertex_normals(V, T):
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); vn = np.zeros_like(V)
    for k in range(3): np.add.at(vn, T[:, k], fn)
    return vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12)


def snorm(a):
    return np.clip(np.round(a * 32767), -32767, 32767).astype(int)


def pick_lod(name, Vmax, Imax, scale_all):
    for lod, V, T in load_mask(name):
        Vw, Tw = weld(V, T)
        if len(Vw) > Vmax: continue
        idx = stripify(Tw)
        if len(idx) <= Imax:
            return lod, to_game(Vw, scale_all), Tw, idx
    return None


def apply(buf, swaps, scale_all):
    """swaps: {slot int: madden mask name}.  Returns new bytes, report."""
    out = bytearray(buf)
    sc = apf_scene.parse_scene_system_part(buf, outer_index=0, inner_index=0, capture_geometry=True)
    rep = {}
    for slot, name in swaps.items():
        n = [x for x in sc['nodes'] if x['name'] == f'cage_{slot:02d}_grp'][0]
        m = n['meshes'][0]; st = m['streams'][0]; V0 = m['vertex_count']; S = st['stride']; I0 = n['index_count']
        r = pick_lod(name, V0, I0, scale_all)
        if r is None: rep[slot] = (name, 'does not fit'); continue
        lod, V, T, idx = r
        miss, extra = check_strip(idx, T); assert miss == 0 and extra == 0, (miss, extra)
        N = vertex_normals(V, T)
        up = np.where(np.abs(N[:, 1:2]) > 0.9, [[1, 0, 0]], [[0, 1, 0]]).astype(float)
        Tg = np.cross(up, N); Tg /= np.linalg.norm(Tg, axis=1, keepdims=True) + 1e-12
        dec = {x['indexed_semantic']: x for x in n['vertex_declarations']}
        pd = dec['POSITION0']
        lo, hi = V.min(0), V.max(0); c1 = (lo + hi) / 2; s1 = float(np.max(hi - c1)) * 1.002 + 0.01
        P = snorm((V - c1) / s1); Nq = snorm(N); Tq = snorm(Tg)
        base = bytes(buf[st['start']:st['start'] + S])          # stock vertex 0: blend indices / weights
        for i in range(V0):
            j = i if i < len(V) else 0
            o = st['start'] + i * S
            out[o:o + S] = base
            struct.pack_into('>4h', out, o + pd['byte_offset'], *P[j], 32767)
            struct.pack_into('>4h', out, o + dec['NORMAL0']['byte_offset'], *Nq[j], 4096)      # uv u = 0.25
            struct.pack_into('>4h', out, o + dec['TANGENT0']['byte_offset'], *Tq[j], 16384)    # uv v = 1.0
        struct.pack_into('>3f', out, pd['offset'] + 0x10, *c1)
        struct.pack_into('>3f', out, pd['offset'] + 0x20, s1, s1, s1)
        full = idx + [idx[-1]] * (I0 - len(idx))
        struct.pack_into(f'>{I0}H', out, n['index_offset'], *full)
        rep[slot] = (name, f'lod{lod}', len(V), V0, len(idx), I0)
    return bytes(out), rep


def stripify(T):
    """FM1b: for each seed try its 3 rotations, grow forward, keep the longest; seeds = fewest free neighbours."""
    from collections import defaultdict
    edge = defaultdict(list)
    for i, (a, b, c) in enumerate(T):
        for e in ((a, b), (b, c), (c, a)): edge[e].append(i)
    used = np.zeros(len(T), bool)
    def free_nb(i):
        a, b, c = T[i]; return sum(1 for x, y in ((b, a), (c, b), (a, c)) for t in edge[(x, y)] if not used[t])
    def grow(st, mark):
        taken = []
        while True:
            u, v = st[-2], st[-1]; k = len(st) - 3
            want = (v, u) if (k + 1) % 2 == 1 else (u, v)
            cs = [t for t in edge.get(want, []) if not used[t] and t not in taken]
            if not cs: break
            t = min(cs, key=free_nb)
            w = [x for x in T[t] if x != u and x != v]
            if len(w) != 1: break
            taken.append(t); st.append(w[0])
        if mark:
            for t in taken: used[t] = True
        return st, taken
    strips = []
    remaining = set(range(len(T)))
    while True:
        free = [i for i in range(len(T)) if not used[i]]
        if not free: break
        s = min(free, key=free_nb)
        used[s] = True
        a, b, c = T[s]
        best = None
        for rot in ((a, b, c), (b, c, a), (c, a, b)):
            st, tk = grow(list(rot), False)
            if best is None or len(st) > len(best[0]): best = (st, tk, rot)
        st, _ = grow(list(best[2]), True)
        strips.append(st)
    out = []
    for st in strips:
        if out:
            out += [out[-1], st[0]]
            if len(out) % 2 == 1: out.append(st[0])
        out += st
    return out


BATCH1 = {7: 'f7jrcross', 8: 'f7xtegopgy', 9: 'f72barjagged', 10: 'f7robotjagged', 11: 'f7xtroposwgy',
          12: 'f7xtegop6dwgy', 13: 'f7808', 16: 'f7robot808', 17: 'f72bar', 18: 'f7robot',
          20: 'f7robotjagged2', 24: 'f7xtegop3dwgy', 25: 'f73bar', 26: 'f7xtegop5gy'}


def icon(V, T, size=128):
    """green side-profile on black like the stock cage_NN icons (front = right)."""
    from PIL import Image, ImageDraw
    P = V[:, [2, 1]] * [1, -1]
    lo, hi = P.min(0), P.max(0); sc = (size - 8) / max(hi - lo)
    Q = (P - lo) * sc + 4 + [(size - 8 - (hi - lo)[0] * sc) / 2, (size - 8 - (hi - lo)[1] * sc) / 2]
    im = Image.new('RGB', (size, size), (0, 0, 0)); d = ImageDraw.Draw(im)
    for t in T: d.polygon([tuple(Q[i]) for i in t], fill=(0, 255, 0))
    return im.convert('RGBA')


# FM2 (SF15, user 2026-10-26): Madden SpeedFlex facemasks in the same 14 slots as FM1's F7 masks (roster choices keep
# working); each picked as the closest SpeedFlex counterpart of the F7 mask that held the slot.
BATCH_SF = {7: 'speedflexrobotjaggedjrcross', 8: 'speedflex_cu_sf_2eg_sw_v_ms_hp', 9: 'speedflex_2barjagged',
            10: 'speedflexrobotjagged2', 11: 'speedflex_cu_sf_2eg_vzr_sw_hp', 12: 'speedflex_cu_sf_2eg_808_hp',
            13: 'speedflex808', 16: 'speedflexrobot808', 17: 'speedflex2bar', 18: 'speedflexrobot',
            20: 'speedflexrobotrbjagged', 24: 'speedflex3barrb', 25: 'speedflex3bar', 26: 'speedflexrobotrb'}
