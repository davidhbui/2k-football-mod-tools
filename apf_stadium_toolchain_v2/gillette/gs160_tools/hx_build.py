"""Build player_head_id_<N> with head_extras (locks + mouthguard) -> package + plan entry json."""
import sys, os, json, hashlib
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain',os.path.expanduser('~/mnt/Downloads/2k8Textures')]
import numpy as np, apf_pkg_build as B, apf_inner, head_extras as HX
import head_likeness as HL
from build_xbox_gallery import decode_base
from PIL import Image
from pathlib import Path
IDX=Path(os.path.expanduser('~/mnt/Downloads/PC Handheld/NFL Games/test folder/0A'))
nid=int(sys.argv[1]); out=Path(os.path.expanduser(sys.argv[2]))
name=f'player_head_id_{nid}.iff'
e,rec,raw,blocks=B.read_source(IDX,name); part=lambda p: bytes(blocks[p.block_index][p.offset:p.offset+p.length]); fs={f.name:f for f in rec.files}
sw={}
d=part(fs['hi_head'].parts[0]); newd,rep=HX.apply(d); sw[('hi_head','SCNE',0)]=newd
tex='hair' if 'hair' in fs else 'face'                 # the cap samples the hair texture when the head has one
f=fs[tex]; md=apf_inner.parse_txtr_metadata(part(f.parts[0])); base=part(f.parts[-1])
w,h,rgba=decode_base(apf_inner,md,base); img=HX.paint_guard_patch(Image.frombytes('RGBA',(w,h),rgba))
sw[(tex,'TXTR',len(f.parts)-1)]=HL.XD._encode_all_levels(tex,base,md,img,mode='box')[0]
pkg,_=B.build_package(IDX,name,sw); B.verify_package(pkg,IDX,name,sw); out.write_bytes(pkg)
ent={'package':name,'name_id':hex(B.name_id(name)),'source_row':e.table_index,'source_entry_size':len(raw),'source_entry_sha256':hashlib.sha256(raw).hexdigest(),
     'new_entry_size':len(pkg),'new_entry_sha256':hashlib.sha256(pkg).hexdigest(),'package_file':out.name,'tod':'face'}
json.dump(ent,open(str(out)+'.entry.json','w'),indent=1); print(rep,'texture',tex,len(pkg))
img.save(os.path.expanduser(f'~/mnt/Downloads/2k8Textures/_work/hx_{nid}_{tex}.png'))
