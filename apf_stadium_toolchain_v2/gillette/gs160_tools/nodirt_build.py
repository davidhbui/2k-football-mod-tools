"""ND1: no in-game dirt / helmet scuffs.  Package 659 = the kit's current one (NB31 weave + mips) + all nine
dirtmap_* textures set to their own clean value (R0 G0 B255 A0, what every untouched texel already holds), all mips."""
import sys, os, hashlib, json, numpy as np
sys.path[:0]=['.','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
E=os.path.expanduser; sys.path.append(E('~/mnt/Downloads/2k8Textures')); sys.path.insert(0,E('~/mnt/2k-football-mod-tools/tools'))
import uniform_numbers as U, apf_pkg_build as B, apf_outer, pkg_read as PR, apf_inner
import apf_xenos_mip_layout as L, apf_field_art_patch as FA
from build_xbox_gallery import decode_base
from PIL import Image
from pathlib import Path
IDX=Path(E('~/mnt/Downloads/PC Handheld/NFL Games/test folder/0A')); KIT=Path(E(sys.argv[1])); OUT=Path(E(sys.argv[2]))
arc=apf_outer.parse_archive(IDX); nid=[e for e in arc.entries if e.table_index==659][0].name_id; B.name_id=lambda _n: nid
e,rec,raw,blocks=B.read_source(IDX,'row_659')
src=lambda f,k: bytes(blocks[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset+f.parts[k].length])
# 1. carry over every part the kit's package already changes
r2,b2=PR.read_pkg((KIT/'gillette_nb31_weave_mips.pkg').read_bytes(),nid); sw={}
for fa,fb in zip(rec.files,r2.files):
    assert (fa.name,fa.type_name)==(fb.name,fb.type_name)
    for k in range(len(fa.parts)):
        d=bytes(b2[fb.parts[k].block_index][fb.parts[k].offset:fb.parts[k].offset+fb.parts[k].length])
        if d!=src(fa,k): sw[(fa.name,fa.type_name,k)]=d
print('carried over from nb31:',sorted(sw))
# 2. dirtmaps -> clean everywhere
rep={}
for f in rec.files:
    if not f.name.startswith('dirtmap_'): continue
    md=apf_inner.parse_txtr_metadata(src(f,0)); tex=src(f,len(f.parts)-1)
    w,h,rgba=decode_base(apf_inner,md,tex); a=np.asarray(Image.frombytes('RGBA',(w,h),rgba)).astype(int)
    clean=tuple(int(round(np.median(a[...,c][a[...,3]==0]))) for c in range(4))
    blk=FA.encode_bc3_block([clean]*16); new=tex
    for loc in L.derive_layout(dict(md)): new=L.insert_linear_bc3(new,loc,blk*loc.logical_block_count)
    w2,h2,rgba2=decode_base(apf_inner,md,new); a2=np.asarray(Image.frombytes('RGBA',(w2,h2),rgba2)).astype(int)
    assert len(new)==len(tex) and (a2==np.array(clean)).all(), f.name
    # every mip level reads back clean
    for loc in L.derive_layout(dict(md)): assert L.extract_linear_bc3(new,loc)==blk*loc.logical_block_count
    sw[(f.name,'TXTR',len(f.parts)-1)]=new; rep[f.name]=dict(clean=clean,dirty_texels_before=int((a[...,3]>8).sum()),levels=len(L.derive_layout(dict(md))))
print(json.dumps(rep))
pkg,r=B.build_package(IDX,'row_659',sw); B.verify_package(pkg,IDX,'row_659',sw)
OUT.write_bytes(pkg)
ent={'package':'row_659','name_id':hex(nid),'source_row':e.table_index,'source_entry_size':len(raw),'source_entry_sha256':hashlib.sha256(raw).hexdigest(),
     'new_entry_size':len(pkg),'new_entry_sha256':hashlib.sha256(pkg).hexdigest(),'package_file':OUT.name,'tod':'uniform'}
json.dump(ent,open(str(OUT)+'.json','w')); print(len(pkg), r.get('changed_blocks'))
