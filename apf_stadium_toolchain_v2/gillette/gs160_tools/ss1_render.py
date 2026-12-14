import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']; sys.path.append(os.path.expanduser('~/w/gs160'))
import pkg_read as PR, shoulder_reshape as SR, rast as MK, sleeves_sl1 as SL, tape_t1 as TT
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
r,b=PR.read_pkg(Path(os.path.expanduser('~/w/gs160/ss1_global.pkg')).read_bytes(),0xdb5e3e48)
r0,b0=PR.read_pkg(Path(os.path.expanduser('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos/gillette_sf15_global.pkg')).read_bytes(),0xdb5e3e48)
fnt=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14); W=260; rows=[]
for nm in ('player','player_lo'):
    n,m,s0,C,S,P,dr,idx=SR._mesh(PR.part(r,b,nm,'SCNE',0)); _o=SR._mesh(PR.part(r0,b0,nm,'SCNE',0)); R=SL.roles(_o[5],_o[6])[1]
    patch=TT._patch_draws(_o[5],_o[6])[1][0]; tr=lambda k: SL._tris(dr,idx,k,len(P))
    torso=[k for k,w in enumerate(dr) if w[6]>700 and abs(P[w[5]:w[5]+w[6],0]).max()<40][0] if nm=='player' else 0
    base=[(P,tr(torso),(30,40,90))]+[(P,tr(k),(190,150,120)) for k in R['skin']]
    arms=SL.arms_from_hi(PR.part(r0,b0,'player','SCNE',0)); A=arms[1]
    def puff(Q,k):
        Q=Q.copy(); v=np.arange(dr[k][5],dr[k][5]+dr[k][6]); t,th,rho=A.coords(Q[v])
        for i,j in enumerate(v): Q[j]=A.point(t[i],th[i],rho[i]+0.12)[0]
        return Q
    P=puff(P,R['undershirt']); P0u=puff(_o[5],R['undershirt'])
    U=R['undershirt']; sets=[('stock sleeve 2 (before)',[(P0u,SL._tris(_o[6],_o[7],U,len(P)),(30,30,35))]),('short sleeve (sleeve 2)',[(P,tr(U),(30,30,35))]),
          ('short sleeve 1 + tape (elbow 12)',[(P,tr(U),(235,235,235)),(P,tr(patch),(240,240,240))]),
          ('short 2 + wrist 9 + tape',[(P,tr(U),(30,30,35)),(P,tr(R['sleeve_b']),(30,30,35)),(P,tr(patch),(240,240,240))])]
    sk=np.concatenate([np.arange(dr[k][5],dr[k][5]+dr[k][6]) for k in R['skin']]); c=P[sk].mean(0)
    for yaw,pitch in ((-75,15),(160,10),(-150,10)):
        row=Image.new('RGB',(len(sets)*W,W+26),(12,12,12)); dd=ImageDraw.Draw(row)
        for i,(lab,ps) in enumerate(sets):
            row.paste(MK.draw(base+ps,yaw,pitch,c,W*0.95/62,W=W),(i*W,26)); dd.text((i*W+4,5),f'{nm}: {lab}',fill=(255,220,90),font=fnt)
        rows.append(row)
can=Image.new('RGB',(rows[0].width,sum(x.height for x in rows))); y=0
for x in rows: can.paste(x,(0,y)); y+=x.height
can.save(os.path.expanduser('~/mnt/2k-football-mod-tools/apf_stadium_toolchain_v2/gillette/checks/SS1_shortsleeve.png')); print('ok')
