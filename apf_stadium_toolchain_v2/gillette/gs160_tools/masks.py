"""Shell + each of the 14 SF15 facemask slots, side and front-3/4, flat-lit (fit check)."""
import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
sys.path.append(os.path.expanduser('~/w/gs160'))
import helm_render as HR
from PIL import Image, ImageDraw, ImageFont
d=open(sys.argv[1],'rb').read(); slots=[7,8,9,10,11,12,13,16,17,18,20,24,25,26]
def rot(yaw,pitch):
    a,p=np.radians(yaw),np.radians(pitch); Ry=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]); Rx=np.array([[1,0,0],[0,np.cos(p),-np.sin(p)],[0,np.sin(p),np.cos(p)]]); return Rx@Ry
def draw(parts,yaw,pitch,C,S,W=300):
    img=np.full((W,W,3),30.); zb=np.full((W,W),-1e9); L=np.array([-0.4,0.6,0.7]); L/=np.linalg.norm(L); R=rot(yaw,pitch)
    for P,T,col in parts:
        Q=(P-C)@R.T; sx=Q[:,0]*S+W/2; sy=-Q[:,1]*S+W/2; z=Q[:,2]
        for tri in T:
            n=np.cross(Q[tri[1]]-Q[tri[0]],Q[tri[2]]-Q[tri[0]]); nl=np.linalg.norm(n)
            if nl==0: continue
            sh=0.35+0.65*abs(n@L)/nl
            xs,ys=sx[tri],sy[tri]; x0,x1=int(max(0,xs.min())),int(min(W-1,xs.max())+1); y0,y1=int(max(0,ys.min())),int(min(W-1,ys.max())+1)
            if x1<=x0 or y1<=y0: continue
            A=np.array([[xs[1]-xs[0],xs[2]-xs[0]],[ys[1]-ys[0],ys[2]-ys[0]]])
            if abs(np.linalg.det(A))<1e-9: continue
            yy,xx=np.mgrid[y0:y1,x0:x1]; b=np.linalg.inv(A)@np.stack([xx.ravel()-xs[0],yy.ravel()-ys[0]]); l1,l2=b; l0=1-l1-l2
            ins=(l0>=-1e-3)&(l1>=-1e-3)&(l2>=-1e-3)
            if not ins.any(): continue
            px,py=xx.ravel()[ins],yy.ravel()[ins]; dz=l0[ins]*z[tri[0]]+l1[ins]*z[tri[1]]+l2[ins]*z[tri[2]]
            up=dz>zb[py,px]; zb[py[up],px[up]]=dz[up]; img[py[up],px[up]]=np.array(col)*sh
    return Image.fromarray(img.clip(0,255).astype(np.uint8))
shell=HR.nodes(d,('helmet_hi',))[0]; C=shell[1].mean(0)+[0,-2,3]; S=300*0.8/34
fnt=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
can=Image.new('RGB',(300*7,(300+20)*4),(10,10,10)); dr=ImageDraw.Draw(can)
for k,s in enumerate(slots):
    cg=HR.nodes(d,(f'cage_{s:02d}_grp',))[0]; parts=[(shell[1],shell[2],(205,205,210)),(cg[1],cg[2],(220,40,40))]
    r,c=divmod(k,7)
    for v,(y,p) in enumerate(((-90,3),(-30,8))):
        can.paste(draw(parts,y,p,C,S),(300*c,(r*2+v)*320+20)); 
    dr.text((300*c+6,r*640+2),f'slot {s}',fill=(255,220,90),font=fnt)
can.save(sys.argv[2]); print('ok')
