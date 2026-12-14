"""Build global.iff.  argv: out.pkg  [repro]  -- 'repro' = pre-SF14 settings (DETAIL_GAIN 1.0) to check against GS159."""
import sys, os, time, hashlib
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
from pathlib import Path
assert os.environ.get('HELMET_MODEL')=='f7pro'
import sf_model as SM
if len(sys.argv)>2 and sys.argv[2]=='repro': SM.DETAIL_GAIN=1.0
import jersey_number_uv as J
J.HELMET_F7_OCC=os.environ['F7FEAT']
print('DETAIL_GAIN',SM.DETAIL_GAIN,'occ',J.HELMET_F7_OCC,flush=True)
t=time.time(); pkg,r=J.build(Path.home()/'mnt/Downloads/PC Handheld/NFL Games/test folder/0A')
Path(sys.argv[1]).write_bytes(pkg); print(len(pkg), r.get('changed_blocks'), r['uv'].get('helmet_00'), round(time.time()-t), 's sha', hashlib.sha256(pkg).hexdigest()[:16])
