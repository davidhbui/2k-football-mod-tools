import sys, os, json
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
import pkg_read as PR, apf_pkg_build as B, sleeves_sl1 as SL, tape_t2 as T2, tape_paint as TP, shortsleeve_ss2 as SS
from pathlib import Path
K=Path(sys.argv[1]); IDX=Path(os.path.expanduser('~/mnt/Downloads/PC Handheld/NFL Games/test folder/0A'))
g_it=[x for x in json.load(open(K/'gillette_gs165_plan.json'))['packages'] if x['package']=='global.iff'][0]
e,rec,raw,blocks=B.read_source(IDX,'global.iff'); r,b=PR.read_pkg((K/g_it['package_file']).read_bytes(),0xdb5e3e48)
g=lambda bl,f,k: bytes(bl[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset+f.parts[k].length])
sw={(f0.name,f0.type_name,k):g(b,f1,k) for f0,f1 in zip(rec.files,r.files) for k in range(len(f0.parts)) if g(blocks,f0,k)!=g(b,f1,k)}
arms=SL.arms_from_hi(sw[('player','SCNE',0)])
for nm in ('player','player_lo'):
    orig=sw[(nm,'SCNE',0)]
    T2.START_BELOW_HEM = 10.0; T2.INTERP_WEIGHTS = False   # far model: tape begins at the short-sleeve hem; T3's nearest-vertex weights (looked right in game)
    new,rep=(TP.build(orig,arms) if nm=='player' else T2.apply(orig,arms))
    new,rep2=SS.apply(new,arms,ref=orig); sw[(nm,'SCNE',0)]=new
    print(nm,{k:v for k,v in rep.items() if k[1]!='arm'},rep2)
pkg,_=B.build_package(IDX,'global.iff',sw); B.verify_package(pkg,IDX,'global.iff',sw)
Path(os.path.expanduser('~/w/gs160/t6_global.pkg')).write_bytes(pkg); print(len(pkg))
