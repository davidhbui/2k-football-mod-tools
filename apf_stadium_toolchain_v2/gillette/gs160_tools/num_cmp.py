import sys, os, json, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
TEX=Path(os.path.expanduser('~/mnt/Downloads/2k8Textures')); sys.path[:0]=['.',str(TEX)]
import xbox_digit_patch as XD; XD.load(Path(os.path.expanduser('~/mnt/2k-football-mod-tools')))
import apf_inner, pkg_read as PR, apf_xenos_bc1_mip_layout as bc1, apf_pants_color_transport as tr
NID=0
def levels(pk, digit):
    plan=json.load(open(next(Path(sys.argv[1]).glob('gillette_*_plan.json')))); it=[x for x in plan['packages'] if x['package']=='uniform_number_04.iff'][0]
    r,b=PR.read_pkg(Path(pk).read_bytes(),int(it['name_id'],16)); f=[x for x in r.files if x.name==f'number_{digit}_color'][0]
    hp,bp=f.parts[0],f.parts[-1]; md=apf_inner.parse_txtr_metadata(bytes(b[hp.block_index][hp.offset:hp.offset+hp.length])); base=bytes(b[bp.block_index][bp.offset:bp.offset+bp.length])
    return [np.frombuffer(tr.decode_linear_bc1(bc1.extract_linear_bc1(base,l),l),np.uint8).reshape(l.height,l.width,4)[...,:3].astype(float)/255 for l in bc1.derive_layout(dict(md))]
road=dict(bg=np.array([238,238,236.]),B=np.array([22,32,62.]),R=np.array([200,30,45.]),G=np.array([238,238,236.]))
home=dict(bg=np.array([22,32,62.]),B=np.array([238,238,236.]),R=np.array([200,30,45.]),G=np.array([170,170,175.]))
def tint(a,p):
    r,g,b=a[...,0:1],a[...,1:2],a[...,2:3]; s=np.clip(r+g+b,0,1); w=1-s
    return np.clip(p['bg']*w+p['B']*b+p['R']*r+p['G']*g,0,255).astype(np.uint8)
rows=[]
for tag,pk in (('old',sys.argv[2]),('new',sys.argv[3])):
    for pal_n,pal in (('road',road),('home',home)):
        row=[]
        for dg in (8,3,7):
            L=levels(pk,dg)
            for lv in (2,3,4,5):
                im=Image.fromarray(tint(L[lv],pal)).resize((128,128),Image.BILINEAR); row.append(im)
        can=Image.new('RGB',(128*len(row)+90,128),(40,40,40)); [can.paste(x,(90+i*128,0)) for i,x in enumerate(row)]; ImageDraw.Draw(can).text((4,56),f'{tag} {pal_n}',fill=(255,255,0)); rows.append(can)
out=Image.new('RGB',(rows[0].width,128*len(rows))); [out.paste(x,(0,i*128)) for i,x in enumerate(rows)]
out.save(os.path.expanduser('~/mnt/Downloads/2k8Textures/_work/num_cmp.png')); print('ok')
