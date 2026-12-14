import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
import pkg_read as PR, shoulder_reshape as SR, sleeves_sl1 as SL
from pathlib import Path
from PIL import Image
r0,b0=PR.read_pkg(Path(os.path.expanduser('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos/gillette_sf15_global.pkg')).read_bytes(),0xdb5e3e48)
pkg=sys.argv[1] if len(sys.argv)>1 else '~/w/gs160/sl1_global.pkg'
r,b=PR.read_pkg(Path(os.path.expanduser(pkg)).read_bytes(),0xdb5e3e48)
DT,DA=0.25,np.radians(3)
for part in ('player','player_lo'):
  d0=PR.part(r0,b0,'player','SCNE',0); arms=SL.arms_from_hi(d0)
  d=PR.part(r,b,part,'SCNE',0); n,m,s0,C,S,P,dr,idx=SR._mesh(d)
  ro=SL.roles(*SR._mesh(PR.part(r0,b0,part,'SCNE',0))[5:7])
  for side,arm in arms.items():
    arm.set_skin(P,SL._tris(dr,idx,ro[side]['skin'][0],len(P)))
    nt=int(arm.L/DT)+2; na=int(2*np.pi/DA)+1
    for role in ('sleeve_a','sleeve_b'):
      k=ro[side][role]; T=SL._tris(dr,idx,k,len(P))
      t,th,rho=arm.coords(P)
      g=np.full((nt,na),-1.0)
      for tri in T:
        tt=t[tri]; aa=th[tri].copy(); aa[1:]=aa[0]+(aa[1:]-aa[0]+np.pi)%(2*np.pi)-np.pi; rr=rho[tri]
        i0,i1=int(tt.min()/DT),int(tt.max()/DT)+1; j0,j1=int(np.floor(aa.min()/DA)),int(np.ceil(aa.max()/DA))
        I,J=np.mgrid[i0:i1+1,j0:j1+1]; x=I*DT; y=J*DA
        M=np.array([[tt[1]-tt[0],tt[2]-tt[0]],[aa[1]-aa[0],aa[2]-aa[0]]])
        if abs(np.linalg.det(M))<1e-9: continue
        uv=np.linalg.solve(M,np.stack([x.ravel()-tt[0],y.ravel()-aa[0]]))
        ok=(uv[0]>=-1e-3)&(uv[1]>=-1e-3)&(uv.sum(0)<=1+1e-3)
        if not ok.any(): continue
        rv=rr[0]+uv[0]*(rr[1]-rr[0])+uv[1]*(rr[2]-rr[0])
        ii=np.clip(I.ravel()[ok],0,nt-1); jj=((J.ravel()[ok]*DA+np.pi)/DA).astype(int)%na
        np.maximum.at(g,(ii,jj),rv[ok])
      # skin radius on same grid
      ts=np.arange(nt)*DT; it=np.clip((ts/arm.dt).astype(int),0,arm.R.shape[0]-1)
      ang=np.arange(na)*DA-np.pi; ia=((ang+np.pi)/arm.dth).astype(int)%arm.R.shape[1]
      Tsk=SL._tris(dr,idx,ro[side]['skin'][0],len(P)); wq=np.random.default_rng(0).dirichlet((1,1,1),40)
      Qs=np.einsum('sk,tkd->tsd',wq,P[Tsk]).reshape(-1,3); qt,qa,qr=arm.coords(Qs)
      Rs=np.zeros((nt,na)); np.maximum.at(Rs,(np.clip((qt/DT).astype(int),0,nt-1),((qa+np.pi)/DA).astype(int)%na),qr)
      tv=t[dr[k][5]:dr[k][5]+dr[k][6]]; lo,hi=int(tv.min()/DT)+2,int(tv.max()/DT)-2
      sub=g[lo:hi]; rs=Rs[lo:hi]
      import scipy.ndimage as nd
      sub=np.where(sub<0, np.maximum(np.roll(sub,1,1),np.roll(sub,-1,1)), sub)
      hole=(sub<0); poke=(sub>=0)&(sub<rs)&(rs>0)
      nring=len(np.unique(np.round(t[dr[k][5]:dr[k][5]+dr[k][6]],0)))
      print(f'{part} rings~{nring} side{side} {role:10s} t[{lo*DT:.1f},{hi*DT:.1f}] uncovered {hole.mean():.1%} skin-poke {poke.mean():.1%}')
      if False:
        hh=np.argwhere(poke); print('  holes t',np.unique((hh[:,0]*DT+lo*DT).round(0)),'th',np.unique((hh[:,1]*3-180)//20*20))
      if part=='player' and side==-1 and role=='sleeve_b':
        img=np.zeros(sub.shape+(3,),np.uint8); img[...]=80; img[hole]=(255,0,0); img[poke]=(255,200,0)
        Image.fromarray(img).resize((na*3,sub.shape[0]*3),0).save(os.path.expanduser('~/w/gs160/checks_hole.png'))
