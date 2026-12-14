import sys, os, numpy as np
from pathlib import Path
from PIL import Image
TEX=Path(os.path.expanduser('~/mnt/Downloads/2k8Textures')); sys.path[:0]=['.',str(TEX)]
import xbox_digit_patch as XD; XD.load(Path(os.path.expanduser('~/mnt/2k-football-mod-tools')))
import apf_inner, pkg_read as PR
import apf_xenos_bc1_mip_layout as bc1, apf_pants_color_transport as tr
pk=Path(sys.argv[1]); nid=int(sys.argv[2],16) if len(sys.argv)>2 else None
data=pk.read_bytes()
import json
plan=json.load(open(next(pk.parent.glob('gillette_*_plan.json'))))
it=[x for x in plan['packages'] if x['package_file']==pk.name][0]
r,b=PR.read_pkg(data,int(it['name_id'],16))
out=[]
for f in r.files:
    if f.name not in ('number_3_color','number_8_color'): continue
    hp,bp=f.parts[0],f.parts[-1]; md=apf_inner.parse_txtr_metadata(b[hp.block_index][hp.offset:hp.offset+hp.length]); base=bytes(b[bp.block_index][bp.offset:bp.offset+bp.length])
    locs=bc1.derive_layout(dict(md)); print(f.name,md['format'],[(l.width,l.height) for l in locs])
    row=[]
    for l in locs:
        im=np.frombuffer(tr.decode_linear_bc1(bc1.extract_linear_bc1(base,l),l),np.uint8).reshape(l.height,l.width,4)
        if l.width>=8: print('  level',l.width,'unique colours',len(np.unique(im[...,:3].reshape(-1,3),axis=0)), 'sample colours',np.unique(im[...,:3].reshape(-1,3),axis=0)[:6].tolist())
        row.append(Image.fromarray(im[...,:3]).resize((256,256),Image.NEAREST))
    sheet=Image.new('RGB',(256*len(row),256)); [sheet.paste(x,(i*256,0)) for i,x in enumerate(row)]; out.append(sheet)
can=Image.new('RGB',(max(x.width for x in out),256*len(out))); [can.paste(x,(0,i*256)) for i,x in enumerate(out)]
can.save(os.path.expanduser('~/mnt/Downloads/2k8Textures/_work/num_mips.png'))
