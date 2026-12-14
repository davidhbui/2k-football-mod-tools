"""SF10: SpeedFlex from the user's 3D model (data/speedflex_model, Sketchfab 'Buffalo Bills Helmet' by Exodusks,
CC-BY-4.0).  Shell = material 17 ('Handle1Mtl').  Model -> helmet_00 coords (x lateral, y up, z forward):
q = s * Rx(pitch) @ ((x - c) * [1, 1, -1]) + t, fitted to the stock shell's top/back."""
import json, numpy as np
from pathlib import Path
HERE = Path(__file__).resolve().parent
MD = HERE / 'data' / 'speedflex_model'
HC = np.array([0.0, 4.0, 1.5])
SHELL_MAT = 17


def _load():
    import sys; sys.path.insert(0, '/tmp/gs/h2')
    g = json.load(open(MD / 'scene.gltf')); buf = (MD / 'scene.bin').read_bytes()
    CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
    def acc(i):
        a = g['accessors'][i]; bv = g['bufferViews'][a['bufferView']]
        o = bv.get('byteOffset', 0) + a.get('byteOffset', 0); n = NC[a['type']]; dt = np.dtype(CT[a['componentType']])
        st = bv.get('byteStride', 0) or n * dt.itemsize
        arr = np.frombuffer(buf, dt, (a['count'] - 1) * st // dt.itemsize + n, o)
        return np.lib.stride_tricks.as_strided(arr, (a['count'], n), (st, dt.itemsize)).copy()
    def nm(n):
        if 'matrix' in n: return np.array(n['matrix']).reshape(4, 4).T
        from scipy.spatial.transform import Rotation as R
        M = np.eye(4)
        if 'scale' in n: M = np.diag(list(n['scale']) + [1]) @ M
        if 'rotation' in n: r = np.eye(4); r[:3, :3] = R.from_quat(n['rotation']).as_matrix(); M = r @ M
        if 'translation' in n: t = np.eye(4); t[:3, 3] = n['translation']; M = t @ M
        return M
    Ps, Ts, off = [], [], 0
    def rec(i, M):
        nonlocal off
        n = g['nodes'][i]; M2 = M @ nm(n)
        if 'mesh' in n:
            for pr in g['meshes'][n['mesh']]['primitives']:
                if pr.get('material') != SHELL_MAT: continue
                P = acc(pr['attributes']['POSITION']); P = (np.c_[P, np.ones(len(P))] @ M2.T)[:, :3]
                I = acc(pr['indices']).ravel() if 'indices' in pr else np.arange(len(P))
                Ps.append(P); Ts.append(I.reshape(-1, 3) + off); off += len(P)
        for c in n.get('children', []): rec(c, M2)
    for r in g['scenes'][0]['nodes']: rec(r, np.eye(4))
    return np.concatenate(Ps), np.concatenate(Ts)


def to_helmet(P, par):
    s, pitch, tx, ty, tz, cx, cy, cz = par
    q = (P - [cx, cy, cz]) * [1, 1, -1]
    a = np.radians(pitch); Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    return s * q @ Rx.T + [tx, ty, tz]


RES = 0.25          # degrees per pixel of the radius map
W_, H_ = int(360 / RES), int(180 / RES)


def lonlat(p):
    v = p - HC; r = np.linalg.norm(v, axis=-1)
    lon = np.degrees(np.arctan2(v[..., 0], v[..., 2])); lat = np.degrees(np.arcsin(np.clip(v[..., 1] / np.maximum(r, 1e-9), -1, 1)))
    return lon, lat, r


def build_maps():
    """R[lat,lon] = outermost model-shell radius about HC (0 = no surface: vents / openings); N = model normal."""
    P, T = _load(); par = np.load(MD / 'fit.npy'); X = to_helmet(P, par)
    fn = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]]); vn = np.zeros_like(X)
    for k in range(3): np.add.at(vn, T[:, k], fn)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
    lon, lat, r = lonlat(X)
    px = (lon + 180) / RES; py = (lat + 90) / RES
    R = np.zeros((H_, W_)); N = np.zeros((H_, W_, 3))
    for tri in T:
        xs, ys = px[tri].copy(), py[tri].copy()
        if xs.max() - xs.min() > W_ / 2: xs = np.where(xs < W_ / 2, xs + W_, xs)
        x0, x1 = int(np.floor(xs.min())), int(np.ceil(xs.max())); y0, y1 = int(max(0, np.floor(ys.min()))), int(min(H_ - 1, np.ceil(ys.max())))
        A = np.array([[xs[1] - xs[0], xs[2] - xs[0]], [ys[1] - ys[0], ys[2] - ys[0]]])
        if abs(np.linalg.det(A)) < 1e-9 or y1 < y0: continue
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        b = np.linalg.inv(A) @ np.stack([xx.ravel() + 0.5 - xs[0], yy.ravel() + 0.5 - ys[0]])
        l1, l2 = b; l0 = 1 - l1 - l2; ins = (l0 >= -1e-3) & (l1 >= -1e-3) & (l2 >= -1e-3)
        if not ins.any(): continue
        X_ = xx.ravel()[ins] % W_; Y_ = yy.ravel()[ins]
        L = np.stack([l0[ins], l1[ins], l2[ins]], 1)
        rr = L @ r[tri]; nn = L @ vn[tri]
        up = rr > R[Y_, X_]
        R[Y_[up], X_[up]] = rr[up]; N[Y_[up], X_[up]] = nn[up]
    N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-12
    np.savez_compressed(MD / 'maps.npz', R=R, N=N)
    return R, N


