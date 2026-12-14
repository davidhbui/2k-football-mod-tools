"""dump every TXTR of a stock package (from the test-folder game) to PNG: tex_dump.py NAME.iff OUTDIR"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import xbox_digit_patch as XD; XD.load(_paths.TC2.parent)
import apf_pkg_build as B, apf_inner
from build_xbox_gallery import decode_base
from PIL import Image
from pathlib import Path
IDX=_paths.IDX
def dump(name, out, pkg=None):
    e,rec,raw,blocks=B.read_source(IDX,name)
    if pkg:
        import pkg_read as PR; r,blocks=PR.read_pkg(Path(pkg[0]).read_bytes(),int(pkg[1],16)); files=r.files
    else: files=rec.files
    g=lambda f,k: bytes(blocks[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset+f.parts[k].length])
    os.makedirs(out,exist_ok=True); res=[]
    for f in files:
        if f.type_name!='TXTR': continue
        try:
            md=apf_inner.parse_txtr_metadata(g(f,0)); w,h,rgba=decode_base(apf_inner,md,g(f,len(f.parts)-1))
            p=f'{out}/{name[:-4]}__{f.name}.png'; Image.frombytes('RGBA',(w,h),rgba).save(p); res.append((f.name,w,h))
        except Exception as ex: res.append((f.name,'ERR',str(ex)[:60]))
    return res
if __name__=='__main__':
    for n in sys.argv[1:-1]: print(n, dump(n, sys.argv[-1]))
