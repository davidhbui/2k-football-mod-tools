import sys, os, json, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import tex_pkg as TP
ART, OUT = sys.argv[1:3]
im = lambda f: Image.open(os.path.join(ART, f)).convert('RGBA')
t = time.time()
imgs = {**{f'number_{d}_color': im(f'number_{d}_color.png') for d in range(10)}, **{f'number_{d}_normal': im(f'number_{d}_normal.png') for d in range(10)}}
pkg, ent, e, raw = TP.build('uniform_number_11.iff', imgs, os.path.join(OUT, 'sea1_number_11.pkg'))
print('built numbers', len(pkg), round(time.time() - t), 's', flush=True)
