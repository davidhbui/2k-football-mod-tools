"""Approximate in-game elbow bend: linear-blend skinning with the mesh's own weights; bones whose vertices sit mostly
below the elbow rotate BEND deg about the elbow hinge (forearm folds toward the front, elbow tip sticks out the back).
Optional BULK scales every arm vertex away from the centreline (bigger players).  Then: how much arm skin (elbow region,
back of arm) ends up OUTSIDE the tape surface."""
import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
import pkg_read as PR, shoulder_reshape as SR, sleeves_sl1 as SL, tape_t2 as T2
from pathlib import Path
from scipy.spatial import cKDTree
r0,b0=PR.read_pkg(Path(os.path.expanduser('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos/gillette_sf15_global.pkg')).read_bytes(),0xdb5e3e48)
r,b=PR.read_pkg(Path(os.path.expanduser(sys.argv[1])).read_bytes(),0xdb5e3e48)
role=sys.argv[2] if len(sys.argv)>2 else 'sleeve_a'
arms=SL.arms_from_hi(PR.part(r0,b0,'player','SCNE',0))
def rot(axis,ang):
    axis=axis/np.linalg.norm(axis); K=np.array([[0,-axis[2],axis[1]],[axis[2],0,-axis[0]],[-axis[1],axis[0],0]]); return np.eye(3)+np.sin(ang)*K+(1-np.cos(ang))*K@K
for nm in ('player','player_lo'):
  d0=PR.part(r0,b0,nm,'SCNE',0); d=PR.part(r,b,nm,'SCNE',0); n,m,s0,C,S,P0,dr,idx=SR._mesh(d0); P=SR._mesh(d)[5]; idx1=SR._mesh(d)[7]; V=m['vertex_count']; s1=m['streams'][1]
  st=np.frombuffer(d[s1['start']:s1['start']+V*24],np.uint8).reshape(V,24); BI=st[:,16:20].astype(int); BW=st[:,20:24].astype(float); BW/=BW.sum(1,keepdims=True)+1e-9
  ro=SL.roles(P0,dr); cen=T2._centres(d0,arms)
  for sg in (1,-1):
    a=arms[sg]; te=a.t_elbow; sk=np.arange(dr[ro[sg]['skin'][0]][5],dr[ro[sg]['skin'][0]][5]+dr[ro[sg]['skin'][0]][6])
    tp=np.arange(dr[ro[sg][role]][5],dr[ro[sg][role]][5]+dr[ro[sg][role]][6])
    # bone groups: mean arm position (t) of the skin vertices each bone dominates
    t_sk,_,_=a.coords(P[sk]); dom=BI[sk,np.argmax(BW[sk],1)]
    fore={bb for bb in set(dom.tolist()) if np.median(t_sk[dom==bb])>te+1.0}
    pe,ce=a.point(te,cen[sg],1.0); back=(pe-ce); axis=np.cross(a.axis_at(te),back)
    for bend in (0,60,100,130):
      for bulk in (1.0,1.15):
        R_=rot(axis,np.radians(bend))
        def pose(ids):
            X=P[ids].copy()
            if bulk!=1.0:
                t,th,rho=a.coords(X); X=np.array([a.point(t[i],th[i],rho[i]*bulk)[0] for i in range(len(ids))])
            Xr=(X-ce)@R_.T+ce
            f=np.array([sum(BW[i,j] for j in range(4) if BI[i,j] in fore) for i in ids])
            return X*(1-f[:,None])+Xr*f[:,None]
        Sk=pose(sk); Tp=pose(tp)
        Ttri=SL._tris(dr,idx1,ro[sg][role],V); loc={v:i for i,v in enumerate(tp)}; TT_=np.array([[loc[v] for v in tri] for tri in Ttri])
        # drop the squeezed tape's inside chords
        _,thp,_=a.coords(P[tp]); sp=np.abs(np.angle(np.exp(1j*(thp[TT_[:,[0,1,2]]]-thp[TT_[:,[1,2,0]]])))).max(1); TT_=TT_[sp<np.pi/2]
        A=Tp[TT_[:,0]];B=Tp[TT_[:,1]];Cc=Tp[TT_[:,2]]; Nf=np.cross(B-A,Cc-A); Nf/=np.linalg.norm(Nf,axis=1,keepdims=True)+1e-12
        cent=(A+B+Cc)/3; outw=cent-ce; Nf=np.where(((Nf*outw).sum(1)<0)[:,None],-Nf,Nf)
        # skin samples on the back of the arm near the elbow
        Tsk=SL._tris(dr,idx,ro[sg]['skin'][0],V); lk={v:i for i,v in enumerate(sk)}; Tsk=np.array([[lk[v] for v in tri] for tri in Tsk])
        w=np.random.default_rng(0).dirichlet((1,1,1),12); Q0=np.einsum('sk,tkd->tsd',w,P[sk][Tsk]).reshape(-1,3); Qp=np.einsum('sk,tkd->tsd',w,Sk[Tsk]).reshape(-1,3)
        tq,thq,_=a.coords(Q0); sel=(tq>te-5.5)&(tq<te+8)&(np.abs(np.angle(np.exp(1j*(thq-cen[sg]))))<np.radians(55))
        Qs=Qp[sel]; kd=cKDTree(cent); _,J=kd.query(Qs,k=12)
        poke=np.zeros(len(Qs),bool); depth=np.zeros(len(Qs))
        for qi,q in enumerate(Qs):
            best=None
            for ti in J[qi]:
                a_,b_,c_=A[ti],B[ti],Cc[ti]; ab,ac,ap=b_-a_,c_-a_,q-a_
                d1,d2=ab@ap,ac@ap; d3,d4=ab@(q-b_),ac@(q-b_); d5,d6=ab@(q-c_),ac@(q-c_)
                va=d3*d6-d5*d4; vb=d5*d2-d1*d6; vc=d1*d4-d3*d2; interior=False
                if d1<=0 and d2<=0: p=a_
                elif d3>=0 and d4<=d3: p=b_
                elif d6>=0 and d5<=d6: p=c_
                elif vc<=0 and d1>=0 and d3<=0: p=a_+d1/(d1-d3)*ab
                elif vb<=0 and d2>=0 and d6<=0: p=a_+d2/(d2-d6)*ac
                elif va<=0 and (d4-d3)>=0 and (d5-d6)>=0: p=b_+(d4-d3)/((d4-d3)+(d5-d6))*(c_-b_)
                else: dn=1/(va+vb+vc); p=a_+ab*vb*dn+ac*vc*dn; interior=True
                dd=np.linalg.norm(q-p)
                if best is None or dd<best[0]: best=(dd,ti,p,interior)
            dd,ti,p,interior=best
            # outside the tape at its closest point (interior or a shared edge; boundary handled by the footprint below)
            if (q-p)@Nf[ti]>1e-3 and dd<3.0 and (interior or dd<0.5): poke[qi]=True; depth[qi]=dd
        if bend==100 and bulk==1.0 and nm=='player' and sg==1 and poke.any(): tt_,th_,_=a.coords(Q0[sel][poke]); h=np.histogram2d(tt_-te,np.degrees(np.angle(np.exp(1j*(th_-cen[sg])))),bins=[np.arange(-6,9,2),np.arange(-60,61,20)])[0].astype(int); print('   bend100 pokes: rows = t-te bins',list(np.arange(-6,8,2)),' cols = deg from back -60..60 by 20\n',h)
        print(f'{nm} side {sg:+d} bend {bend:3d} bulk {bulk:.2f}: elbow-back skin outside the tape {poke.mean():5.1%}  max {depth.max():.2f} cm')
