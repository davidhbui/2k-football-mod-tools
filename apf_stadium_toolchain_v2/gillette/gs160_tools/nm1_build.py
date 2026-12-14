import sys, os, json, hashlib
TEX=os.path.expanduser('~/mnt/Downloads/2k8Textures'); sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain',TEX]
import xbox_digit_patch as XD; XD.load(__import__('pathlib').Path(os.path.expanduser('~/mnt/2k-football-mod-tools')))
import numpy as np, apf_pkg_build as B, apf_inner, pkg_read as PR, numbers_nm1 as NM
from build_xbox_gallery import decode_base
from PIL import Image
from pathlib import Path
IDX=Path(os.path.expanduser('~/mnt/Downloads/PC Handheld/NFL Games/test folder/0A'))
K=Path(sys.argv[1]); OUT=Path(os.path.expanduser(sys.argv[2]))
plan=json.load(open(next(K.glob('gillette_*_plan.json')))); it=[x for x in plan['packages'] if x['package']=='uniform_number_04.iff'][0]
name=it['package']; e,rec,raw,blocks=B.read_source(IDX,name); r,b=PR.read_pkg((K/it['package_file']).read_bytes(),int(it['name_id'],16))
g=lambda bl,f,k: bytes(bl[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset+f.parts[k].length])
sw={(f0.name,f0.type_name,k):g(b,f1,k) for f0,f1 in zip(rec.files,r.files) for k in range(len(f0.parts)) if g(blocks,f0,k)!=g(b,f1,k)}
orig_down=XD._downsample_mask
XD._downsample_mask=lambda image,w,h,mode: NM.level_image(BASE[0],w,h)
for f0,f1 in zip(rec.files,r.files):
    if not f0.name.endswith('_color'): continue
    k=len(f0.parts)-1; md=apf_inner.parse_txtr_metadata(g(b,f1,0)); base=g(b,f1,k)
    w,h,rgba=decode_base(apf_inner,md,base); img=Image.frombytes('RGBA',(w,h),rgba)
    BASE=[img]                                                # base level untouched; mips derive from it
    sw[(f0.name,'TXTR',k)]=XD._encode_all_levels(f0.name,base,md,BASE[0],mode='nm1')[0]
XD._downsample_mask=orig_down
pkg,_=B.build_package(IDX,name,sw); B.verify_package(pkg,IDX,name,sw); OUT.write_bytes(pkg)
ent=dict(it,package_file=OUT.name,new_entry_size=len(pkg),new_entry_sha256=hashlib.sha256(pkg).hexdigest())
json.dump(ent,open(str(OUT)+'.entry.json','w'),indent=1); print('ok',len(pkg),'colour textures rebuilt',sum(1 for x in sw if x[0].endswith('_color')))
