import sys, os, datetime
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
E=os.path.expanduser; sys.path[:0]=[E('~/mnt/2k-football-mod-tools'),E('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos')]
import apf_pkg_build as B
import mod_editor.apf_studio.save_roster_players as S
from pathlib import Path
IDX=Path(E('~/mnt/Downloads/PC Handheld/NFL Games/test folder/0A'))
src=Path(E('~/mnt/Downloads/Roster_10_25.ROS')).read_bytes(); ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
used={}
for m in mem:
    o=ps+m.player_index*S.PLAYER_STRIDE; pid=F['photo_id'].decode(src[o:o+S.PLAYER_STRIDE]); used.setdefault(pid,0); used[pid]+=1
ids=sorted(k for k in used if k)
print('roster photo ids: n',len(ids),'range',ids[0],ids[-1])
import apf_outer
arc=apf_outer.parse_archive(IDX); have={e.name_id for e in arc.entries}
exist=[n for n in range(0, 20000) if B.name_id(f'player_head_id_{n}.iff') in have]
free=[x for x in exist if x not in used]
print('head packages found',len(exist),'range',exist[0] if exist else None,exist[-1] if exist else None,'| unused by any rostered player:',len(free))
print('free:',free[:200])
import json; json.dump({'exist':exist,'free':free,'used':{str(k):v for k,v in used.items()}},open(E('~/w/gs160/heads_free.json'),'w'))
