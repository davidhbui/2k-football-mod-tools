"""GS159 vs GS160 helmet renders from the shipped data: shell SCNE (global pkg), helmet_normal (helmet pkg),
helmet_00_occlusion (global pkg).  Lighting baked per view in UV space (Lambert + Blinn spec), z-buffered raster."""
import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
sys.path.append(os.path.expanduser('~/mnt/Downloads/2k8Textures'))
import uniform_numbers, pkg_read as PR, apf_inner, f7_paint as FP
from build_xbox_gallery import decode_base
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
GID=0xdb5e3e48
def tex(r,b,name):
    f=[x for x in r.files if x.name==name][0]
    md=apf_inner.parse_txtr_metadata(PR.part(r,b,name,'TXTR',0)); w,h,rgba=decode_base(apf_inner,md,PR.part(r,b,name,'TXTR',len(f.parts)-1))
    return np.asarray(Image.frombytes('RGBA',(w,h),rgba)).astype(np.float32)
def load(gpkg,hpkg,hid):
    r,b=PR.read_pkg(Path(gpkg).read_bytes(),GID); sc=PR.part(r,b,'helmet_00','SCNE',0); occ=tex(r,b,'helmet_00_occlusion')
    r2,b2=PR.read_pkg(Path(hpkg).read_bytes(),hid); nm=tex(r2,b2,'helmet_normal')
    return sc,occ,nm
def frame(sc):
    P,N,T,UV,t=FP.shell(sc,1); pos,nor=FP.raster_uv(P,N,UV,t,R=1024)
    ok=~np.isnan(pos[...,0]); Tt=np.nan_to_num(np.roll(pos,-1,1)-np.roll(pos,1,1))
    Nn=nor/(np.linalg.norm(nor,axis=-1,keepdims=True)+1e-9); Tt=Tt-(Tt*Nn).sum(-1,keepdims=True)*Nn; Tt/=np.linalg.norm(Tt,axis=-1,keepdims=True)+1e-9
    B=np.cross(Nn,Tt); return P,UV,t,ok,Nn,Tt,B
def rot(yaw,pitch):
    a,p=np.radians(yaw),np.radians(pitch)
    Ry=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]); Rx=np.array([[1,0,0],[0,np.cos(p),-np.sin(p)],[0,np.sin(p),np.cos(p)]])
    return Rx@Ry
def view(sc,occ,nm,F,yaw,pitch,C,S,W=460):
    P,UV,t,ok,Nn,Tt,B=F; R=rot(yaw,pitch)
    x=nm[...,0]/127.5-1; y=nm[...,1]/127.5-1; z=np.sqrt(np.clip(1-x*x-y*y,0.02,1))
    n=z[...,None]*Nn+x[...,None]*Tt+y[...,None]*B; n/=np.linalg.norm(n,axis=-1,keepdims=True)+1e-9
    nv=n@R.T                                           # view space (camera looks down -z, toward +z = viewer)
    L=np.array([-0.45,0.65,0.62]); L/=np.linalg.norm(L); V=np.array([0,0,1.]); H=(L+V)/np.linalg.norm(L+V)
    dif=np.clip(nv@L,0,1); spec=np.clip(nv@H,0,1)**60
    ao=occ[...,0]/255.
    col=(0.30+0.62*dif)*ao*232+spec*120*ao; col=np.where(ok,col,120)
    Q=(P-C)@R.T; sx=Q[:,0]*S+W/2; sy=-Q[:,1]*S+W/2; zz=Q[:,2]
    img=np.full((W,W),40.0); zb=np.full((W,W),-1e9)
    for tri in t:
        xs,ys=sx[tri],sy[tri]; x0,x1=int(max(0,xs.min())),int(min(W-1,xs.max())+1); y0,y1=int(max(0,ys.min())),int(min(W-1,ys.max())+1)
        if x1<=x0 or y1<=y0: continue
        A=np.array([[xs[1]-xs[0],xs[2]-xs[0]],[ys[1]-ys[0],ys[2]-ys[0]]])
        if abs(np.linalg.det(A))<1e-9: continue
        yy,xx=np.mgrid[y0:y1,x0:x1]; bb=np.linalg.inv(A)@np.stack([xx.ravel()-xs[0],yy.ravel()-ys[0]]); l1,l2=bb; l0=1-l1-l2
        ins=(l0>=-1e-3)&(l1>=-1e-3)&(l2>=-1e-3)
        if not ins.any(): continue
        px,py=xx.ravel()[ins],yy.ravel()[ins]; dz=l0[ins]*zz[tri[0]]+l1[ins]*zz[tri[1]]+l2[ins]*zz[tri[2]]
        uv=l0[ins,None]*UV[tri[0]]+l1[ins,None]*UV[tri[1]]+l2[ins,None]*UV[tri[2]]
        c=col[np.clip(uv[:,1]*1024,0,1023).astype(int),np.clip(uv[:,0]*1024,0,1023).astype(int)]
        up=dz>zb[py,px]; zb[py[up],px[up]]=dz[up]; img[py[up],px[up]]=c[up]
    return Image.fromarray(img.clip(0,255).astype(np.uint8)).convert('RGB')
VIEWS=[('side',90,0),('front 3/4',35,10),('back 3/4',145,10),('top-down (like your shot)',20,62)]
if __name__=='__main__':
    hid=int(sys.argv[5],16); builds=[('GS159',sys.argv[1],sys.argv[2]),('GS160',sys.argv[3],sys.argv[4])]
    data=[(n,)+load(g,h,hid) for n,g,h in builds]; Fs=[frame(d[1]) for d in data]
    C=Fs[1][0].mean(0); S=460*0.80/np.ptp(Fs[1][0][:,1])
    W=460; can=Image.new('RGB',(W*len(VIEWS),W*2+60),(20,20,20)); dr=ImageDraw.Draw(can)
    try: fnt=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',22)
    except Exception: fnt=None
    for j,(vn,yaw,pit) in enumerate(VIEWS): dr.text((W*j+10,8),vn,fill=(230,230,230),font=fnt)
    for i,(n,sc,occ,nm) in enumerate(data):
        for j,(vn,yaw,pit) in enumerate(VIEWS):
            im=view(sc,occ,nm,Fs[i],yaw,pit,C,S); can.paste(im,(W*j,40+W*i)); ImageDraw.Draw(can).text((W*j+10,40+W*i+8),n,fill=(255,210,80),font=fnt)
    can.save(sys.argv[6]); print('saved',sys.argv[6])
