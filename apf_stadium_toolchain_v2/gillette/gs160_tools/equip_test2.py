"""Equipment test round 2: offense only.  Every other player keeps Roster_10_25's values.
A = elbows/wrists 1, 4, 12, 13, 15   B = sleeves 1-3."""
import sys, datetime, os, hashlib, json
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
E=os.path.expanduser; sys.path[:0]=[E('~/mnt/2k-football-mod-tools'),E('~/mnt/Downloads/2k8Textures/Gillette GS162 - no scorebug restyle')]
import mod_editor.apf_studio.save_roster_players as S, apf_roster_edit as R
from pathlib import Path
SRC=Path(E('~/mnt/Downloads/Roster_10_25.ROS')); OUTD=Path(E('~/mnt/Downloads/2k8Textures/Equipment ID test'))
src=SRC.read_bytes(); ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
pos={p.code:p.abbreviation for p in S.load_player_position_schema().positions}
team={F['jersey_number'].decode(src[ps+m.player_index*S.PLAYER_STRIDE:ps+(m.player_index+1)*S.PLAYER_STRIDE]):m.player_index for m in mem if m.team_index==32}
PLANS={'A':[(10,dict(left_elbow=1,right_wrist=1)),(85,dict(left_elbow=4,right_wrist=4)),(38,dict(left_elbow=12,right_wrist=12)),
            (44,dict(left_elbow=13)),(1,dict(left_elbow=15,right_wrist=15))],
       'B':[(13,dict(sleeve=1)),(66,dict(sleeve=2)),(76,dict(sleeve=3))]}
KEYS=('sleeve','left_elbow','right_elbow','left_wrist','right_wrist','left_glove','right_glove')
for tag,plan in PLANS.items():
    data=bytearray(src); rost=memoryview(data)[R.PREFIX:R.PREFIX+R.ROST_LEN]; rows=[]
    for j,v in plan:
        o=ps+team[j]*S.PLAYER_STRIDE; rec=bytearray(data[o:o+S.PLAYER_STRIDE]); vals=dict.fromkeys(KEYS,0); vals.update(v)
        for k,x in vals.items(): F[k].encode_into(rec,x)
        data[o:o+S.PLAYER_STRIDE]=rec
        rows.append(f"#{j:<3} {pos[F['position'].decode(rec)]:<3} {R._name(rost,o-R.PREFIX):<22} "+', '.join(f'{k.replace("_"," ")} {x}' for k,x in v.items())+'  (gloves off)')
    out=OUTD/f'Roster_10_26_equipment_test_{tag}.ROS'; out.write_bytes(bytes(data))
    d=[i for i in range(len(src)) if src[i]!=data[i]]; recs=sorted({(i-ps)//S.PLAYER_STRIDE for i in d})
    assert all(r in [team[j] for j,_ in plan] for r in recs)
    open(OUTD/f'LEGEND_{tag}.txt','w').write('\n'.join(rows)+'\n'); print(tag,len(d),'bytes in',len(recs),'players'); print('\n'.join(rows))
