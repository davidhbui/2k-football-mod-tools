"""quick_kit.py BASEKIT OUTDIR PKG... : preview-only kit folder = BASEKIT plan with these packages swapped in (symlinks)"""
import sys, os, json, glob
base, out, pkgs = sys.argv[1], sys.argv[2], sys.argv[3:]
os.makedirs(out, exist_ok=True)
plan = json.load(open(glob.glob(os.path.join(base, '*_plan.json'))[0]))
ents = [json.load(open(p + '.entry.json')) for p in pkgs]
names = {e['package'] for e in ents}
plan['packages'] = [x for x in plan['packages'] if x['package'] not in names]
for x in plan['packages']: x['package_file'] = os.path.join(base, x['package_file'])
for p, e in zip(pkgs, ents): e['package_file'] = os.path.abspath(p); plan['packages'].append(e)
json.dump(plan, open(os.path.join(out, 'preview_plan.json'), 'w'), indent=1); print('ok', out)
