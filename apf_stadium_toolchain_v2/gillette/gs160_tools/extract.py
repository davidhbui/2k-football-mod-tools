import sys, numpy as np, hashlib
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
from pathlib import Path
import apf_pkg_build as B, apf_inner, pkg_read as PR
from PIL import Image
sys.path.append(str(Path.home()/'mnt/Downloads/2k8Textures'))
from build_xbox_gallery import decode_base
IDX=Path.home()/'mnt/Downloads/PC Handheld/NFL Games/test folder/0A'
K=Path.home()/'mnt/Downloads/2k8Textures/Gillette GS159 - ESPN scorebug'
O=Path.home()/'w/gs160'
e, rec, raw, blocks = B.read_source(IDX, 'global.iff')
print('global row', e.table_index, hex(e.name_id), len(raw))
def part(rec,blocks,name,typ,k):
    f=[x for x in rec.files if x.name==name and x.type_name==typ][0]; p=f.parts[k]
    return bytes(blocks[p.block_index][p.offset:p.offset+p.length]), f
sc,_=part(rec,blocks,'helmet_00','SCNE',0)
(O/'helmet_00_stock.scne').write_bytes(sc); print('stock scne md5', hashlib.md5(sc).hexdigest(), len(sc))
def occ(rec,blocks):
    md_,f=part(rec,blocks,'helmet_00_occlusion','TXTR',0); b,_=part(rec,blocks,'helmet_00_occlusion','TXTR',len(f.parts)-1)
    md=apf_inner.parse_txtr_metadata(md_); w,h,rgba=decode_base(apf_inner,md,b)
    print('occ fmt', md if not isinstance(md,dict) else {k:md[k] for k in list(md)[:8]})
    return np.asarray(Image.frombytes('RGBA',(w,h),rgba))
a=occ(rec,blocks); Image.fromarray(a).save(O/'occ_stock.png')
pkg=(K/'gillette_sb1_global.pkg').read_bytes()
r2,b2=PR.read_pkg(pkg,e.name_id)
a2=occ(r2,b2); Image.fromarray(a2).save(O/'occ_gs159.png')
s2,_=part(r2,b2,'helmet_00','SCNE',0); (O/'helmet_00_gs159.scne').write_bytes(s2); print('gs159 scne md5',hashlib.md5(s2).hexdigest())
