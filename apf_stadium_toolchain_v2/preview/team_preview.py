#!/usr/bin/env python3
"""Preview a team without the console/handheld:
    python3 team_preview.py KIT.json [--mod MODKIT_FOLDER] [--number 38] [--out FOLDER]
writes <Team>_uniform.png (flat home/away sheet) and <Team>_3d.html (rotatable player: home/away, equipment toggles,
elbow-bend slider; open it in a browser).  --mod uses a Gillette-style kit's packages (body mesh, textures) where it
replaces them; otherwise stock game files are used.  KIT.json comes from teamkit/apf_team_kit.py capture."""
import argparse, os, sys, subprocess, json
HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('kit'); ap.add_argument('--mod'); ap.add_argument('--number', default='38'); ap.add_argument('--out')
a = ap.parse_args()
team = json.load(open(a.kit))['team']; out = a.out or os.path.dirname(os.path.abspath(a.kit)); os.makedirs(out, exist_ok=True)
mod = ['--pkgdir', a.mod] if a.mod else []
subprocess.run([sys.executable, os.path.join(HERE, 'uniform_sheet.py'), a.kit, os.path.join(out, f'{team}_uniform.png'), '--number', a.number] + mod, check=True)
subprocess.run([sys.executable, os.path.join(HERE, 'viewer_export.py'), '--kit', a.kit, '--out', os.path.join(out, f'{team}_3d.html')] + mod, check=True)
