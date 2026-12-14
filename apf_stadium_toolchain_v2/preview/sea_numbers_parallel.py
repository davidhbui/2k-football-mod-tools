import sys, os, time, pickle; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
ART, OUT = sys.argv[1:3]
def enc(nm):
    import tex_pkg as TP, _paths, apf_pkg_build as B, apf_inner
    from PIL import Image
    e, rec, raw, blocks = B.read_source(_paths.IDX, 'uniform_number_11.iff')
    g = lambda f, k: bytes(blocks[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset + f.parts[k].length])
    f = [x for x in rec.files if x.name == nm][0]; md = apf_inner.parse_txtr_metadata(g(f, 0)); k = len(f.parts) - 1
    new = TP.XD._encode_all_levels(nm, g(f, k), md, Image.open(f'{ART}/{nm}.png').convert('RGBA'), mode='normal' if 'normal' in nm else 'mask')[0]
    return (nm, k, new)
if __name__ == '__main__':
    t = time.time(); names = [f'number_{d}_{s}' for d in range(10) for s in ('normal', 'color')]
    with Pool(min(10, os.cpu_count() or 4)) as p: res = p.map(enc, names)
    pickle.dump(res, open(OUT, 'wb')); print('encoded', len(res), round(time.time() - t), 's')
