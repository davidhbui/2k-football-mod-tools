"""Build the Seahawks packages from sea_art.py output:  sea_build.py ARTDIR OUTDIR MODKIT"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import tex_pkg as TP
ART, OUT, MOD = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
plan = json.load(open([os.path.join(MOD, f) for f in os.listdir(MOD) if f.endswith('_plan.json')][0]))
hel = [x for x in plan['packages'] if x['package'] == 'uniform_helmet_13.iff'][0]
im = lambda f, mode='RGBA': Image.open(os.path.join(ART, f)).convert(mode)
ents = []
for name, imgs, kw in (
    ('uniform_shoulder_11.iff', {'shoulder_color': im('shoulder_11.png')}, {}),
    ('uniform_pants_21.iff', {'pants_color': im('pants_21.png')}, {}),
    ('uniform_helmet_13.iff', {'helmet_color': im('helmet_13.png')}, {'src_pkg': os.path.join(MOD, hel['package_file']), 'src_name_id': hel['name_id']}),
    ('uniform_number_11.iff', {**{f'number_{d}_color': im(f'number_{d}_color.png') for d in range(10)},
                               **{f'number_{d}_normal': im(f'number_{d}_normal.png') for d in range(10)}}, {}),
):
    out = os.path.join(OUT, 'sea1_' + name.replace('.iff', '.pkg').replace('uniform_', ''))
    pkg, ent, e, raw = TP.build(name, imgs, out, **kw); ents.append(ent); print('built', name, len(pkg))
json.dump(ents, open(os.path.join(OUT, 'sea1_entries.json'), 'w'), indent=1)
