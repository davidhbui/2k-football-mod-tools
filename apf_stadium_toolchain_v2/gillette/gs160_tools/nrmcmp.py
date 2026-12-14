import sys, numpy as np, os
sys.path[:0]=['.','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
sys.path.append(os.path.expanduser('~/mnt/Downloads/2k8Textures'))
import uniform_numbers, pkg_read as PR, apf_inner
from build_xbox_gallery import decode_base
from PIL import Image
from pathlib import Path
def nrm(p,nid):
    r,b=PR.read_pkg(Path(p).read_bytes(),nid); f=[x for x in r.files if x.name=='helmet_normal'][0]
    md=apf_inner.parse_txtr_metadata(PR.part(r,b,'helmet_normal','TXTR',0)); w,h,rgba=decode_base(apf_inner,md,PR.part(r,b,'helmet_normal','TXTR',len(f.parts)-1))
    return np.asarray(Image.frombytes('RGBA',(w,h),rgba)).astype(int)
nid=int(sys.argv[3],16); a=nrm(sys.argv[1],nid); b=nrm(sys.argv[2],nid)
D=np.abs(a-b).max(-1); print(a.shape,'px differ',(D>0).mean().round(4),'>4',(D>4).mean().round(4),'>16',(D>16).mean().round(4),'max',D.max(), 'mean per ch', np.abs(a-b).mean((0,1)).round(2))
if len(sys.argv)>4: Image.fromarray(np.clip(D*8,0,255).astype(np.uint8)).save(sys.argv[4])
