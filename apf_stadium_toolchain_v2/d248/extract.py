import sys,struct,json,numpy as np,pickle
sys.path.insert(0,'/home/claude/tc/apf_stadium_toolchain/tools')
import apf_scene
from apf_scne_mesh_writer import expand_strip, DRAW_SIZE
S='/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/outer_0248/'
d=open(S+'stadium.SCNE.part0.bin','rb').read()
sc=apf_scene.parse_scene_system_part(d,outer_index=0,inner_index=0,capture_geometry=True)
out=[]
for i,n in enumerate(sc['nodes']):
    ms=n.get('meshes') or []
    if not ms: out.append(dict(i=i,name=n['name'],V=0)); continue
    m=ms[0]
    P=np.array(m['_geometry']['positions'])
    idx=np.array(struct.unpack_from(f">{n['index_count']}H",d,n['index_offset'])) if n['index_count'] else np.zeros(0,int)
    draws=[]
    for k in range(n['draw_record_count']):
        w=struct.unpack_from(">12I",d,n['draw_record_offset']+k*DRAW_SIZE)
        t=np.array(expand_strip(list(idx[w[1]:w[1]+w[2]])),int).reshape(-1,3) if w[2] else np.zeros((0,3),int)
        draws.append((w[8],t))
    out.append(dict(i=i,name=n['name'],V=len(P),P=P,draws=draws,decl=[x['indexed_semantic'] for x in n['vertex_declarations']]))
    lo,hi=P.min(0),P.max(0)
    print(i,n['name'],len(P),'mats',sorted({m for m,_ in draws}),'tris',sum(len(t) for _,t in draws),'bbox',np.round(lo/100).astype(int),np.round(hi/100).astype(int))
pickle.dump(out,open('nodes248.pkl','wb'))
print('portme',sc['portme'][:3], 'keys', list(sc.keys())[:20])
