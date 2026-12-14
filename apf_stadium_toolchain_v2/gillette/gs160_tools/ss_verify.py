import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
import pkg_read as PR, shoulder_reshape as SR, sleeves_sl1 as SL
from pathlib import Path
from collections import Counter
from scipy.spatial import cKDTree
r0,b0=PR.read_pkg(Path(os.path.expanduser('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos/gillette_sf15_global.pkg')).read_bytes(),0xdb5e3e48)
r,b=PR.read_pkg(Path(os.path.expanduser(sys.argv[1])).read_bytes(),0xdb5e3e48)
arms=SL.arms_from_hi(PR.part(r0,b0,'player','SCNE',0))
for nm in ('player','player_lo'):
  d0=PR.part(r0,b0,nm,'SCNE',0); d=PR.part(r,b,nm,'SCNE',0); n,m,s0,C,S,P0,dr,idx=SR._mesh(d0); P=SR._mesh(d)[5]; ro=SL.roles(P0,dr); V=m['vertex_count']
  A0=np.frombuffer(d0[s0['start']:s0['start']+V*8],np.uint8).reshape(V,8); A1=np.frombuffer(d[s0['start']:s0['start']+V*8],np.uint8).reshape(V,8)
  s1=m['streams'][1]; B0=np.frombuffer(d0[s1['start']:s1['start']+V*24],np.uint8).reshape(V,24); B1=np.frombuffer(d[s1['start']:s1['start']+V*24],np.uint8).reshape(V,24)
  ch=np.where((A0!=A1).any(1)|(B0!=B1).any(1))[0]; allowed=np.concatenate([np.arange(dr[ro[s]['undershirt']][5],dr[ro[s]['undershirt']][5]+dr[ro[s]['undershirt']][6]) for s in (1,-1)])
  print(nm,'changed verts',len(ch),'all in the sleeve draws:',bool(np.isin(ch,allowed).all()),'| bytes outside vertex streams identical:',d0[:s0['start']]==d[:s0['start']] and d0[s1['start']+V*24:]==d[s1['start']+V*24:])
  for sg in (1,-1):
    a=arms[sg]; k=ro[sg]['undershirt']; T=SL._tris(dr,idx,k,V); moved=np.linalg.norm(P-P0,axis=1)>1e-3
    kept=T[~moved[T].any(1)]; cap=T[moved[T].any(1)]
    ar=np.linalg.norm(np.cross(P[cap[:,1]]-P[cap[:,0]],P[cap[:,2]]-P[cap[:,0]]),axis=1)/2; capv=cap[ar>1e-4]
    ids=np.unique(T); kd=cKDTree(P0[ids]); twin={i:[ids[j] for j in kd.query_ball_point(P0[i],1e-3) if ids[j]!=i] for i in ids}
    key=lambda i: min([i]+twin[i])
    e=Counter(tuple(sorted((key(x[0]),key(x[1])))) for t3 in kept for x in ((t3[0],t3[1]),(t3[1],t3[2]),(t3[2],t3[0])))
    bv=np.unique(np.array([x for x,c in e.items() if c==1]).ravel()); tb,thb,_=a.coords(P0[bv]); hem=tb>11.5
    a.set_skin(P0,SL._tris(dr,idx,ro[sg]['skin'][0],V))
    w=np.random.default_rng(0).dirichlet((1,1,1),30); Q=np.einsum('sk,tkd->tsd',w,P[capv]).reshape(-1,3); t,th,rho=a.coords(Q)
    Rs=np.array([a.R[min(int(x/a.dt),a.R.shape[0]-1), int((y+np.pi)/a.dth)%a.R.shape[1]] for x,y in zip(t,th)])
    o=np.argsort(thb[hem])
    print(f'  side {sg:+d}: hem {hem.sum()} verts, t {tb[hem].min():.1f}-{tb[hem].max():.1f} (jersey hem {a.t_hem:.1f}) | cap tris {len(capv)}, inside the arm {np.mean(rho<Rs-0.02):.0%} | hem around the arm:',' '.join(f'{np.degrees(x):.0f}:{y:.1f}' for x,y in zip(thb[hem][o],tb[hem][o])))
