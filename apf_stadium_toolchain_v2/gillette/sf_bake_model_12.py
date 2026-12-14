"""SF10: bake the user's SpeedFlex model into the 24 helmet_normal maps (slopes st/sb) and the shared occlusion
(vent openings black, gaps / ledge underside darkened), through the shell's stock UVs."""
import sys, numpy as np
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools', '/tmp/gs/h2']
import f7_paint as FP, sf_model as SM
SLOPE_MAX = 1.15
AA_SIG = 1.3          # texels: final blur of the baked slopes (anti-alias)
HOLE_DARK = 0.06
CAV_DARK, CAV_DEPTH = 0.65, 0.35


def bake(d):
    P, N, T, UV, t = FP.shell(d, 1)
    pos, nor = FP.raster_uv(P, N, UV, t)
    ok = ~np.isnan(pos[..., 0])
    m = np.load(SM.MD / 'maps.npz'); R, NM = m['R'], m['N']
    Rc = SM._ncsmooth(R, SM.SIG_CAV)
    p = pos[ok]; n = nor[ok]; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    lon, lat, r = SM.lonlat(p)
    ix = (((lon + 180) / SM.RES).astype(int)) % SM.W_; iy = np.clip(((lat + 90) / SM.RES).astype(int), 0, SM.H_ - 1)
    rm = SM._bilinear(R, lon, lat); rc = SM._bilinear(Rc, lon, lat)
    nm = np.stack([SM._bilinear(NM[..., k], lon, lat) for k in range(3)], 1)
    nm /= np.linalg.norm(nm, axis=1, keepdims=True) + 1e-9
    rm = np.where(R[iy, ix] <= 0, 0, rm)
    v = p - SM.HC; vh = v / np.maximum(r, 1e-9)[:, None]
    nm = np.where(((nm * vh).sum(1) < 0)[:, None], -nm, nm)
    w = SM.region_w(lon, lat)
    import scipy.ndimage as nd0
    lab, nlab = nd0.label(R <= 0)
    sizes = nd0.sum(np.ones_like(R), lab, index=np.arange(1, nlab + 1))
    latc = np.array([c[0] for c in nd0.center_of_mass(np.ones_like(R), lab, np.arange(1, nlab + 1))]) * SM.RES - 90
    vent = np.zeros(nlab + 1, bool); vent[1:] = (sizes < 6000) & (latc < 80)          # vents, not the face / bottom / pole
    holemap = nd0.gaussian_filter(nd0.binary_dilation(vent[lab], iterations=1).astype(float), 1.5, mode=('nearest', 'wrap'))
    hole = np.clip((SM._bilinear(holemap, lon, lat) - 0.2) / 0.6, 0, 1) * (w > 0.5)
    cov = nd0.gaussian_filter((R > 0).astype(float), 14, mode=('nearest', 'wrap'))[iy, ix]
    # tangent frame per texel: T along +u from neighbouring texel positions, B = N x T
    def d_(a): return np.roll(a, -1, 1) - np.roll(a, 1, 1)
    Tt = np.nan_to_num(d_(pos))[ok]
    Tt = Tt - (Tt * n).sum(1, keepdims=True) * n; Tt /= np.linalg.norm(Tt, axis=1, keepdims=True) + 1e-9
    B = np.cross(n, Tt)
    nz = np.maximum((nm * n).sum(1), 0.25)
    st = np.clip(-(nm * Tt).sum(1) / nz, -SLOPE_MAX, SLOPE_MAX) * w * (1 - hole)
    sb = np.clip(-(nm * B).sum(1) / nz, -SLOPE_MAX, SLOPE_MAX) * w * (1 - hole)
    cav = np.clip(-(rm - rc) / CAV_DEPTH, 0, 1) * w * (rm > 0) * (cov > 0.85)
    occ = (1 - CAV_DARK * cav) * (1 - (1 - HOLE_DARK) * hole)
    ST = np.zeros(pos.shape[:2]); SB = np.zeros(pos.shape[:2]); O = np.ones(pos.shape[:2])
    ST[ok] = st; SB[ok] = sb; O[ok] = occ
    import scipy.ndimage as nd                    # soften the hole edges a touch (no aliasing stair-steps)
    O = np.where(ok, nd.gaussian_filter(O, 0.8), 1)
    okf = ok.astype(float); den = np.maximum(nd.gaussian_filter(okf, AA_SIG), 1e-6)
    ST = np.where(ok, nd.gaussian_filter(ST, AA_SIG) / den, 0); SB = np.where(ok, nd.gaussian_filter(SB, AA_SIG) / den, 0)
    return ST, SB, O, ok, pos, nor


if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    ST, SB, O, ok, pos, nor = bake(d)
    out = (np.nan_to_num(nor) * np.nan_to_num(pos - SM.HC)).sum(-1) > 0
    exec(open('/tmp/gs/h2/pads.py').read().split("if __name__=='__main__':")[0])
    exec("def islands" + open('/tmp/gs/h2/pads.py').read().split("def islands")[1])
    tin, t0, _ = pad_tris2(d)
    P0, N0, T0, UV0, _ = FP.shell(d, 0)
    from PIL import Image, ImageDraw
    im = Image.new('L', (1024, 1024), 0); dr = ImageDraw.Draw(im)
    for tri in tin: dr.polygon([tuple(UV0[i] * 1024) for i in tri], fill=255)
    np.savez(sys.argv[2], st=ST, sb=SB, O=O, ok=ok, H=np.zeros_like(ST), out=out, pads=np.asarray(im) > 0)
    np.savez('/tmp/gs/like/f7uv_fit.npz', pos=pos, nor=nor)
    print('ok', ok.sum(), 'holes', (O < 0.2).sum(), 'slope p99', np.percentile(np.abs(ST[ok]), 99).round(2))
