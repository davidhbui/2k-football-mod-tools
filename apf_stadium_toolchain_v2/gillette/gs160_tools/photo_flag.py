import sys,os,datetime,json
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
E=os.path.expanduser; sys.path[:0]=[E('~/mnt/2k-football-mod-tools'),E('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos')]
import numpy as np, mod_editor.apf_studio.save_roster_players as S
from pathlib import Path
src=Path(E('~/mnt/Downloads/Roster_10_25.ROS')).read_bytes(); ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
have=set(json.load(open(E('~/w/gs160/heads_free.json')))['exist'])
recs=[];lab=[]
for m in mem:
    o=ps+m.player_index*S.PLAYER_STRIDE; rec=src[o:o+S.PLAYER_STRIDE]; pid=F['photo_id'].decode(rec)
    recs.append(np.unpackbits(np.frombuffer(rec,np.uint8))); lab.append(1 if pid in have else (0 if pid==0 else 2))
recs=np.array(recs); lab=np.array(lab); print('players: own-head',(lab==1).sum(),'photo 0',(lab==0).sum(),'photo id without head pkg',(lab==2).sum())
a=recs[lab==1]; b=recs[lab==0]
for bit in range(recs.shape[1]):
    pa=a[:,bit].mean(); pb=b[:,bit].mean()
    if abs(pa-pb)>0.85: print('byte',bit//8,'bit',7-bit%8,'own-head mean',round(pa,2),'generic mean',round(pb,2),'| photo-id-no-pkg mean',round(recs[lab==2][:,bit].mean(),2) if (lab==2).any() else '-')
# which field covers byte
