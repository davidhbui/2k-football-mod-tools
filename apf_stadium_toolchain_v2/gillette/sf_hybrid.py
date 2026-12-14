"""SF15 (user 2026-10-26: back to the SpeedFlex, refined with the Madden models): hybrid model maps.
Broad shape (radius smoothed at SIG_BROAD) from the Madden SpeedFlex shell -- the Madden frame the facemasks share;
local detail (open vents, crisp flex-panel outline, seams) from the Sketchfab SpeedFlex (GS15x) on top.
Coverage = the Sketchfab model's (vents stay open).  Normals: Sketchfab's, rotated by the broad-normal change.
    python3 sf_hybrid.py        -> data/sf_hybrid/maps.npz   (then HELMET_MODEL=sfhybrid)"""
import os, sys, importlib, numpy as np
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
from pathlib import Path
HERE = Path(__file__).resolve().parent
os.environ['HELMET_MODEL'] = 'speedflex'
import sf_model as SM
BROAD = SM.SIG_BROAD


def grid_dirs():
    lon = np.radians((np.arange(SM.W_) + 0.5) * SM.RES - 180); lat = np.radians((np.arange(SM.H_) + 0.5) * SM.RES - 90)
    LON, LAT = np.meshgrid(lon, lat)
    return np.stack([np.cos(LAT) * np.sin(LON), np.sin(LAT), np.cos(LAT) * np.cos(LON)], -1)


def normals_of(R, D):
    P = R[..., None] * D
    dl = np.roll(P, -1, 1) - np.roll(P, 1, 1); dt = np.zeros_like(P); dt[1:-1] = P[2:] - P[:-2]
    n = np.cross(dt, dl); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
    return np.where(((n * D).sum(-1) < 0)[..., None], -n, n)


def rotate(v, a, b):
    """rotate vectors v by the rotation taking unit a -> unit b (per pixel, Rodrigues)."""
    k = np.cross(a, b); s = np.linalg.norm(k, axis=-1, keepdims=True); c = (a * b).sum(-1, keepdims=True)
    k = k / np.maximum(s, 1e-12)
    return v * c + np.cross(k, v) * s + k * (k * v).sum(-1, keepdims=True) * (1 - c)


def build():
    s = np.load(HERE / 'data' / 'speedflex_model' / 'maps.npz'); m = np.load(HERE / 'data' / 'madden_speedflex' / 'maps.npz')
    Rs, Ns, Rm = s['R'], s['N'], m['R']
    bs, bm = SM._ncsmooth(Rs, BROAD), SM._ncsmooth(Rm, BROAD)
    ok = (Rs > 0) & (bm > 0)
    R = np.where(ok, bm + (Rs - bs), Rs)
    D = grid_dirs()
    ns, nm = normals_of(bs, D), normals_of(bm, D)
    N = np.where(ok[..., None], rotate(Ns, ns, nm), Ns); N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-12
    np.savez_compressed(HERE / 'data' / 'sf_hybrid' / 'maps.npz', R=R, N=N)
    d = (bm - bs)[ok]
    print('hybrid: %.1f%% of the Sketchfab coverage re-based on Madden; broad shift mean %.2f |%.2f| p95 %.2f cm; normal turn p95 %.1f deg'
          % (100 * ok.sum() / (Rs > 0).sum(), d.mean(), np.abs(d).mean(), np.percentile(np.abs(d), 95),
             np.degrees(np.arccos(np.clip((ns * nm).sum(-1)[ok], -1, 1))).__array__().__iter__ and np.percentile(np.degrees(np.arccos(np.clip((ns * nm).sum(-1)[ok], -1, 1))), 95)))


if __name__ == '__main__':
    build()
