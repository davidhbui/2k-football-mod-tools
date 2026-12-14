"""T1 kit (long turf tape only; built from make_sl1_kit) = GS165 + a global.iff whose player / player_lo arm gear is re-seated (sleeves_sl1.py) + showcase roster."""
import sys, os, json, hashlib, shutil, datetime
if not hasattr(datetime,'UTC'): datetime.UTC=datetime.timezone.utc
E=os.path.expanduser
SRC=E('~/mnt/Downloads/2k8Textures/Gillette GS165 - board ads from real logos'); OUT=E('~/mnt/Downloads/2k8Textures/Gillette SS2 - clean short sleeves')
sys.path[:0]=[E('~/w/apf/gillette'),E('~/w/apf/gillette/player_tools'),E('~/w/apf/tc/apf_stadium_toolchain/tools'),E('~/w/apf/tc/apf_stadium_toolchain'),E('~/mnt/2k-football-mod-tools'),SRC]
import pkg_read as PR
import mod_editor.apf_studio.save_roster_players as S, apf_roster_edit as R
from pathlib import Path
os.makedirs(OUT,exist_ok=True)
plan=json.load(open(f'{SRC}/gillette_gs165_plan.json'))
for f in os.listdir(SRC):
    if f.endswith('.pkg') and f!='gillette_sf15_global.pkg' or f in ('apf_pkg_install.py','apf_roster_edit.py','Roster_10_25.ROS'):
        shutil.copy2(f'{SRC}/{f}',f'{OUT}/{f}')
pkg=Path(E('~/w/gs160/ss2_global.pkg')).read_bytes(); Path(f'{OUT}/gillette_ss2_global.pkg').write_bytes(pkg)
it=[x for x in plan['packages'] if x['package']=='global.iff'][0]
r,b=PR.read_pkg(pkg,int(it['name_id'],16))
for p in it['parts']:
    nm,ty=p['inner'].rsplit('.',1); p['new_sha256']=hashlib.sha256(PR.part(r,b,nm,ty,p['part'])).hexdigest()
it.update(package_file='gillette_ss2_global.pkg',new_entry_size=len(pkg),new_entry_sha256=hashlib.sha256(pkg).hexdigest())
plan['title']='SS2'; plan['look_for']='SS2: GS165 + sleeve 1/2/3 = short-sleeve undershirt (white/black/team): the stock sleeve cut on a clean ring ~6 cm below the jersey sleeve. All other arm gear stock (elbow 12 tape back to stock).'
json.dump(plan,open(f'{OUT}/gillette_ss2_plan.json','w'),indent=1)
# showcase roster (offense only, values <= 12; gloves untouched)
src=Path(f'{SRC}/Roster_10_25.ROS').read_bytes(); ps,ts,mem=S._layout(src); F={f.field_id:f for f in S.FIELDS}
pos={p.code:p.abbreviation for p in S.load_player_position_schema().positions}
team={F['jersey_number'].decode(src[ps+m.player_index*S.PLAYER_STRIDE:ps+(m.player_index+1)*S.PLAYER_STRIDE]):m.player_index for m in mem if m.team_index==32}
SHOW=[(13,dict(sleeve=1)),(76,dict(sleeve=3)),(75,dict(sleeve=2)),(1,dict(sleeve=2,left_wrist=9,right_wrist=9))]
data=bytearray(src); rost=memoryview(data)[R.PREFIX:R.PREFIX+R.ROST_LEN]; rows=[]
for j,v in SHOW:
    o=ps+team[j]*S.PLAYER_STRIDE; rec=bytearray(data[o:o+S.PLAYER_STRIDE])
    for k,x in v.items(): F[k].encode_into(rec,x)
    data[o:o+S.PLAYER_STRIDE]=rec
    rows.append(f"#{j:<3} {pos[F['position'].decode(rec)]:<3} {R._name(rost,o-R.PREFIX):<22} "+', '.join(f'{k.replace("_"," ")} {x}' for k,x in v.items()))
recs=sorted({(i-ps)//S.PLAYER_STRIDE for i in range(len(src)) if src[i]!=data[i]}); assert set(recs)<= {team[j] for j,_ in SHOW}
Path(f'{OUT}/Roster_10_26_SS2_showcase.ROS').write_bytes(bytes(data)); print('\n'.join(rows))
open(f'{OUT}/READ ME.txt','w').write(f"""Gillette SS2 - clean short-sleeve undershirts (built on GS165; replaces SL1-SL5, T1, SS1)

What changed: only global.iff (player + player_lo models), same vertex/triangle counts; only the two stock long-sleeve
pieces are touched, every other vertex is byte-identical to GS165.
  sleeve 1 / 2 / 3 -> SHORT-sleeve undershirt (white / black / team), both arms.  The stock sleeve, untouched from the
                      shoulder down to one of its own rings ~6 cm below the jersey sleeve (cut heights chosen so the hem
                      is a clean, continuous ring).  The rest folds into a flat cap hidden inside the arm.
                      SS1 left flaps at the cuff and a notch on one side - both fixed.
  elbow 12         -> stock turf tape again (the long-tape patch is too low-poly to look right).
  Everything else stock.

Showcase roster Roster_10_26_SS2_showcase.ROS (Roster_10_25 + these offensive players; gloves untouched):
""" + '\n'.join(rows) + f"""

Install:
  cd ~/Downloads/2k8Textures/"{os.path.basename(OUT)}"
  python3 apf_pkg_install.py --game ~/Downloads/"PC Handheld/NFL Games/test folder" \\
      --out ~/Downloads/"PC Handheld/NFL Games/test folder - Gillette SS2" --plan gillette_ss2_plan.json
""")
print('kit ok', len(os.listdir(OUT)), 'files')
