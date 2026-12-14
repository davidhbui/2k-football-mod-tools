"""Rasterise a player draw into texture space: per-texel 3D position (NaN where the draw doesn't cover).
  pos3d(draw, size) -> (S,S,3) array;  uses the stock player mesh (same UV/topology in the Gillette kits)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, uv_guide as G
def pos3d(draws, W=1024, H=1024, urep=1.0):
    P, dr, idx, U, V = G.mesh(); out = np.full((H, W, 3), np.nan); dep = np.full((H, W), -1e9)
    for k in ([draws] if isinstance(draws, int) else draws):
        for t in G.tris(dr, idx, k):
            uv = np.array([[U[i] * urep * W, V[i] * H] for i in t]); p = P[list(t)]
            if uv[:, 0].max() - uv[:, 0].min() > W / 2: continue
            x0, x1 = int(np.floor(uv[:, 0].min())), int(np.ceil(uv[:, 0].max())); y0, y1 = int(np.floor(uv[:, 1].min())), int(np.ceil(uv[:, 1].max()))
            xs, ys = np.meshgrid(np.arange(max(x0, 0), min(x1 + 1, W)), np.arange(max(y0, 0), min(y1 + 1, H)))
            if xs.size == 0: continue
            px, py = xs + 0.5, ys + 0.5; (ax, ay), (bx, by), (cx, cy) = uv
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-9: continue
            l1 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den; l2 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den; l3 = 1 - l1 - l2
            m = (l1 >= -0.01) & (l2 >= -0.01) & (l3 >= -0.01)
            q = l1[..., None] * p[0] + l2[..., None] * p[1] + l3[..., None] * p[2]
            out[ys[m], xs[m]] = q[m]
    # dilate 3 px so mask edges at island borders have a position
    import scipy.ndimage as ndi
    have = ~np.isnan(out[..., 0])
    if have.any():
        _, (iy, ix) = ndi.distance_transform_edt(~have, return_indices=True)
        near = ndi.distance_transform_edt(~have) <= 3; out2 = out[iy, ix]; out[near & ~have] = out2[near & ~have]
    return out
if __name__ == '__main__':
    import time; t = time.time(); a = pos3d(0); print('baked', np.isnan(a[..., 0]).mean().round(3), 'empty', round(time.time() - t, 1), 's')
    np.save(os.path.expanduser('~/w/bake_jersey.npy'), a)
