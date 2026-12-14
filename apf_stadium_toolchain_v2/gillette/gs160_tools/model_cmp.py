"""Sketchfab SpeedFlex (speedflex_model, GS15x) vs Madden SpeedFlex (madden_speedflex): both in helmet coords,
rendered side / front-3/4 / back / top with the same light; plus their radius maps' broad and detail differences."""
import sys, os, importlib, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools']
from PIL import Image, ImageDraw, ImageFont
def model(name):
    os.environ['HELMET_MODEL']=name
    import sf_model as SM; SM=importlib.reload(SM)
    P,T=SM._load(); X=SM.to_helmet(P,np.load(SM.MD/'fit.npy')); m=np.load(SM.MD/'maps.npz'); return SM,X,np.asarray(T),m['R']
def rot(yaw,pitch):
    a,p=np.radians(yaw),np.radians(pitch)
    Ry=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]); Rx=np.array([[1,0,0],[0,np.cos(p),-np.sin(p)],[0,np.sin(p),np.cos(p)]]); return Rx@Ry
def render(X,T,yaw,pitch,C,S,W=420):
    Q=(X-C)@rot(yaw,pitch).T; sx=Q[:,0]*S+W/2; sy=-Q[:,1]*S+W/2; z=Q[:,2]
    img=np.full((W,W),35.); zb=np.full((W,W),-1e9); L=np.array([-0.4,0.6,0.7]); L/=np.linalg.norm(L); H=(L+[0,0,1]); H/=np.linalg.norm(H)
    for tri in T:
        n=np.cross(Q[tri[1]]-Q[tri[0]],Q[tri[2]]-Q[tri[0]]); nl=np.linalg.norm(n)
        if nl==0: continue
        n/=nl
        if n[2]<0: n=-n
        c=(0.25+0.6*max(n@L,0))*230+120*max(n@H,0)**40
        xs,ys=sx[tri],sy[tri]; x0,x1=int(max(0,xs.min())),int(min(W-1,xs.max())+1); y0,y1=int(max(0,ys.min())),int(min(W-1,ys.max())+1)
        if x1<=x0 or y1<=y0: continue
        A=np.array([[xs[1]-xs[0],xs[2]-xs[0]],[ys[1]-ys[0],ys[2]-ys[0]]])
        if abs(np.linalg.det(A))<1e-9: continue
        yy,xx=np.mgrid[y0:y1,x0:x1]; b=np.linalg.inv(A)@np.stack([xx.ravel()-xs[0],yy.ravel()-ys[0]]); l1,l2=b; l0=1-l1-l2
        ins=(l0>=-1e-3)&(l1>=-1e-3)&(l2>=-1e-3)
        if not ins.any(): continue
        px,py=xx.ravel()[ins],yy.ravel()[ins]; dz=l0[ins]*z[tri[0]]+l1[ins]*z[tri[1]]+l2[ins]*z[tri[2]]
        up=dz>zb[py,px]; zb[py[up],px[up]]=dz[up]; img[py[up],px[up]]=c
    return Image.fromarray(img.clip(0,255).astype(np.uint8)).convert('RGB')
A=model('speedflex'); B=model('sfmadden')
SM=B[0]; HC=SM.HC
print('verts/tris  sketchfab',len(A[1]),len(A[2]),' madden',len(B[1]),len(B[2]))
print('bbox sketchfab',np.ptp(A[1],0).round(2),' madden',np.ptp(B[1],0).round(2))
Ra,Rb=A[3],B[3]; both=(Ra>0)&(Rb>0)
bA,bB=SM._ncsmooth(Ra,28),SM._ncsmooth(Rb,28); dA,dB=Ra-bA,Rb-bB
print('broad radius diff (madden - sketchfab) cm: mean %.2f  |mean| %.2f  p95 %.2f'%((bB-bA)[both].mean(),np.abs(bB-bA)[both].mean(),np.percentile(np.abs(bB-bA)[both],95)))
print('local relief std cm: sketchfab %.3f  madden %.3f   p99 |relief| sketchfab %.2f madden %.2f'%(dA[both].std(),dB[both].std(),np.percentile(np.abs(dA[both]),99),np.percentile(np.abs(dB[both]),99)))
print('relief correlation (do features line up?): %.2f'%np.corrcoef(dA[both],dB[both])[0,1])
C=HC; S=420*0.8/30.0; V=[('side',-90,0),('front 3/4',-35,8),('back',180,15),('top',0,80)]
can=Image.new('RGB',(420*4,420*2+60),(15,15,15)); dr=ImageDraw.Draw(can)
fnt=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
for i,(nm,M) in enumerate((('Sketchfab SpeedFlex (current GS155 model)',A),('Madden SpeedFlex shell',B))):
    dr.text((8,8+i*450),nm,fill=(255,220,90),font=fnt)
    for j,(vn,y,p) in enumerate(V): can.paste(render(M[1],M[2],y,p,C,S),(420*j,30+i*450))
can.save(os.path.expanduser('~/mnt/2k-football-mod-tools/apf_stadium_toolchain_v2/gillette/checks/SF_sketchfab_vs_madden.png'))
def norm(d): return (np.clip(d/1.0,-1,1)*110+128).astype(np.uint8)
im=np.concatenate([norm(np.where(Ra>0,dA,0)),np.full((10,Ra.shape[1]),255,np.uint8),norm(np.where(Rb>0,dB,0))],0)
Image.fromarray(im).save(os.path.expanduser('~/mnt/2k-football-mod-tools/apf_stadium_toolchain_v2/gillette/checks/SF_relief_maps.png'))
