"""NM1 kit = HX1 kit + rebuilt number mips + roster with elbow 12 on every taped arm."""
import sys, os, json, shutil, datetime
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
E=os.path.expanduser
SRC=E('~/mnt/Downloads/2k8Textures/Gillette HX1 - Stevenson hair + mouthguard'); OUT=E('~/mnt/Downloads/2k8Textures/Gillette NM1 - clean road numbers + elbow tape roster')
sys.path[:0]=[E('~/mnt/2k-football-mod-tools'),SRC]
import mod_editor.apf_studio.save_roster_players as S, apf_roster_edit as R
from pathlib import Path
os.makedirs(OUT,exist_ok=True)
for f in os.listdir(SRC):
    if (f.endswith(('.pkg','.py')) and f!='gillette_gs109_numbers_bold.pkg') or f=='Roster_10_25.ROS': shutil.copy2(f'{SRC}/{f}',f'{OUT}/{f}')
pk=Path(E('~/w/gs160/gillette_nm1_numbers.pkg')); shutil.copy2(pk,f'{OUT}/{pk.name}'); ent=json.load(open(str(pk)+'.entry.json'))
plan=json.load(open(f'{SRC}/gillette_hx1_plan.json')); plan['packages']=[ent if x['package']==ent['package'] else x for x in plan['packages']]
assert sum(x['package_file']==pk.name for x in plan['packages'])==1
plan['title']='NM1'; plan['look_for']=plan['look_for'].replace('HX1: ','NM1: ',1)+' + jersey numbers: clean distance mips (no speckle on white road jerseys).'
json.dump(plan,open(f'{OUT}/gillette_nm1_plan.json','w'),indent=1)
src=Path(f'{SRC}/Roster_10_27_HX1_showcase.ROS').read_bytes(); ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
team={F['jersey_number'].decode(src[ps+m.player_index*S.PLAYER_STRIDE:ps+(m.player_index+1)*S.PLAYER_STRIDE]):m.player_index for m in mem if m.team_index==32}
data=bytearray(src); rost=memoryview(data)[R.PREFIX:R.PREFIX+R.ROST_LEN]; rows=[]; touched=set()
for j in team:
    o=ps+team[j]*S.PLAYER_STRIDE; rec=bytearray(data[o:o+S.PLAYER_STRIDE]); ch={}
    for side in ('left','right'):
        if F[f'{side}_wrist'].decode(rec) in (8,9,10) and F[f'{side}_elbow'].decode(rec)!=12: F[f'{side}_elbow'].encode_into(rec,12); ch[f'{side} elbow']=12
    if ch:
        data[o:o+S.PLAYER_STRIDE]=rec; touched.add(team[j])
        rows.append(f"#{j:<3} {R._name(rost,o-R.PREFIX):<22} "+', '.join(f'{k} {v}' for k,v in ch.items())+'  (wrists: '+f"L {F['left_wrist'].decode(rec)}, R {F['right_wrist'].decode(rec)})")
assert {(i-ps)//S.PLAYER_STRIDE for i in range(len(src)) if src[i]!=data[i]}<=touched
Path(f'{OUT}/Roster_10_27_NM1_showcase.ROS').write_bytes(bytes(data)); print('\n'.join(rows))
txt=open(f'{SRC}/READ ME.txt').read().split('Install:')[0].replace('Gillette HX1 (= T7 +)','Gillette NM1 (= T7 + HX1 +)',1)
open(f'{OUT}/READ ME.txt','w').write(txt+'''NM1 additions (2026-10-27):
  Jersey numbers (uniform_number_04): the full-size number art is unchanged; every smaller (distance) level is rebuilt
  from pure colour regions - 256: as drawn; 128: no outer outline; 64 and smaller: plain bold digit.  The old averaged
  levels mixed 3-4 colours per compression block, which came out as red/white speckle and pink smears on the white
  road jerseys.
  Roster: Roster_10_27_NM1_showcase.ROS = the HX1 roster + elbow 12 (turf-tape patch) on every taped arm:
''' + '\n'.join('    '+r for r in rows) + '''

Install:
  cd ~/Downloads/2k8Textures/"Gillette NM1 - clean road numbers + elbow tape roster"
  python3 apf_pkg_install.py --game ~/Downloads/"PC Handheld/NFL Games/test folder" \\
      --out ~/Downloads/"PC Handheld/NFL Games/test folder - Gillette NM1" --plan gillette_nm1_plan.json
''')
print('ok',len(os.listdir(OUT)),'files')