def sample(p, R, N):
    lon, lat, r = lonlat(p)
    ix = (((lon + 180) / RES).astype(int)) % W_; iy = np.clip(((lat + 90) / RES).astype(int), 0, H_ - 1)
    return R[iy, ix], N[iy, ix], r


SIG_GEOM = 16       # px (4 deg ~ 9 mm): geometry follows the model smoothed this much (no ripples on the coarse mesh)
SIG_CAV = 5         # px: local cavity (gaps, ledge underside) -> darkening
DR_MAX = 1.2


def _ncsmooth(R, sig):
    import scipy.ndimage as nd
    m = (R > 0).astype(float)
    a = nd.gaussian_filter(R * m, sig, mode=('nearest', 'wrap')); b = nd.gaussian_filter(m, sig, mode=('nearest', 'wrap'))
    return np.where(b > 1e-3, a / np.maximum(b, 1e-6), 0)


def radius_map_of(P, T):
    lon, lat, r = lonlat(P); px = (lon + 180) / RES; py = (lat + 90) / RES
    R = np.zeros((H_, W_))
    for tri in T:
        xs, ys = px[tri].copy(), py[tri].copy()
        if xs.max() - xs.min() > W_ / 2: xs = np.where(xs < W_ / 2, xs + W_, xs)
        x0, x1 = int(np.floor(xs.min())), int(np.ceil(xs.max())); y0, y1 = int(max(0, np.floor(ys.min()))), int(min(H_ - 1, np.ceil(ys.max())))
        A = np.array([[xs[1] - xs[0], xs[2] - xs[0]], [ys[1] - ys[0], ys[2] - ys[0]]])
        if abs(np.linalg.det(A)) < 1e-9 or y1 < y0: continue
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        b = np.linalg.inv(A) @ np.stack([xx.ravel() + 0.5 - xs[0], yy.ravel() + 0.5 - ys[0]])
        l1, l2 = b; l0 = 1 - l1 - l2; ins = (l0 >= -1e-3) & (l1 >= -1e-3) & (l2 >= -1e-3)
        if not ins.any(): continue
        X_ = xx.ravel()[ins] % W_; Y_ = yy.ravel()[ins]
        rr = np.stack([l0[ins], l1[ins], l2[ins]], 1) @ r[tri]
        np.maximum.at(R, (Y_, X_), rr)
    return R


def region_w(lon, lat):
    """where the model drives the shell: everything above the jaw, except the face opening."""
    face = np.clip((80 - np.abs(lon)) / 15, 0, 1) * np.clip((5 - lat) / 10, 0, 1)
    return np.clip((lat + 22) / 10, 0, 1) * (1 - face)


_DR = {}


def dr_field(stock_P, stock_T):
    d = np.load(MD / 'maps.npz'); Rm = d['R']
    Rs = radius_map_of(stock_P, stock_T)
    dr = _ncsmooth(Rm, SIG_GEOM) - _ncsmooth(Rs, SIG_GEOM)
    dr = np.where((_ncsmooth(Rm, SIG_GEOM) > 0) & (_ncsmooth(Rs, SIG_GEOM) > 0), dr, 0)
    _DR['f'] = np.clip(dr, -DR_MAX, DR_MAX)
    return _DR['f']


