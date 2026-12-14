"""T1 kit (long turf tape only; built from make_sl1_kit) = GS165 + a global.iff whose player / player_lo arm gear is re-seated (sleeves_sl1.py) + showcase roster."""
import sys, os, json, hashlib, shutil, datetime
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
E=os.path.expanduser
SRC=E('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos'); OUT=E('~/mnt/Downloads/2k8Textures/Gillette T6 - exact-copy tape (100 deg)')
sys.path[:0]=[E('~/w/apf/gillette'),E('~/w/apf/gillette/player_tools'),E('~/w/apf/tc/apf_stadium_toolchain/tools'),E('~/w/apf/tc/apf_stadium_toolchain'),E('~/mnt/2k-football-mod-tools'),SRC]
import pkg_read as PR
import mod_editor.apf_studio.save_roster_players as S, apf_roster_edit as R
from pathlib import Path
os.makedirs(OUT,exist_ok=True)
plan=json.load(open(f'{SRC}/gillette_gs165_plan.json'))
for f in os.listdir(SRC):
    if f.endswith('.pkg') and f!='gillette_sf15_global.pkg' or f in ('apf_pkg_install.py','apf_roster_edit.py','Roster_10_25.ROS'):
        shutil.copy2(f'{SRC}/{f}',f'{OUT}/{f}')
pkg=Path(E('~/w/gs160/t6_global.pkg')).read_bytes(); Path(f'{OUT}/gillette_t6_global.pkg').write_bytes(pkg)
it=[x for x in plan['packages'] if x['package']=='global.iff'][0]
r,b=PR.read_pkg(pkg,int(it['name_id'],16))
for p in it['parts']:
    nm,ty=p['inner'].rsplit('.',1); p['new_sha256']=hashlib.sha256(PR.part(r,b,nm,ty,p['part'])).hexdigest()
it.update(package_file='gillette_t6_global.pkg',new_entry_size=len(pkg),new_entry_sha256=hashlib.sha256(pkg).hexdigest())
plan['title']='T6'; plan['look_for']='T6: GS165 + sleeve 1/2/3 = short-sleeve undershirt (white/black/team) + wrist 8/9/10 = long turf tape (white/black/team) from the short-sleeve hem (~6 cm below the jersey sleeve) to the wrist, a 100 deg strip on the back of the arm, per arm; close-up model: tape and short sleeve are exact copies of the skin (no depth-fighting). Other arm gear stock.'
json.dump(plan,open(f'{OUT}/gillette_t6_plan.json','w'),indent=1)
# showcase roster (offense only, values <= 12; gloves untouched)
src=Path(f'{SRC}/Roster_10_25.ROS').read_bytes(); ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
pos={p.code:p.abbreviation for p in S.load_player_position_schema().positions}
team={F['jersey_number'].decode(src[ps+m.player_index*S.PLAYER_STRIDE:ps+(m.player_index+1)*S.PLAYER_STRIDE]):m.player_index for m in mem if m.team_index==32}
SHOW=[(38,dict(left_elbow=0,right_elbow=0,left_wrist=8,right_wrist=8)),(1,dict(sleeve=1,left_wrist=8,right_wrist=8)),(85,dict(left_wrist=8,right_wrist=9)),(13,dict(sleeve=1)),(76,dict(sleeve=3,right_wrist=10)),(75,dict(sleeve=2))]
data=bytearray(src); rost=memoryview(data)[R.PREFIX:R.PREFIX+R.ROST_LEN]; rows=[]
for j,v in SHOW:
    o=ps+team[j]*S.PLAYER_STRIDE; rec=bytearray(data[o:o+S.PLAYER_STRIDE])
    for k,x in v.items(): F[k].encode_into(rec,x)
    data[o:o+S.PLAYER_STRIDE]=rec
    rows.append(f"#{j:<3} {pos[F['position'].decode(rec)]:<3} {R._name(rost,o-R.PREFIX):<22} "+', '.join(f'{k.replace("_"," ")} {x}' for k,x in v.items()))
recs=sorted({(i-ps)//S.PLAYER_STRIDE for i in range(len(src)) if src[i]!=data[i]}); assert set(recs)<= {team[j] for j,_ in SHOW}
Path(f'{OUT}/Roster_10_26_T6_showcase.ROS').write_bytes(bytes(data)); print('\n'.join(rows))
open(f'{OUT}/READ ME.txt','w').write(f"""Gillette T6 - short-sleeve undershirts + exact-copy turf tape (built on GS165; replaces SL1-SL5, T1, SS1, SS2, T2-T5)

What changed: only global.iff (player + player_lo models), same vertex/triangle counts; only the stock long-sleeve
piece and the two forearm pieces are touched, every other byte is identical to GS165.
  sleeve 1 / 2 / 3   -> SHORT-sleeve undershirt (white / black / team), both arms: the stock sleeve, byte-identical, cut on a
                        clean ring ~6 cm below the jersey sleeve.  'Team' is the team's fixed colour (navy for the
                        Patriots home and away).
  wrist 8 / 9 / 10   -> TURF TAPE (white / black / team), per arm (left/right wrist): a ~100 deg strip down the back of
                        the arm from the short-sleeve hem to the wrist.
                        Close-up model: the tape is an EXACT copy of the arm skin there (the skin's own vertex bytes,
                        weights and triangles), like the stock long sleeve - so it bends exactly with the arm and the game
                        draws it over the skin without depth-fighting.  T4/T5 lifted it 0.5 mm, which flickered against
                        the skin in game; T5 also lifted the short sleeve 1 mm (same problem) - both are exact again.
                        Pieces at the same depth layer in draw order (skin, then shirt, then tape), so the tape starts
                        exactly where the short sleeve ends (shared edge, no overlap, no gap).
                        Edges follow the skin's triangles, so they are not ruler-straight.
                        Far model: smooth tape, 100 deg, from the short-sleeve hem down.
                        Replaces the stock white wrap (8) and forearm sleeves (9/10).  Set a taped arm's elbow to 0.
  elbow 12           -> stock little turf-tape patch.
  Everything else stock.

Showcase roster Roster_10_26_T6_showcase.ROS (Roster_10_25 + these offensive players; gloves untouched):
""" + '\n'.join(rows) + f"""

Install:
  cd ~/Downloads/2k8Textures/"{os.path.basename(OUT)}"
  python3 apf_pkg_install.py --game ~/Downloads/"PC Handheld/NFL Games/test folder" \\
      --out ~/Downloads/"PC Handheld/NFL Games/test folder - Gillette T6" --plan gillette_t6_plan.json
""")
print('kit ok', len(os.listdir(OUT)), 'files')
