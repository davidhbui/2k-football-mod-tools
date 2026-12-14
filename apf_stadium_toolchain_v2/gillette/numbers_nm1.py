"""NM1/NM2 (user 2026-10-27): road (white) jersey numbers fall apart at distance.  The number colour textures are region masks
(B = fill, R = inner outline, G = outer outline, black = jersey) in DXT1.  GS4 box-averaged every mip, so smaller levels
hold blends of 3-4 regions, which DXT1 (2 colours + blends per 4x4 block) cannot represent: the decoded mips come out
as off-colour specks, invisible on navy but glaring on white.  NM1 keeps the base level and regenerates the mips with
pure regions only, simplifying the art as it shrinks:
  256: majority region (pure);  128: outer outline -> jersey, majority;  <=64: inner outline -> fill, outer -> jersey
  (a plain bold digit), majority."""
import numpy as np
from PIL import Image

B_, R_, G_, K_ = (0, 0, 255), (255, 0, 0), (0, 255, 0), (0, 0, 0)


def classify(img):
    """RGBA mask -> label image 0 bg, 1 fill(B), 2 inner(R), 3 outer(G) by dominant channel."""
    a = np.asarray(img.convert('RGB')).astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    lab = np.zeros(a.shape[:2], np.uint8); m = np.maximum(np.maximum(r, g), b)
    on = m > 60
    lab[on & (b >= r) & (b >= g)] = 1; lab[on & (r > b) & (r >= g)] = 2; lab[on & (g > b) & (g > r)] = 3
    return lab


RED_SHARE = 0.30        # NM2: a texel is red outline if red covers >= this share of its footprint (keeps the outline)


def downsample(lab, w, h, level_merge, red_share=None):
    H, W = lab.shape; fy, fx = H // h, W // w
    L = lab.copy()
    for src, dst in level_merge.items(): L[L == src] = dst
    blk = L[:h * fy, :w * fx].reshape(h, fy, w, fx).transpose(0, 2, 1, 3).reshape(h, w, fy * fx)
    counts = np.stack([(blk == k).sum(-1) for k in range(4)], -1).astype(float)
    counts[..., 1] *= 1.0001                                    # ties go to the fill
    out = counts.argmax(-1).astype(np.uint8)
    if red_share is not None:
        # area-preserving: the red share threshold is chosen so red covers the same fraction of the texture as at full
        # size (a thin outline survives without swelling); never below a quarter of the footprint
        share = counts[..., 2] / (fy * fx); want = red_share
        if (share > 0).any():
            k = int(round(want * share.size))
            tau = max(np.sort(share.ravel())[::-1][max(k - 1, 0)], 0.25) if k > 0 else 1.1
            out[(share >= tau) & (share > 0)] = 2
    return out


PAL = {0: K_, 1: B_, 2: R_, 3: G_}


def region_colours(img):
    """the base level's typical colour for each region (the outer outline is ~60 % green in the shipped art)."""
    a = np.asarray(img.convert('RGB')); lab = classify(img)
    return {k: tuple(int(v) for v in np.median(a[lab == k], 0)) if (lab == k).any() else PAL[k] for k in range(4)}


def to_img(lab, pal=None):
    pal = pal or PAL; out = np.zeros(lab.shape + (4,), np.uint8); out[..., 3] = 255
    for k, c in pal.items(): out[lab == k, :3] = c
    return Image.fromarray(out, 'RGBA')


def level_image(base_img, w, h):
    lab = classify(base_img); W, H = base_img.size
    if (w, h) == (W, H): return base_img
    # NM2 (user): keep the red outline at every level (NM1 merged it into the fill at <=64 px).  The outer outline
    # (road: jersey white; home: silver) is dropped from 128 px down.
    merge = {} if w >= W // 2 else {3: 0}
    if SOFT:
        return soft_level(lab, w, h, merge, region_colours(base_img))
    return to_img(downsample(lab, w, h, merge, float((lab == 2).mean())), region_colours(base_img))


SOFT = True            # NM3: area-averaged region shares (anti-aliased, like a real mip) with the red outline boosted
RED_BOOST = 2.0        # red share multiplier once the outline is thinner than a texel, so it stays visible but thin


def soft_level(lab, w, h, merge, pal):
    H, W = lab.shape; fy, fx = H // h, W // w
    L = lab.copy()
    for src, dst in merge.items(): L[L == src] = dst
    blk = L[:h * fy, :w * fx].reshape(h, fy, w, fx).transpose(0, 2, 1, 3).reshape(h, w, fy * fx)
    sh = np.stack([(blk == k).mean(-1) for k in range(4)], -1)
    boost = 1.0 if fy <= 2 else RED_BOOST
    r = np.minimum(1.0, sh[..., 2] * boost); rest = sh.sum(-1) - sh[..., 2]
    scale = np.where(rest > 0, (1 - r) / np.maximum(rest, 1e-9), 0)
    for k in (0, 1, 3): sh[..., k] *= scale
    sh[..., 2] = r
    col = sum(sh[..., k:k + 1] * np.array(pal[k], float) for k in range(4))
    out = np.zeros((h, w, 4), np.uint8); out[..., :3] = np.clip(col + 0.5, 0, 255); out[..., 3] = 255
    return Image.fromarray(out, 'RGBA')