def displace(p):
    lon, lat, r = lonlat(p)
    ix = (((lon + 180) / RES).astype(int)) % W_; iy = np.clip(((lat + 90) / RES).astype(int), 0, H_ - 1)
    dr = _DR['f'][iy, ix] * region_w(lon, lat)
    v = p - HC
    return p + v / np.maximum(r, 1e-9)[:, None] * dr[:, None]


# SF11 (user: faceted in game).  (1) displacement field sampled bilinearly (nearest-pixel steps made the warped
# normals jump per triangle); (2) model normals welded + smoothed across shared positions (crease angle 50 deg),
# the export had a separate vertex per face.
CREASE = 50.0


def _bilinear(F, lon, lat):
    x = (lon + 180) / RES - 0.5; y = (lat + 90) / RES - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = x - x0; fy = y - y0
    def g(yy, xx): return F[np.clip(yy, 0, H_ - 1), xx % W_]
    return ((g(y0, x0) * (1 - fx) + g(y0, x0 + 1) * fx) * (1 - fy) + (g(y0 + 1, x0) * (1 - fx) + g(y0 + 1, x0 + 1) * fx) * fy)


def displace(p):
    lon, lat, r = lonlat(p)
    dr = _bilinear(_DR['f'], lon, lat) * region_w(lon, lat)
    v = p - HC
    return p + v / np.maximum(r, 1e-9)[:, None] * dr[:, None]


_load_raw = _load


def _load():
    P, T = _load_raw()
    return P, T


def smooth_vertex_normals(X, T):
    fn = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
    fa = np.linalg.norm(fn, axis=1, keepdims=True); fu = fn / np.maximum(fa, 1e-12)
    key = np.round(X / 1e-3).astype(np.int64)
    _, gid = np.unique(key, axis=0, return_inverse=True); gid = gid.ravel()
    # per corner: sum of area-weighted normals of faces sharing the position within the crease angle
    corners = T.ravel(); cf = np.repeat(np.arange(len(T)), 3)
    from collections import defaultdict
    by = defaultdict(list)
    for c, f in zip(corners, cf): by[gid[c]].append(f)
    cos_c = np.cos(np.radians(CREASE))
    VN = np.zeros((len(T), 3, 3))
    for k in range(3):
        for i in range(len(T)):
            fs = by[gid[T[i, k]]]
            ok = [f for f in fs if fu[f] @ fu[i] > cos_c]
            s = fn[ok].sum(0); VN[i, k] = s / (np.linalg.norm(s) + 1e-12)
    return VN


def build_maps():
    P, T = _load(); par = np.load(MD / 'fit.npy'); X = to_helmet(P, par)
    VN = smooth_vertex_normals(X, T)
    lon, lat, r = lonlat(X)
    px = (lon + 180) / RES; py = (lat + 90) / RES
    R = np.zeros((H_, W_)); N = np.zeros((H_, W_, 3))
    for i, tri in enumerate(T):
        xs, ys = px[tri].copy(), py[tri].copy()
        if xs.max() - xs.min() > W_ / 2: xs = np.where(xs < W_ / 2, xs + W_, xs)
        x0, x1 = int(np.floor(xs.min())), int(np.ceil(xs.max())); y0, y1 = int(max(0, np.floor(ys.min()))), int(min(H_ - 1, np.ceil(ys.max())))
        A = np.array([[xs[1] - xs[0], xs[2] - xs[0]], [ys[1] - ys[0], ys[2] - ys[0]]])
        if abs(np.linalg.det(A)) < 1e-9 or y1 < y0: continue
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        b = np.linalg.inv(A) @ np.stack([xx.ravel() + 0.5 - xs[0], yy.ravel() + 0.5 - ys[0]])
        l1, l2 = b; l0 = 1 - l1 - l2; ins = (l0 >= -1e-3) & (l1 >= -1e-3) & (l2 >= -1e-3)
        if not ins.any(): continue
        X_ = xx.ravel()[ins] % W_; Y_ = yy.ravel()[ins]
        L = np.stack([l0[ins], l1[ins], l2[ins]], 1)
        rr = L @ r[tri]; nn = L @ VN[i]
        up = rr > R[Y_, X_]
        R[Y_[up], X_[up]] = rr[up]; N[Y_[up], X_[up]] = nn[up]
    N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-12
    np.savez_compressed(MD / 'maps.npz', R=R, N=N)
    return R, N
