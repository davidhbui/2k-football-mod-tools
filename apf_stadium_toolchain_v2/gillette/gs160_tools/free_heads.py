import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain',os.path.expanduser('~/mnt/Downloads/2k8Textures')]
import apf_pkg_build as B, apf_inner
from build_xbox_gallery import decode_base
from PIL import Image
from pathlib import Path
IDX=Path(os.path.expanduser('~/mnt/Downloads/PC Handheld/NFL Games/test folder/0A'))
ids=[int(x) for x in sys.argv[1].split(',')]
thumbs=[]
for nid in ids:
    e,rec,raw,blocks=B.read_source(IDX,f'player_head_id_{nid}.iff'); part=lambda p: bytes(blocks[p.block_index][p.offset:p.offset+p.length]); fs={f.name:f for f in rec.files}
    out=[]
    print(nid,'files',sorted(fs))
    for tn in ('face','hair'):
        if tn not in fs: out.append(Image.new('RGBA',(64,64),(255,0,255,255))); continue
        f=fs[tn]; md=apf_inner.parse_txtr_metadata(part(f.parts[0])); w,h,rgba=decode_base(apf_inner,md,part(f.parts[-1])); out.append(Image.frombytes('RGBA',(w,h),rgba))
    a=np.asarray(out[0]).astype(float); cheek=a[int(a.shape[0]*0.45):int(a.shape[0]*0.6),int(a.shape[1]*0.3):int(a.shape[1]*0.45),:3].mean((0,1))
    hz=np.asarray(out[1]).astype(float)[...,:3]; print(nid,'face',out[0].size,'cheek',cheek.round(0),'| hair',out[1].size,'mean',hz.mean((0,1)).round(0),'alpha mean',np.asarray(out[1])[...,3].mean().round(0))
    t=Image.new('RGB',(256,128)); t.paste(out[0].convert('RGB').resize((128,128)),(0,0)); t.paste(out[1].convert('RGB').resize((128,128)),(128,0)); thumbs.append(t)
cols=3; can=Image.new('RGB',(256*cols,128*((len(thumbs)+cols-1)//cols))); [can.paste(t,((i%cols)*256,(i//cols)*128)) for i,t in enumerate(thumbs)]
can.save(os.path.expanduser('~/mnt/Downloads/2k8Textures/_work/free_heads.png'))
