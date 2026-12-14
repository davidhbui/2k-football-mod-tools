#!/bin/bash
# Full Cleveland-in-Landmark build: crowds -> stadium SCNE x3 -> ground shadows -> recipes + installer.
#   ./build_cleveland.sh NEW PREV "short description"     e.g.  ./build_cleveland.sh wm89 wm88 "taller roof"
# PREV's recipes (cleveland_PREV_{day,afternoon,night}.json) supply every extra part not rebuilt here
# (texture block, stadium_aovis, night radiance, StdS).  Output: $APF_OUT/NEW (default /mnt/user-data/outputs/NEW).
set -e
cd "$(dirname "$0")"
NEW=$1; PREV=$2; DESC=${3:-$1}
SCAN="${APF_SCAN:-/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan}"
export CLE_FIELD_X=0 CLE_INSIDE_ONLY=1 CLE_SHADE_KEY=$NEW CLE_CDAN_TEMPLATE="$SCAN/pkg_0472_day/crowdanchor.CDAN.part0.bin"
for t in day afternoon night; do
  CLE_CROWD_SHADE=$t CLE_CROWD_OUT=cleveland_crowd_${NEW}_$t.cdan.bin python3 cleveland_crowd.py | grep "^seats"
done
CLE_SHADE=day,afternoon,night python3 inplace.py --donor wm --tag $NEW --crowd cleveland_crowd_${NEW}_day.cdan.bin --desc "$DESC" | cut -c1-160
CLE_TAG=${NEW#wm} python3 ground_shadow.py
python3 package_wm.py $NEW $PREV "cleveland_crowd_${NEW}_{t}.cdan.bin" "$DESC" > /dev/null
python3 - "$NEW" "$DESC" <<'P'
import json, shutil, hashlib, os, sys
new, desc = sys.argv[1], sys.argv[2]
new_ = 'cleveland_' + new
o = os.path.join(os.environ.get('APF_OUT', '/mnt/user-data/outputs'), new)
for t in ('day', 'afternoon', 'night'):
    r = json.load(open(f'cleveland_{new}_{t}.json'))
    r['description'] = f'Cleveland {new} ({t}): {desc}'
    for x in r['extra_parts']:
        f = None
        if x['inner_name'] == 'ground_aovis':                       # WM89: night's floor too (scale fix)
            f = f'cleveland_ground_aovis_{new}_{t}.bin'
        elif x['inner_name'] == 'dry' and t != 'night':             # WM89: Cleveland's sun
            f = f'{new_}_{t}_dry.StdS.bin'
        if f:
            x['new_file'] = f; x['new_sha256'] = hashlib.sha256(open(f, 'rb').read()).hexdigest(); shutil.copy(f, o)
    json.dump(r, open(f'cleveland_{new}_{t}.json', 'w'), indent=1); shutil.copy(f'cleveland_{new}_{t}.json', o)
for f in sorted(os.listdir(o)):
    print(hashlib.md5(open(os.path.join(o, f), 'rb').read()).hexdigest(), f)
P
python3 verify_inplace.py cleveland_${NEW}_day.scne.bin 2>/dev/null | tail -2 || true
