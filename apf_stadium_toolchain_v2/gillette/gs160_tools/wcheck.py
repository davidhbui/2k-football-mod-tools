import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
import pkg_read as PR, shoulder_reshape as SR, sleeves_sl1 as SL
from pathlib import Path
r0,b0=PR.read_pkg(Path(os.path.expanduser('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos/gillette_sf15_global.pkg')).read_bytes(),0xdb5e3e48)
for pk in sys.argv[1:]:
  r,b=PR.read_pkg(Path(os.path.expanduser(pk)).read_bytes(),0xdb5e3e48)
  for nm in ('player','player_lo'):
    ro=SL.roles(*SR._mesh(PR.part(r0,b0,nm,'SCNE',0))[5:7])
    d=PR.part(r,b,nm,'SCNE',0); n,m,s0,C,S,P,dr,idx=SR._mesh(d); V=m['vertex_count']; s1=m['streams'][1]
    st=np.frombuffer(d[s1['start']:s1['start']+V*24],np.uint8).reshape(V,24)
    top=lambda q: st[q,16+np.argmax(st[q,20:24],axis=1) if False else 16]
    res=[]
    for sg,rr in ro.items():
      sk=np.arange(dr[rr['skin'][0]][5],dr[rr['skin'][0]][5]+dr[rr['skin'][0]][6])
      for role in ('undershirt','sleeve_a','sleeve_b'):
        vs=np.arange(dr[rr[role]][5],dr[rr[role]][5]+dr[rr[role]][6])
        nr=sk[np.argmin(np.linalg.norm(P[vs][:,None]-P[sk][None],axis=2),axis=1)]
        dom=lambda q: st[q,16:20][np.arange(len(q)),np.argmax(st[q,20:24],axis=1)]
        res.append(f'{sg:+d} {role} {np.mean(dom(vs)==dom(nr)):.0%}')
    print(os.path.basename(pk),nm,' | '.join(res))
