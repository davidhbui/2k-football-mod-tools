"""NM2 = NM1 with Stevenson's hair + mouthguard moved onto his OWN head (player_head_id_7807, roster bytes 8-9) instead of
head 7646 (NM1 set photo_id, which is only the portrait).  Roster: NM1 showcase with Stevenson's photo_id back to stock."""
import sys, os, json, shutil, datetime
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
E=os.path.expanduser
SRC=E('~/mnt/Downloads/2k8Textures/Gillette NM1 - clean road numbers + elbow tape roster'); OUT=E('~/mnt/Downloads/2k8Textures/Gillette NM2 - Stevenson hair on his own face')
sys.path[:0]=[E('~/mnt/2k-football-mod-tools'),SRC]
import mod_editor.apf_studio.save_roster_players as S, apf_roster_edit as R
from pathlib import Path
os.makedirs(OUT,exist_ok=True)
for f in os.listdir(SRC):
    if (f.endswith(('.pkg','.py','.png')) and 'head_7646' not in f) or f=='Roster_10_25.ROS': shutil.copy2(f'{SRC}/{f}',f'{OUT}/{f}')
pk=Path(E('~/w/gs160/stevenson_head_7807_hx2.pkg')); shutil.copy2(pk,f'{OUT}/{pk.name}'); ent=json.load(open(str(pk)+'.entry.json'))
plan=json.load(open(f'{SRC}/gillette_nm1_plan.json')); plan['packages']=[x for x in plan['packages'] if x['package']!='player_head_id_7646.iff']+[ent]
plan['title']='NM2'; plan['look_for']=plan['look_for'].replace('NM1: ','NM2: ',1).replace('Stevenson: own head (7646) with hair','Stevenson: his own head (7807) with hair')
json.dump(plan,open(f'{OUT}/gillette_nm2_plan.json','w'),indent=1)
src=Path(f'{SRC}/Roster_10_27_NM1_showcase.ROS').read_bytes(); stock=Path(E('~/mnt/Downloads/Roster_10_25.ROS')).read_bytes()
ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
team={F['jersey_number'].decode(src[ps+m.player_index*S.PLAYER_STRIDE:ps+(m.player_index+1)*S.PLAYER_STRIDE]):m.player_index for m in mem if m.team_index==32}
data=bytearray(src); o=ps+team[38]*S.PLAYER_STRIDE; rec=bytearray(data[o:o+S.PLAYER_STRIDE]); F['photo_id'].encode_into(rec,F['photo_id'].decode(stock[o:o+S.PLAYER_STRIDE])); data[o:o+S.PLAYER_STRIDE]=rec
assert (data[o+8]<<8|data[o+9])==7807 and F['photo_id'].decode(bytes(data[o:o+S.PLAYER_STRIDE]))==0
Path(f'{OUT}/Roster_10_27_NM2_showcase.ROS').write_bytes(bytes(data))
txt=open(f'{SRC}/READ ME.txt').read().split('Install:')[0]
txt=txt.replace('Gillette NM1 (= T7 + HX1 +)','Gillette NM2 (= T7 + HX + NM1 +)',1)
open(f'{OUT}/READ ME.txt','w').write(txt+'''NM2 fix (2026-10-27):
  A player's in-game HEAD is chosen by roster bytes 8-9 (a head id, not shown in the roster editor); photo_id is only
  the portrait.  NM1/HX1 changed Stevenson's photo_id to 7646, so his head never changed.  His head is player_head_id_7807
  (shared only with Dwight Stephenson on a legends team, who gets the locks too).  NM2 puts the hair locks + white
  mouthguard on 7807 - his own face - and puts his photo_id back to stock.
  Roster: Roster_10_27_NM2_showcase.ROS = NM1 roster (incl. elbow 12 on taped arms) with Stevenson's photo_id restored.

Install:
  cd ~/Downloads/2k8Textures/"Gillette NM2 - Stevenson hair on his own face"
  python3 apf_pkg_install.py --game ~/Downloads/"PC Handheld/NFL Games/test folder" \\
      --out ~/Downloads/"PC Handheld/NFL Games/test folder - Gillette NM2" --plan gillette_nm2_plan.json
''')
print('ok',len(os.listdir(OUT)))
