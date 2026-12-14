import sys, time, json, hashlib
sys.path[:0] = ['.', '../tc/apf_stadium_toolchain/tools', '/sessions/affectionate-busy-carson/mnt/2k8Textures']
import numpy as np
import uniform_numbers as U
XD = U.XD
import apf_pkg_build as B, apf_inner, f7_paint as FP
from build_xbox_gallery import decode_base
from PIL import Image
from pathlib import Path
IDX = Path('/sessions/affectionate-busy-carson/mnt/test folder/0A')
f = np.load('/tmp/gs/like/f7feat.npz')
FLATTEN = True   # NB51
GAIN = 1.8       # SF14: detail-texture strength (was 1.0)
OUT = Path('/tmp/gs/helmpk'); OUT.mkdir(exist_ok=True)
def build(i):
    name = f'uniform_helmet_{i:02d}.iff'
    e, rec, raw, blocks = B.read_source(IDX, name)
    ff = [x for x in rec.files if x.name == 'helmet_normal'][0]
    part = lambda p: blocks[p.block_index][p.offset:p.offset + p.length]
    md = apf_inner.parse_txtr_metadata(part(ff.parts[0])); base = part(ff.parts[-1])
    w, h, rgba = decode_base(apf_inner, md, base)
    import scipy.ndimage as nd
    flat = nd.binary_dilation(f['ok'] & f['out'], iterations=2) if FLATTEN else None
    new = FP.apply_normal(Image.frombytes('RGBA', (w, h), rgba), f['st'], f['sb'], gain=GAIN, flat=flat)
    data = XD._encode_all_levels('helmet_normal', base, md, new, mode='box')[0]
    assert len(data) == len(base)
    sw = {('helmet_normal', 'TXTR', len(ff.parts) - 1): data}
    pkg, rep = B.build_package(IDX, name, sw); B.verify_package(pkg, IDX, name, sw)
    (OUT / f'f7_{name}.pkg').write_bytes(pkg)
    ent = {'package': name, 'name_id': hex(e.name_id), 'source_row': e.table_index, 'source_entry_size': len(raw),
           'source_entry_sha256': hashlib.sha256(raw).hexdigest(), 'new_entry_size': len(pkg),
           'new_entry_sha256': hashlib.sha256(pkg).hexdigest(), 'package_file': f'f7_helmet_{i:02d}.pkg', 'tod': 'uniform'}
    json.dump(ent, open(OUT / f'f7_{name}.json', 'w'))
if __name__ == '__main__':
    for i in range(int(sys.argv[1]), int(sys.argv[2])):
        t = time.time(); build(i); print(i, round(time.time() - t, 1), flush=True)
