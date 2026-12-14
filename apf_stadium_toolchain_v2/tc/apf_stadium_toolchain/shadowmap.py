"""Orthographic shadow maps for baking sun visibility / sky visibility onto Cleveland (WM75)."""
import numpy as np


class ShadowMap:
    def __init__(self, T, L, res=12.0, pad=200.0):
        """T: (n,3,3) occluder triangles (cm).  L: direction TOWARD the light.  res: cm per depth texel."""
        L = np.asarray(L, float); self.L = L / np.linalg.norm(L)
        a = np.cross(self.L, [0.0, 1.0, 0.0] if abs(self.L[1]) < 0.9 else [1.0, 0.0, 0.0]); a /= np.linalg.norm(a)
        b = np.cross(self.L, a)
        self.a, self.b, self.res = a, b, res
        U = T @ a; V = T @ b; D = T @ self.L                 # D: larger = closer to the light
        self.u0, self.v0 = U.min() - pad, V.min() - pad
        W = int((U.max() + pad - self.u0) / res) + 1; H = int((V.max() + pad - self.v0) / res) + 1
        self.depth = np.full((H, W), -1e30, np.float32)
        X = (U - self.u0) / res; Y = (V - self.v0) / res
        for x, y, d in zip(X, Y, D):
            x0, x1 = int(max(0, np.floor(x.min()))), int(min(W - 1, np.ceil(x.max())))
            y0, y1 = int(max(0, np.floor(y.min()))), int(min(H - 1, np.ceil(y.max())))
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(den) < 1e-9:
                continue
            l0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
            l1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
            l2 = 1 - l0 - l1
            e = 0.35 / max(abs(den) ** 0.5, 1)              # slight conservative growth so thin members still cast
            ins = (l0 >= -e) & (l1 >= -e) & (l2 >= -e)
            if not ins.any():
                continue
            z = l0 * d[0] + l1 * d[1] + l2 * d[2]
            sub = self.depth[y0:y1 + 1, x0:x1 + 1]
            np.maximum(sub, np.where(ins, z, -1e30), out=sub)

    def lit(self, P, bias=25.0, N=None, offset=12.0):
        """1 = sees the light, 0 = blocked.  P (n,3); optional normals push the sample off the surface."""
        P = np.asarray(P, float)
        if N is not None:
            P = P + np.asarray(N, float) * offset
        P = P + self.L * 2.0
        x = ((P @ self.a - self.u0) / self.res).astype(int); y = ((P @ self.b - self.v0) / self.res).astype(int)
        H, W = self.depth.shape
        ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        out = np.ones(len(P))
        dd = self.depth[np.clip(y, 0, H - 1), np.clip(x, 0, W - 1)]
        out[ok & (dd > (P @ self.L) + bias)] = 0.0
        return out


SKY_DIRS = [(0, 1, 0)] + [(np.cos(a) * 0.7071, 0.7071, np.sin(a) * 0.7071) for a in np.radians([0, 60, 120, 180, 240, 300])] \
    + [(np.cos(a) * 0.94, 0.342, np.sin(a) * 0.94) for a in np.radians([30, 90, 150, 210, 270, 330])]


def sky_visibility(T, P, N=None, res=25.0):
    vis = np.zeros(len(P))
    for d in SKY_DIRS:
        vis += ShadowMap(T, d, res=res).lit(P, N=N, bias=40.0)
    return vis / len(SKY_DIRS)
