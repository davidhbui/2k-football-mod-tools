"""package_wm.py NEW PREV CROWD 'installer description'  -> recipes + installer + outputs folder."""
import sys,json,hashlib,shutil,os
new,prev,crowd,desc=sys.argv[1:5]
H=lambda p: hashlib.sha256(open(p,'rb').read()).hexdigest()
for t in ('day','afternoon','night'):
    r=json.load(open(f'cleveland_{prev}_{t}.json')); n=json.load(open(f'cleveland_{new}_{t}.json'))
    for k in ('new_part_file','new_part_sha256','description','edits'): r[k]=n[k]
    for x in r['extra_parts']:
        if x['inner_name']=='crowdanchor':   # WM59: crowd may be per scene ('{t}' in the name)
            c=crowd.format(t=t); x['new_file']=c; x['new_sha256']=H(c)
    assert H(r['new_part_file'])==r['new_part_sha256']
    json.dump(r,open(f'cleveland_{new}_{t}.json','w'),indent=1)
o=os.path.join(os.environ.get('APF_OUT','/mnt/user-data/outputs'),new); os.makedirs(o,exist_ok=True)
# installer = the WM88 bat with the tag swapped; the echo line describing the build is replaced by desc
bat=open(os.environ.get('APF_BAT_TEMPLATE','templates/Install Cleveland in Landmark Coliseum (WM88).bat'),'rb').read()
import re as _re
bat=_re.sub(rb'\(WM88: [^\r\n]*\) inside', b'(@@DESC@@) inside', bat)
bat=bat.replace(b'wm88',new.encode()).replace(b'WM88',new.upper().encode())
bat=bat.replace(b'@@DESC@@',(new.upper()+': '+desc).encode())
open(f'{o}/Install Cleveland in Landmark Coliseum ({new.upper()}).bat','wb').write(bat)
for t in ('day','afternoon','night'):
    shutil.copy(f'cleveland_{new}_{t}.json',o); shutil.copy(f'cleveland_{new}_{t}.scne.bin',o)
for c in sorted({crowd.format(t=t) for t in ('day','afternoon','night')}): shutil.copy(c,o)
for f in sorted(os.listdir(o)): print(hashlib.md5(open(f'{o}/{f}','rb').read()).hexdigest(), f)
