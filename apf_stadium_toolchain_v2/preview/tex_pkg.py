"""Rebuild uniform packages from mask PNGs (all mip levels regenerated), as same-name package swaps for apf_pkg_install.
  build(name, {inner_texture_name: PIL image}, out_pkg, src_pkg=None, src_name_id=None)
Formats: BC1 (*_color fmt 18), BC3 (shoulder/jersey_color fmt 20), DXN (fmt 49: helmet_color, *_normal).
Mips: region masks are box-averaged (soft edges, like a normal mip; the shader blends region colours); normal maps are
box-averaged and renormalised."""
import sys, os, json, hashlib; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from pathlib import Path
import xbox_digit_patch as XD; XD.load(_paths.TC2.parent)
import apf_pkg_build as B, pkg_read as PR, apf_inner
import apf_xenos_mip_layout as xenos_mips, apf_uniform_mip_patch as bc3

def _ds(image, w, h, mode):
    if mode == 'normal':
        a = np.asarray(image.convert('RGBA').resize((w, h), Image.BOX)).astype(float)
        n = (a[..., :2] - 127.5) / 127.5; z = np.sqrt(np.clip(1 - (n ** 2).sum(-1), 0, 1)); l = np.sqrt((n ** 2).sum(-1) + z ** 2) + 1e-9
        out = a.copy(); out[..., :2] = np.round(127.5 + n / l[..., None] * 127.5); out[..., 3] = 255
        return Image.fromarray(out.astype(np.uint8), 'RGBA')
    return image.convert('RGBA').resize((w, h), Image.BOX)
XD._downsample_mask = _ds

def _bc3(texture, md, image):
    locs = xenos_mips.derive_layout(md); base = image.convert('RGBA')
    for loc in locs:
        lin = xenos_mips.extract_linear_bc3(texture, loc); cur = bc3._decode_linear_bc3(lin, loc)
        want = (base if (loc.width, loc.height) == base.size else base.resize((loc.width, loc.height), Image.BOX)).tobytes()
        enc, idx = bc3._encode_changed_blocks(lin, cur, want, loc)
        texture = xenos_mips.insert_linear_bc3(texture, loc, enc)
    return texture

def build(name, images, out, src_pkg=None, src_name_id=None):
    e, rec, raw, blocks = B.read_source(_paths.IDX, name)
    g = lambda bl, f, k: bytes(bl[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset + f.parts[k].length])
    sw = {}; files = rec.files; bl = blocks
    if src_pkg:                                                        # start from a mod package (e.g. the kit's helmet)
        r, b = PR.read_pkg(Path(src_pkg).read_bytes(), int(src_name_id, 16)); files, bl = r.files, b
        sw = {(f0.name, f0.type_name, k): g(b, f1, k) for f0, f1 in zip(rec.files, r.files) for k in range(len(f0.parts)) if g(blocks, f0, k) != g(b, f1, k)}
    for f in files:
        if f.name not in images: continue
        k = len(f.parts) - 1; md = apf_inner.parse_txtr_metadata(g(bl, f, 0)); tex = g(bl, f, k); img = images[f.name]
        fmt = md.get('format'); assert img.size == (md['width'], md['height']), (f.name, img.size, md['width'], md['height'])
        if fmt == 20: new = _bc3(tex, md, img)
        elif fmt == 49: new = XD._encode_all_levels(f.name if f.name.endswith('_normal') else f.name + '__as_normal', tex, md, img, mode='normal' if f.name.endswith('_normal') else 'mask')[0]
        else: new = XD._encode_all_levels(f.name, tex, md, img, mode='mask')[0]
        sw[(f.name, 'TXTR', k)] = new
    missing = set(images) - {f.name for f in files}; assert not missing, missing
    pkg, _ = B.build_package(_paths.IDX, name, sw); B.verify_package(pkg, _paths.IDX, name, sw); Path(out).write_bytes(pkg)
    ent = {'package': name, 'name_id': hex(B.name_id(name)), 'source_row': e.table_index, 'source_entry_size': len(raw),
           'source_entry_sha256': hashlib.sha256(raw).hexdigest(), 'new_entry_size': len(pkg),
           'new_entry_sha256': hashlib.sha256(pkg).hexdigest(), 'package_file': Path(out).name}
    json.dump(ent, open(str(out) + '.entry.json', 'w'), indent=1)
    return pkg, ent, e, raw
