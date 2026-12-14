"""WM75: sun shadows of Cleveland's stands on the ground (ground_aovis c1: 0 = lit, 255 = shadow).

Calibrated on Landmark: rows = z, cols = x, 18.05 cm per texel (WM89; was 19.35), L = direction toward the sun (dry.StdS),
shadows projected onto the ground plane (90-93 % agreement with Landmark's baked map)."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import ground_aovis_make as gam
import cle_shade

N = 1024; S = gam.S
# WM89 (toolchain, SF79): the game draws c1 255 as black; its own player shadows darken the grass to ~55-65 %.
# Stand shadows on the floor get c1 135 (~47 % brightness, shade); outside the floor stays 255 (under the stands).
SHADOW_C1 = 135.0


def shadow_c1(tod, y0=0.0, blur=1.2):
    T = cle_shade.occluders()
    L = np.array(cle_shade.SUN[tod], float); L /= np.linalg.norm(L)
    keep = (T[..., 1] > y0 + 30).any(1)
    T = T[keep]
    t = (T[..., 1] - y0) / L[1]
    G = T - t[..., None] * L[None, None, :]
    im = Image.new('L', (N * 2, N * 2), 0); dr = ImageDraw.Draw(im)          # 2x supersampled
    cx = (G[..., 0] / S + N / 2) * 2; cz = (G[..., 2] / S + N / 2) * 2
    for a, b in zip(cx, cz):
        dr.polygon(list(zip(a, b)), fill=255)
    im = im.filter(ImageFilter.GaussianBlur(blur * 2)).resize((N, N), Image.BOX)
    return np.asarray(im, float)


if __name__ == '__main__':
    SD = "/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan"
    from aovis_decode import decode_dxn
    tag = os.environ.get("CLE_TAG", "75")
    meta = open(f'{SD}/pkg_0472_day/ground_aovis.TXTR.part0.bin', 'rb').read()    # same 1024^2 DXN layout in all 3
    c0, _ = gam.make()
    inside = gam.floor_mask()
    for tod in ('day', 'afternoon', 'night'):
        if tod == 'night':
            c1 = np.full_like(c0, 5.0)                           # Landmark's night value
        else:
            c1 = np.maximum(shadow_c1(tod) * (SHADOW_C1 / 255.0), c0)   # outside the floor stays dark as before
        data = gam.encode_dxn(meta, c0, c1.round())
        d0, d1 = decode_dxn(meta, data)
        print(tod, 'floor in shade %.2f' % (d1[inside] > 64).mean())
        open(f'cleveland_ground_aovis_wm{tag}_{tod}.bin', 'wb').write(data)
        Image.fromarray(np.hstack([d0, d1]).astype(np.uint8)).resize((1024, 512)).save(f'/tmp/claude-0/gao_wm{tag}_{tod}.png')
        if tod != 'night':                                       # WM89: Cleveland's sun in dry.StdS (from the WM6 fog StdS)
            raw = open(f'data/cleveland_wm6_{tod}_dry.StdS.bin', 'rb').read()
            open(f'cleveland_wm{tag}_{tod}_dry.StdS.bin', 'wb').write(cle_shade.write_stds(raw, tod))
