#!/usr/bin/env python3
"""Add the HM helmet package (global.iff with the reshaped helmet_00) to a kit, as a second plan that installs
everything in the kit's main plan PLUS the helmet."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apf_pkg_build as B, helmet_warp as HW

def main(game, kit, tag, hm='hm1'):
    game, kit = Path(game), Path(kit)
    src = B.extract_part(game, 'global.iff', 'helmet_00', 'SCNE', 0)
    new, rep, allowed = HW.apply(src)
    nd, no = HW.verify(src, new, allowed)
    assert no == 0, no
    swaps = {('helmet_00', 'SCNE', 0): new}
    pkg, prep = B.build_package(game, 'global.iff', swaps)
    B.verify_package(pkg, game, 'global.iff', swaps)
    fn = f'helmet_{hm}_global.pkg'
    (kit / fn).write_bytes(pkg)
    prep.update({'package_file': fn, 'tod': 'helmet', 'helmet_report': {k: rep[k] for k in ('helmet_hi', 'helmet_lo')}})
    base = json.loads((kit / f'gillette_{tag}_plan.json').read_text())
    plan = dict(base)
    plan['title'] = base['title'] + f' + modern helmet {hm.upper()}'
    plan['packages'] = base['packages'] + [prep]
    plan['look_for'] = base['look_for'] + (f' HELMET {hm.upper()}: every team\'s helmet reshaped toward a modern shell -- about 6% bigger, '
        'longer front-to-back, taller crown with a slight centre ridge, flared lower back, longer jaw flaps; facemasks '
        'and decals move with it. Check the facemask joins, the logo, and close-ups for gaps or the head poking through.')
    (kit / f'gillette_{tag}_with_helmet_{hm}_plan.json').write_text(json.dumps(plan, indent=1))
    print(fn, len(pkg), 'changed bytes', nd)

if __name__ == '__main__':
    main(*sys.argv[1:])
