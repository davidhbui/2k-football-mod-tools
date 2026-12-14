"""SF72 (user photo of a pavilion roof: "improve the texture on the roof"): our own painting of terracotta barrel
tiles for the pavilion roofs, over Metro texture 31 (256^2 DXT5, the chain-link; material 47 is its only user and
now has building 49's opaque state with its own texture refs).

One repeat = 2.4 m x 2.4 m: across (u) 8 tile columns of 0.30 m, each a rounded cap (Roman barrel, ~55 % of the
column) with a flat-bottomed pan between caps; down the slope (v grows downhill) 6 courses of 0.40 m, each tile's
nose overlapping the course below with a shadow under it.  Lit from the upper left; per-tile colour variation,
soft weathering streaks running downhill and a few darker lichen spots.  Tiles seamlessly in u and v.
The ridge cap (model) maps across one cap column (CAP_U0..CAP_U1) with v running along the ridge.
"""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

W = H = 256
NCOL, NROW = 8, 6
CAP = 0.40                                  # cap share of a column
CAP_U0, CAP_U1 = (0.5 - CAP / 2) / NCOL, (0.5 + CAP / 2) / NCOL     # one cap column (texture u), centre 0.5 / NCOL


def paint(seed=11):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:H, 0:W].astype(float)
    cu = (x + 0.5) / W * NCOL                 # column coordinate
    rv = (y + 0.5) / H * NROW                 # course coordinate
    col = np.floor(cu).astype(int) % NCOL
    row = np.floor(rv).astype(int) % NROW
    fu = cu % 1.0                             # 0..1 across a column
    fv = rv % 1.0                             # 0 top (uphill edge) .. 1 nose (downhill edge)
    # height across: cap = half cylinder centred at 0.5, pan = shallow trough between caps
    d = (fu - 0.5) / (CAP / 2)
    capm = np.abs(d) < 1
    h = np.where(capm, np.sqrt(np.clip(1 - d ** 2, 0, 1)), -0.15 * np.sin(np.pi * np.clip((np.abs(fu - 0.5) - CAP / 2) / (1 - CAP), 0, 1)))
    # tiles rise a little towards their nose (they lap over the course below)
    h = h + 0.18 * fv
    # shading from the height field, light from the upper left
    gy, gx = np.gradient(h * 40.0)
    gx, gy = np.clip(gx, -2.5, 2.5), np.clip(gy, -2.5, 2.5)
    shade = 0.80 - 0.09 * gx - 0.04 * gy
    shade = np.where(capm, shade + 0.16 * np.sqrt(np.clip(1 - d ** 2, 0, 1)), shade - 0.03)   # caps catch light, pans darker
    # shadow cast by the course above onto the top of each tile; lit nose edge
    shade = shade - 0.42 * np.exp(-fv / 0.16)                      # shadow under the course above
    shade = shade + 0.12 * np.exp(-(1 - fv) / 0.05)                # lit nose edge
    # dark gap down the sides of each cap
    shade = shade - 0.12 * np.exp(-((np.abs(d) - 1) / 0.10) ** 2) * (np.abs(d) < 1.4)
    # per-tile colour (each cap / pan piece in each course)
    piece = (col * 2 + (~capm).astype(int)) * 17 + row * 131
    base = np.array([182, 86, 48], float)
    var = rng.normal(0, 1, (NCOL * 2 * 17 + NROW * 131 + 40, 3))
    tone = 1 + 0.09 * var[piece, 0][..., None] + np.stack([0.03 * var[piece, 1], 0.025 * var[piece, 2], -0.02 * var[piece, 1]], -1)
    img = base[None, None, :] * tone * shade[..., None]
    # weathering: streaks downhill (tileable), lichen spots, fine grain
    st = gaussian_filter(rng.normal(0, 1, (H, W)), (14, 1.5), mode='wrap'); st /= st.std()
    img *= (1 - 0.05 * np.clip(st, 0, None))[..., None]
    sp = gaussian_filter((rng.random((H, W)) > 0.996).astype(float), 1.6, mode='wrap'); sp /= max(sp.max(), 1e-6)
    img = img * (1 - 0.35 * sp[..., None]) + np.array([70, 74, 60]) * 0.35 * sp[..., None]
    g = gaussian_filter(rng.normal(0, 1, (H, W)), 0.7, mode='wrap'); g /= g.std()
    img *= (1 + 0.03 * g)[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert('RGBA')


if __name__ == '__main__':
    im = paint()
    t = Image.new('RGB', (512, 512)); [t.paste(im.convert('RGB'), (a, b)) for a in (0, 256) for b in (0, 256)]
    t.save('/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/roof_tex.png')
