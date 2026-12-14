"""HX1 kit = T7 kit + Stevenson's own head (player_head_id_7646 with hair locks + mouthguard) + roster photo_id."""
import sys, os, json, shutil, datetime
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
E=os.path.expanduser
SRC=E('~/mnt/Downloads/2k8Textures/Gillette T7 - solid tape below the elbow'); OUT=E('~/mnt/Downloads/2k8Textures/Gillette HX1 - Stevenson hair + mouthguard')
sys.path[:0]=[E('~/mnt/2k-football-mod-tools'),SRC]
import mod_editor.apf_studio.save_roster_players as S, apf_roster_edit as R
from pathlib import Path
os.makedirs(OUT,exist_ok=True)
for f in os.listdir(SRC):
    if f.endswith(('.pkg','.py')) or f in ('Roster_10_25.ROS',): shutil.copy2(f'{SRC}/{f}',f'{OUT}/{f}')
pk=Path(E('~/w/gs160/stevenson_head_7646_hx1.pkg')); shutil.copy2(pk,f'{OUT}/{pk.name}')
ent=json.load(open(str(pk)+'.entry.json'))
plan=json.load(open(f'{SRC}/gillette_t7_plan.json')); plan['packages']=[x for x in plan['packages'] if x['package']!=ent['package']]+[ent]
plan['title']='HX1'; plan['look_for']=plan['look_for'].replace('T7: ','HX1: ',1)+' + Stevenson: own head (7646) with hair locks under the back of the helmet and a white mouthguard.'
json.dump(plan,open(f'{OUT}/gillette_hx1_plan.json','w'),indent=1)
src=Path(f'{SRC}/Roster_10_26_T7_showcase.ROS').read_bytes(); ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
team={F['jersey_number'].decode(src[ps+m.player_index*S.PLAYER_STRIDE:ps+(m.player_index+1)*S.PLAYER_STRIDE]):m.player_index for m in mem if m.team_index==32}
data=bytearray(src); o=ps+team[38]*S.PLAYER_STRIDE; rec=bytearray(data[o:o+S.PLAYER_STRIDE]); F['photo_id'].encode_into(rec,7646); data[o:o+S.PLAYER_STRIDE]=rec
assert F['photo_id'].decode(bytes(data[o:o+S.PLAYER_STRIDE]))==7646
diff=[i for i in range(len(src)) if src[i]!=data[i]]; assert all(o<=i<o+S.PLAYER_STRIDE for i in diff)
Path(f'{OUT}/Roster_10_27_HX1_showcase.ROS').write_bytes(bytes(data))
open(f'{OUT}/READ ME.txt','w').write(open(f'{SRC}/READ ME.txt').read().replace('Gillette T7','Gillette HX1 (= T7 +)',1).split('Showcase roster')[0]+'''
HX1 additions (2026-10-27):
  Stevenson (#38) gets his own head: player_head_id_7646 (a dark-skinned bearded head no rostered player used).
  Its hair cap - hidden under the helmet in game - is rebuilt into 7 short locks that hang from the back of the skull
  a few cm below the helmet's back rim, and a white mouthguard in front of the lips.  Same vertex/index counts; head
  bone only, so they move rigidly with the head.  The mouthguard colour is a small white patch painted into a corner of
  the head's face texture that only the hair cap used.  (Bareheaded, this head now has no hair cap - the game keeps
  helmets on in play.)
  Roster: Roster_10_27_HX1_showcase.ROS = the T7 showcase roster + Stevenson photo_id 7646 (he was 0 = generic head).

Install:
  cd ~/Downloads/2k8Textures/"Gillette HX1 - Stevenson hair + mouthguard"
  python3 apf_pkg_install.py --game ~/Downloads/"PC Handheld/NFL Games/test folder" \\
      --out ~/Downloads/"PC Handheld/NFL Games/test folder - Gillette HX1" --plan gillette_hx1_plan.json
''')
print('ok',len(os.listdir(OUT)),'files')
