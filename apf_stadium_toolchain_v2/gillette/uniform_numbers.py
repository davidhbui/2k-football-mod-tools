#!/usr/bin/env python3
"""Patriots jersey numbers, less stretched (user, 2026-10-15): squash every glyph vertically inside its texture.

The game maps the 512 x 512 number texture onto the jersey roughly 1:1, so a glyph's width / height on the
jersey is its width / height in the texture.  The Patriots set (uniform_number_04.iff, our numbering row 862)
has a "0" of 306 x 512 px (0.60); the real 2026 numbers are about 0.73.  Squashing the glyphs to 82 % of their
height (centred slightly high, so the gap to the wordmark stays small) gives 0.73 without making two-digit numbers
collide, which widening would.  Colour masks resample NEAREST (pure regions); normal maps BILINEAR with a flat
(128, 128) background.  Every mip level is regenerated (xbox_digit_patch._encode_all_levels, majority mips).

The rebuilt package is installed by appending (apf_pkg_install), so the old 1.65 MB allocation does not matter.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TEX = Path('/sessions/affectionate-busy-carson/mnt/2k8Textures')
sys.path[:0] = [str(HERE), str(TEX)]
import apf_pkg_build as B                                              # noqa: E402
import xbox_digit_patch as XD                                          # noqa: E402
XD.load(HERE.parents[1])
import apf_inner                                                       # noqa: E402
from build_xbox_gallery import decode_base                             # noqa: E402

PACKAGE = 'uniform_number_04.iff'
SQUASH = 1.0           # NB6 (user): original digit height -- this package now only rebuilds the mips (box filter)
WIDEN = 1.0            # NB2 (user: numbers look thin): glyphs widened about the texture centre (ink 310 -> ~388 of 512 px)
MIP_MODE = 'box'       # GS4 (user): averaged mips -- box filter on the mask channels, instead of 'majority'


_orig_down = XD._downsample_mask


def _downsample(image, width, height, mode):
    """'box': plain average of each footprint (premultiplied by nothing -- the masks are opaque).  If the shader
    colours each mask channel independently, an averaged texel is exactly the right blend of the two colours, so
    outlines thin out with distance instead of growing (the red edge seen with 'majority' mips)."""
    if mode == 'box':
        return image.convert('RGBA').resize((width, height), Image.BOX)
    return _orig_down(image, width, height, mode)


XD._downsample_mask = _downsample
BOLD_COUNTER = 12     # NB22 (user: holes in 0 / 8 too big): counters shrink this many px (of 512) per side
BOLD_OUTER = 0        # NB22: outer growth tried (6 px) -- notched the inside corners of 1 / 3 / 4 / 6; counters only
ANCHOR = 0.12          # fraction of the freed height above the glyph (GS8, user photos: numbers sit high, just under the wordmark; was 0.40)


def squash(img: Image.Image, normal: bool) -> Image.Image:
    W, H = img.size
    h = int(round(H * SQUASH))
    bg = img.getpixel((0, 0))
    if normal:
        bg = (128, 128, bg[2], bg[3])
    out = Image.new('RGBA', (W, H), bg)
    w = int(round(W * WIDEN))
    g = img.resize((w, h), Image.BILINEAR if normal else Image.NEAREST)
    g = g.crop(((w - W) // 2, 0, (w - W) // 2 + W, h))          # ink stays inside (margins ~100 px -> ~62 px)
    out.paste(g, (0, int(round((H - h) * ANCHOR))))
    return out


def _shift_pass(lab_bg, img_list, k_of, W=45):
    """Move every edge band away from the background regions in lab_bg (a label image; 0 = ink) by k px
    (chessboard metric, so square corners stay square and 45-degree chamfers stay 45 degrees).  new(p) =
    old(p + k*s), s = sign(p - nearest eroded-background pixel), for ink within W of it; the eroded background
    itself takes the old background value."""
    from scipy import ndimage as nd
    H, Wd = lab_bg.shape
    bg2 = np.zeros_like(lab_bg, bool); kmap = np.zeros(lab_bg.shape, int)
    for i in np.unique(lab_bg):
        if i == 0:
            continue
        m = lab_bg == i; k = k_of(i, m)
        if k <= 0:
            bg2 |= m; continue
        e = nd.binary_erosion(m, np.ones((2 * k + 1, 2 * k + 1), bool), border_value=1)
        bg2 |= e; kmap[m | nd.binary_dilation(m, np.ones((2 * W + 1,) * 2, bool))] = np.maximum(kmap[m | nd.binary_dilation(m, np.ones((2 * W + 1,) * 2, bool))], k)
    d, ind = nd.distance_transform_cdt(~bg2, metric='chessboard', return_indices=True)
    yy, xx = np.mgrid[0:H, 0:Wd]
    sy = np.sign(yy - ind[0]); sx = np.sign(xx - ind[1])
    zone = (~bg2) & (d <= W) & (kmap > 0)
    qy = np.clip(yy + kmap * sy, 0, H - 1); qx = np.clip(xx + kmap * sx, 0, Wd - 1)
    out = []
    for a, bgval in img_list:
        b = a.copy()
        b[zone] = a[qy[zone], qx[zone]]
        b[bg2] = bgval
        out.append(b)
    return out


def bolden(color: Image.Image, normal: Image.Image):
    """NB22: smaller counters (holes) + slightly bolder outside, applied identically to colour mask and normal map."""
    from scipy import ndimage as nd
    c = np.asarray(color.convert('RGBA')).copy(); n = np.asarray(normal.convert('RGBA')).copy()
    cbg = c[0, 0].copy(); nbg = n[0, 0].copy()
    for stage in ('counter', 'outer'):
        ink = c[..., :3].max(2) > 40
        lab, k = nd.label(~ink)
        border = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
        if stage == 'counter':
            lab = np.where(np.isin(lab, list(border)), 0, lab)
            def k_of(i, m):
                ys, xs = np.nonzero(m); minor = min(np.ptp(ys), np.ptp(xs)) + 1
                if m.sum() < 0.9 * (np.ptp(ys) + 1) * (np.ptp(xs) + 1):
                    return 0                                     # 4's triangle: already small, and slants shift badly
                return int(min(BOLD_COUNTER, minor // 4))
        else:
            lab = np.where(np.isin(lab, list(border)), 1, 0)
            k_of = lambda i, m: BOLD_OUTER
        if not lab.any():
            continue
        c, n = _shift_pass(lab, [(c, cbg), (n, nbg)], k_of)
    return Image.fromarray(c, 'RGBA'), Image.fromarray(n, 'RGBA')


def build(index_0a: Path, preview_dir: Path | None = None):
    e, rec, raw, blocks = B.read_source(index_0a, PACKAGE)
    swaps, report = {}, []
    dec = {}
    for f in rec.files:
        if f.type_name != 'TXTR' or not (f.name or '').startswith('number_'):
            continue
        hp, bp = f.parts[0], f.parts[-1]
        md = apf_inner.parse_txtr_metadata(blocks[hp.block_index][hp.offset:hp.offset + hp.length])
        base = blocks[bp.block_index][bp.offset:bp.offset + bp.length]
        w, h, rgba = decode_base(apf_inner, md, base)
        dec[f.name] = (f, md, base, Image.frombytes('RGBA', (w, h), rgba))
    bold = {}
    for nm in dec:
        if nm.endswith('_color') and BOLD_COUNTER + BOLD_OUTER > 0:
            stem = nm[:-6]
            cn = squash(dec[nm][3], False); nn = squash(dec[stem + '_normal'][3], True)
            bold[nm], bold[stem + '_normal'] = bolden(cn, nn)
    for nm, (f, md, base, img) in dec.items():
        normal = f.name.endswith('_normal')
        new = bold.get(nm) or squash(img, normal)
        if preview_dir:
            new.save(preview_dir / f'{f.name}.png')
        cache = Path(f'/tmp/gs/uni/cache_{MIP_MODE}_b{BOLD_COUNTER}o{BOLD_OUTER}_a{int(ANCHOR * 100)}_w{int(WIDEN * 100)}_s{int(SQUASH * 100)}') / f'{f.name}.bin'
        if cache.is_file():
            data, levels = cache.read_bytes(), -1
        else:
            data, levels = XD._encode_all_levels(f.name, base, md, new, mode=MIP_MODE)
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(data)
        assert len(data) == len(base)
        swaps[(f.name, 'TXTR', len(f.parts) - 1)] = data
        m = np.asarray(img)[..., :3].max(2) > 40
        report.append((f.name, levels))
    pkg, rep = B.build_package(index_0a, PACKAGE, swaps)
    B.verify_package(pkg, index_0a, PACKAGE, swaps)
    rep['textures'] = report
    return pkg, rep, swaps


if __name__ == '__main__':
    out = Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/gs/uni/numbers')
    out.mkdir(parents=True, exist_ok=True)
    pkg, rep, _ = build(Path('/sessions/affectionate-busy-carson/mnt/test folder/0A'), out)
    print(rep['package'], len(pkg), 'retail', rep['source_entry_size'], 'changed blocks', rep['changed_blocks'], len(rep['textures']), 'textures')
