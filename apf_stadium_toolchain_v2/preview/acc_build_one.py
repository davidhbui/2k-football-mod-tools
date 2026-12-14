"""acc_build_one.py PACKAGE INNER PNG OUTPKG [SRC_PKG NAME_ID]"""
import sys, os, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import tex_pkg as TP
name, inner, png, out = sys.argv[1:5]; kw = {}
if len(sys.argv) > 6: kw = {'src_pkg': sys.argv[5], 'src_name_id': sys.argv[6]}
t = time.time(); pkg, ent, e, raw = TP.build(name, {inner: Image.open(png).convert('RGBA')}, out, **kw)
print('built', name, len(pkg), round(time.time() - t), 's', flush=True)
