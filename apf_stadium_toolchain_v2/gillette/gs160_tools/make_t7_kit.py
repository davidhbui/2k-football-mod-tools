"""T1 kit (long turf tape only; built from make_sl1_kit) = GS165 + a global.iff whose player / player_lo arm gear is re-seated (sleeves_sl1.py) + showcase roster."""
import sys, os, json, hashlib, shutil, datetime
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
E=os.path.expanduser
SRC=E('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos'); OUT=E('~/mnt/Downloads/2k8Textures/Gillette T7 - solid tape below the elbow')
sys.path[:0]=[E('~/w/apf/gillette'),E('~/w/apf/gillette/player_tools'),E('~/w/apf/tc/apf_stadium_toolchain/tools'),E('~/w/apf/tc/apf_stadium_toolchain'),E('~/mnt/2k-football-mod-tools'),SRC]
import pkg_read as PR
import mod_editor.apf_studio.save_roster_players as S, apf_roster_edit as R
from pathlib import Path
os.makedirs(OUT,exist_ok=True)
plan=json.load(open(f'{SRC}/gillette_gs165_plan.json'))
for f in os.listdir(SRC):
    if f.endswith('.pkg') and f!='gillette_sf15_global.pkg' or f in ('apf_pkg_install.py','apf_roster_edit.py','Roster_10_25.ROS'):
        shutil.copy2(f'{SRC}/{f}',f'{OUT}/{f}')
pkg=Path(E('~/w/gs160/t7_global.pkg')).read_bytes(); Path(f'{OUT}/gillette_t7_global.pkg').write_bytes(pkg)
it=[x for x in plan['packages'] if x['package']=='global.iff'][0]
r,b=PR.read_pkg(pkg,int(it['name_id'],16))
for p in it['parts']:
    nm,ty=p['inner'].rsplit('.',1); p['new_sha256']=hashlib.sha256(PR.part(r,b,nm,ty,p['part'])).hexdigest()
it.update(package_file='gillette_t7_global.pkg',new_entry_size=len(pkg),new_entry_sha256=hashlib.sha256(pkg).hexdigest())
plan['title']='T7'; plan['look_for']='T7: GS165 + sleeve 1/2/3 = short-sleeve undershirt (white/black/team) + wrist 8/9/10 = long turf tape (white/black/team) from ~5 cm below the elbow to the wrist, a 100 deg strip on the back of the arm, per arm; close-up model: tape and short sleeve are exact copies of the skin (no depth-fighting). Other arm gear stock.'
json.dump(plan,open(f'{OUT}/gillette_t7_plan.json','w'),indent=1)
# showcase roster (offense only, values <= 12; gloves untouched)
src=Path(f'{SRC}/Roster_10_25.ROS').read_bytes(); ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
pos={p.code:p.abbreviation for p in S.load_player_position_schema().positions}
team={F['jersey_number'].decode(src[ps+m.player_index*S.PLAYER_STRIDE:ps+(m.player_index+1)*S.PLAYER_STRIDE]):m.player_index for m in mem if m.team_index==32}
SHOW=[(38,dict(sleeve=1,left_elbow=0,right_elbow=0,left_wrist=8,right_wrist=8)),(1,dict(sleeve=1,left_wrist=8,right_wrist=8)),(85,dict(left_wrist=8,right_wrist=9)),(13,dict(sleeve=1)),(76,dict(sleeve=3,right_wrist=10)),(75,dict(sleeve=2))]
data=bytearray(src); rost=memoryview(data)[R.PREFIX:R.PREFIX+R.ROST_LEN]; rows=[]
for j,v in SHOW:
    o=ps+team[j]*S.PLAYER_STRIDE; rec=bytearray(data[o:o+S.PLAYER_STRIDE])
    for k,x in v.items(): F[k].encode_into(rec,x)
    data[o:o+S.PLAYER_STRIDE]=rec
    rows.append(f"#{j:<3} {pos[F['position'].decode(rec)]:<3} {R._name(rost,o-R.PREFIX):<22} "+', '.join(f'{k.replace("_"," ")} {x}' for k,x in v.items()))
recs=sorted({(i-ps)//S.PLAYER_STRIDE for i in range(len(src)) if src[i]!=data[i]}); assert set(recs)<= {team[j] for j,_ in SHOW}
Path(f'{OUT}/Roster_10_26_T7_showcase.ROS').write_bytes(bytes(data)); print('\n'.join(rows))
open(f'{OUT}/READ ME.txt','w').write(f"""Gillette T7 - short-sleeve undershirts + solid turf tape (built on GS165; replaces SL1-SL5, T1, SS1, SS2, T2-T6)

What changed: only global.iff (player + player_lo models), same vertex/triangle counts; only the stock long-sleeve
piece and the two forearm pieces are touched, every other byte is identical to GS165.
  sleeve 1 / 2 / 3   -> SHORT-sleeve undershirt (white / black / team), both arms: the stock sleeve, byte-identical, cut on a
                        clean ring ~6 cm below the jersey sleeve.  'Team' is the team's fixed colour.
  wrist 8 / 9 / 10   -> TURF TAPE (white / black / team), per arm: a ~100 deg strip down the back of the forearm, from
                        ~5 cm below the elbow to the wrist.  An exact copy of the arm skin there (bit-identical vertices,
                        weights and triangles), so it bends with the arm and draws cleanly over the skin.
                        WHY IT STOPS BELOW THE ELBOW: in game each piece only gets the bones it originally used.  The
                        forearm pieces never used the elbow/upper-arm bones, so in T6 every tape vertex weighted to those
                        bones was mis-placed and the skin showed through (exactly the broken patches around and above the
                        elbow).  T7 copies only skin whose bones the forearm piece has.  (The far model's skeleton has a
                        single upper-arm/forearm/hand bone that its pieces already use - why its tape always looked right.)
                        Edges follow the skin's triangles, so they are not ruler-straight.
                        Replaces the stock white wrap (8) and forearm sleeves (9/10).  Set a taped arm's elbow to 0.
  elbow 12           -> stock little turf-tape patch.
  Everything else stock.

Showcase roster Roster_10_26_T7_showcase.ROS (Roster_10_25 + these offensive players; gloves untouched):
""" + '\n'.join(rows) + f"""

Install:
  cd ~/Downloads/2k8Textures/"{os.path.basename(OUT)}"
  python3 apf_pkg_install.py --game ~/Downloads/"PC Handheld/NFL Games/test folder" \\
      --out ~/Downloads/"PC Handheld/NFL Games/test folder - Gillette T7" --plan gillette_t7_plan.json
""")
print('kit ok', len(os.listdir(OUT)), 'files')
