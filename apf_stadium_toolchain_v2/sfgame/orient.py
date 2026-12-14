"""SF39: face every triangle toward the side the game cameras actually see.

The game culls back faces, so each triangle needs the right winding.  We render triangle IDs from
camera-like viewpoints (field level, over the field, sideline, end zones, aerial) into cube maps and
let each visible pixel vote for the side it sees the triangle from.  Unseen triangles face the field."""
import ctypes, math, os
import numpy as np

_lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'libraster.so'))
_lib.render.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]


def viewpoints():
    V = []
    for x in (-20, 0, 20):
        for z in (-60, -30, 0, 30, 60):
            V.append(((x, 1.8, z), 1.0))
    for y in (12, 30):
        for x in (-15, 15):
            for z in (-45, 0, 45):
                V.append(((x, y, z), 1.0))
    for sx in (-1, 1):
        for z in (-35, 0, 35):
            V.append(((sx * 36, 9, z), 1.0))
    V += [((0, 10, 62), 1.0), ((0, 10, -72), 1.0)]
    for p in ((0, 140, 0), (110, 80, 0), (-110, 80, 0), (0, 90, 190), (0, 90, -200), (130, 70, 150), (-130, 70, -150)):
        V.append((p, 0.3))
    return V


CUBE = [((1, 0, 0), (0, 1, 0)), ((-1, 0, 0), (0, 1, 0)), ((0, 0, 1), (0, 1, 0)), ((0, 0, -1), (0, 1, 0)),
        ((0, 1, 0), (0, 0, 1)), ((0, -1, 0), (0, 0, 1))]


def votes(T, res=512, near=0.3):
    """T: (n,3,3) triangles.  Returns per-triangle signed vote (positive = seen from its normal side)."""
    n = len(T)
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    cen = T.mean(1)
    vote = np.zeros(n)
    for eye, wgt in viewpoints():
        eye = np.array(eye, float)
        side = np.sign(np.einsum('ij,ij->i', nrm, eye - cen))
        for f, up in CUBE:
            f = np.array(f, float); up = np.array(up, float)
            r = np.cross(f, up); u = np.cross(r, f)
            Q = T - eye
            z = Q @ f
            ok = (z > near).all(1)
            idx = np.nonzero(ok)[0]
            if not len(idx):
                continue
            zz = z[idx]; x = (Q[idx] @ r) / zz; y = (Q[idx] @ u) / zz
            sx = (x + 1) * 0.5 * res; sy = (1 - (y + 1) * 0.5) * res
            keep = ~((sx.max(1) < 0) | (sx.min(1) > res) | (sy.max(1) < 0) | (sy.min(1) > res))
            idx, sx, sy, zz = idx[keep], sx[keep], sy[keep], zz[keep]
            buf = np.ascontiguousarray(np.stack([sx, sy, 1.0 / zz], -1).astype(np.float32).reshape(-1, 9))
            ids = np.full(res * res, -1, np.int32); zb = np.zeros(res * res, np.float32)
            _lib.render(len(buf), buf.ctypes.data, res, res, ids.ctypes.data, zb.ctypes.data)
            hit = ids[ids >= 0]
            if len(hit):
                c = np.bincount(idx[hit], minlength=n)
                vote += wgt * c * side
    return vote


def orient(T, fallback_target=None):
    """Return a bool array: True where the triangle should be flipped."""
    v = votes(T)
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    cen = T.mean(1)
    if fallback_target is None:
        tgt = np.stack([np.zeros(len(T)), np.full(len(T), 8.0), np.clip(cen[:, 2], -50, 50)], 1)
    else:
        tgt = fallback_target(cen)
    fb = np.sign(np.einsum('ij,ij->i', nrm, tgt - cen))
    flip = np.where(v != 0, v < 0, fb < 0)
    return flip, v
