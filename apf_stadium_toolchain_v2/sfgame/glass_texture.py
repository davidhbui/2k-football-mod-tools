"""SF73 (user: "tint the windows a bit darker"): our own smoked skybox glass over Metro texture 46 (256^2 DXT5,
material 61's window glass, its only user).  Same layout as Metro's sheet so the lux_glass UVs (u = one 3.8 m
box) still fit: three panes across, a transom at ~36 % height, thin mullions.  Panes are dark blue-grey with a soft
sky reflection towards the top and a faint diagonal sheen, alpha ~0.66 (Metro's ~0.6, lighter grey), so the lit
rooms behind read through darker; mullions are opaque dark bronze.
"""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

W = H = 256
PANE_ALPHA = 186   # SF75 (user): a bit darker again (SF73 168)
MULLION = (70, 72, 74)


def paint(seed=3):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:H, 0:W].astype(float)
    t = y / H
    rgb = np.zeros((H, W, 3))
    rgb[:] = (31, 40, 54)
    rgb += (t[..., None] < 0.36) * 4                                    # upper lights a touch lighter
    refl = np.exp(-((t - 0.12) / 0.18) ** 2) * 26                       # sky reflection near the top
    rgb += refl[..., None] * np.array([0.8, 0.9, 1.0])
    sheen = np.exp(-(((x + y * 0.6) % 170 - 60) / 14) ** 2) * 12         # faint diagonal sheen
    rgb += sheen[..., None]
    n = gaussian_filter(rng.normal(0, 1, (H, W)), 6, mode='wrap'); n /= n.std()
    rgb += n[..., None] * 3
    a = np.full((H, W), float(PANE_ALPHA))
    # mullions: verticals at the pane edges (wrap at u 0 / 1), transom
    mull = np.zeros((H, W), bool)
    for xc in (0, 85, 170, 255):
        mull |= np.abs(x - xc) < 3.5
    mull |= np.abs(y - 92) < 3.0
    mull |= (y < 3) | (y > H - 4)
    rgb[mull] = MULLION
    a[mull] = 255
    edge = np.zeros((H, W), bool)                                       # thin light edge on the frames
    for xc in (0, 85, 170, 255):
        edge |= np.abs(np.abs(x - xc) - 3.5) < 1
    rgb[edge & ~mull] += 18
    out = np.dstack([np.clip(rgb, 0, 255), a]).astype(np.uint8)
    return Image.fromarray(out, 'RGBA')


if __name__ == '__main__':
    im = paint()
    bg = Image.new('RGBA', im.size, (214, 196, 160, 255))               # over the lit room colour
    Image.alpha_composite(bg, im).convert('RGB').resize((512, 512)).save(
        '/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/glass_new.png')
