"""Orthographic front raster of a head's skin draw (draw 0): per pixel UV, normal z, depth.  Used to project a
frontal photo into the face texture."""
import sys, numpy as np
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
import head_render as H
SC = 40.0           # px per cm
X0, Y0 = -11.0, 30.0  # left / top in cm


def raster(P, UV, tris, W=880, Hh=1240):
    sx = (P[:, 0] - X0) * SC; sy = (Y0 - P[:, 1]) * SC; z = P[:, 2]
    uvb = np.full((Hh, W, 2), np.nan); nz = np.zeros((Hh, W)); zb = np.full((Hh, W), -1e9)
    for tri in tris:
        xs, ys = sx[tri], sy[tri]
        x0, x1 = int(max(0, xs.min())), int(min(W - 1, xs.max()) + 1); y0, y1 = int(max(0, ys.min())), int(min(Hh - 1, ys.max()) + 1)
        if x1 <= x0 or y1 <= y0: continue
        A = np.array([[xs[1] - xs[0], xs[2] - xs[0]], [ys[1] - ys[0], ys[2] - ys[0]]])
        if abs(np.linalg.det(A)) < 1e-9: continue
        nrm = np.cross(P[tri[1]] - P[tri[0]], P[tri[2]] - P[tri[0]]); nrm /= max(np.linalg.norm(nrm), 1e-9)
        yy, xx = np.mgrid[y0:y1, x0:x1]; b = np.linalg.inv(A) @ np.stack([xx.ravel() - xs[0], yy.ravel() - ys[0]])
        l1, l2 = b; l0 = 1 - l1 - l2; ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not ins.any(): continue
        px, py = xx.ravel()[ins], yy.ravel()[ins]
        dz = l0[ins] * z[tri[0]] + l1[ins] * z[tri[1]] + l2[ins] * z[tri[2]]
        up = dz > zb[py, px]
        px, py = px[up], py[up]
        zb[py, px] = dz[up]
        uv = l0[ins][up, None] * UV[tri[0]] + l1[ins][up, None] * UV[tri[1]] + l2[ins][up, None] * UV[tri[2]]
        uvb[py, px] = uv; nz[py, px] = abs(nrm[2])
    return uvb, nz, zb


def to_px(x, y):
    return (x - X0) * SC, (Y0 - y) * SC
