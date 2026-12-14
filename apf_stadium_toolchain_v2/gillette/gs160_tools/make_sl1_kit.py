"""SL1 kit = GS165 + a global.iff whose player / player_lo arm gear is re-seated (sleeves_sl1.py) + showcase roster."""
import sys, os, json, hashlib, shutil, datetime
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
E=os.path.expanduser
SRC=E('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos'); OUT=E('~/mnt/Downloads/2k8Textures/Gillette SL5 - long turf tape')
sys.path[:0]=[E('~/w/apf/gillette'),E('~/w/apf/gillette/player_tools'),E('~/w/apf/tc/apf_stadium_toolchain/tools'),E('~/w/apf/tc/apf_stadium_toolchain'),E('~/mnt/2k-football-mod-tools'),SRC]
import pkg_read as PR
import mod_editor.apf_studio.save_roster_players as S, apf_roster_edit as R
from pathlib import Path
os.makedirs(OUT,exist_ok=True)
plan=json.load(open(f'{SRC}/gillette_gs165_plan.json'))
for f in os.listdir(SRC):
    if f.endswith('.pkg') and f!='gillette_sf15_global.pkg' or f in ('apf_pkg_install.py','apf_roster_edit.py','Roster_10_25.ROS'):
        shutil.copy2(f'{SRC}/{f}',f'{OUT}/{f}')
pkg=Path(E('~/w/gs160/sl1_global.pkg')).read_bytes(); Path(f'{OUT}/gillette_sl5_global.pkg').write_bytes(pkg)
it=[x for x in plan['packages'] if x['package']=='global.iff'][0]
r,b=PR.read_pkg(pkg,int(it['name_id'],16))
for p in it['parts']:
    nm,ty=p['inner'].rsplit('.',1); p['new_sha256']=hashlib.sha256(PR.part(r,b,nm,ty,p['part'])).hexdigest()
it.update(package_file='gillette_sl5_global.pkg',new_entry_size=len(pkg),new_entry_sha256=hashlib.sha256(pkg).hexdigest())
plan['title']='SL5'; plan['look_for']=('SL5: GS165 + modern arm gear. sleeve 1/2/3 = short-sleeve undershirt (white/black/team); '
  'wrist 8 = white forearm wrap on that arm; wrist 9/10 = full arm sleeve on that arm (black/team); elbow 12 = long turf tape, above the elbow to the wrist.')
json.dump(plan,open(f'{OUT}/gillette_sl5_plan.json','w'),indent=1)
# showcase roster (offense only, values <= 12; gloves untouched)
src=Path(f'{SRC}/Roster_10_25.ROS').read_bytes(); ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
pos={p.code:p.abbreviation for p in S.load_player_position_schema().positions}
team={F['jersey_number'].decode(src[ps+m.player_index*S.PLAYER_STRIDE:ps+(m.player_index+1)*S.PLAYER_STRIDE]):m.player_index for m in mem if m.team_index==32}
SHOW=[(13,dict(sleeve=1,right_wrist=8)),(76,dict(sleeve=3,left_wrist=10,right_wrist=10)),(66,dict(left_wrist=9,right_elbow=12)),
      (85,dict(left_elbow=12,right_elbow=12)),(75,dict(sleeve=2)),(1,dict(left_wrist=9,right_wrist=9,left_elbow=12,right_elbow=12))]
data=bytearray(src); rost=memoryview(data)[R.PREFIX:R.PREFIX+R.ROST_LEN]; rows=[]
for j,v in SHOW:
    o=ps+team[j]*S.PLAYER_STRIDE; rec=bytearray(data[o:o+S.PLAYER_STRIDE])
    for k,x in v.items(): F[k].encode_into(rec,x)
    data[o:o+S.PLAYER_STRIDE]=rec
    rows.append(f"#{j:<3} {pos[F['position'].decode(rec)]:<3} {R._name(rost,o-R.PREFIX):<22} "+', '.join(f'{k.replace("_"," ")} {x}' for k,x in v.items()))
recs=sorted({(i-ps)//S.PLAYER_STRIDE for i in range(len(src)) if src[i]!=data[i]}); assert set(recs)<= {team[j] for j,_ in SHOW}
Path(f'{OUT}/Roster_10_26_SL5_showcase.ROS').write_bytes(bytes(data)); print('\n'.join(rows))
open(f'{OUT}/READ ME.txt','w').write(f"""Gillette SL5 - modern arm gear (built on GS165; replaces SL1-SL4)

What changed: only global.iff (player + player_lo models). The arm-gear pieces were moved, same vertex/triangle counts:
  sleeve 1 / 2 / 3      -> short-sleeve undershirt (white / black / team), shows ~6 cm below the jersey sleeve, both arms
  elbow 12              -> LONG TURF TAPE, a full wrap from ~8 cm above the elbow down to the wrist, per arm, over any sleeve
                           (elbow 1-11 also use the long tube now - the old elbow pads are retired; avoid them)
  wrist 8               -> white forearm wrap, wrist to just below the elbow, on THAT arm only
  wrist 9 / 10          -> FULL arm sleeve (black / team) on THAT arm only - set left/right wrist separately
  wrist 2-7             -> unchanged from stock
All re-seated pieces now sit on the base game's own long-sleeve shell and use its skin weights (SL1 used bare-skin
weights, which tore open on bigger players; SL2 attached the tape and parts of the sleeves to the upper-arm bone
by mistake, so they hung straight instead of bending at the elbow; SL4 fits the sleeves and tape about 20% closer to the skin;
SL5 turns elbow 12 into long turf tape by squeezing the elbow tube's UVs into the part the game shows for value 12).
Stay within 0-12 for elbow/wrist; 13+ crashes. Equipment edits on defensive players have frozen the game before - keep tests on offense.

Showcase roster Roster_10_26_SL5_showcase.ROS (Roster_10_25 + these offensive players; gloves untouched):
""" + '\n'.join(rows) + f"""

Install:
  cd ~/Downloads/2k8Textures/"{os.path.basename(OUT)}"
  python3 apf_pkg_install.py --game ~/Downloads/"PC Handheld/NFL Games/test folder" \\
      --out ~/Downloads/"PC Handheld/NFL Games/test folder - Gillette SL5" --plan gillette_sl5_plan.json
""")
print('kit ok', len(os.listdir(OUT)), 'files')
