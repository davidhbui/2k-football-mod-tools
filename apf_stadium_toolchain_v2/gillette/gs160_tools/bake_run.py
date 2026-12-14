"""sf_bake_model.py __main__, with the pad mask recovered from GS159 (pads.py was lost with the old /tmp)."""
import sys, os, time, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools']
assert os.environ.get('HELMET_MODEL')=='f7pro'
import sf_bake_model as SBM, sf_model as SM, cv2
if os.environ.get('SF13'): SBM.SLOPE_MAX, SBM.AA_SIG, SBM.CAV_DARK, SBM.CAV_DEPTH = 1.5, 1.6, 0.65, 0.35
from pathlib import Path
O=Path.home()/'w/gs160'
print('model', SM.HELMET_MODEL, SM.MD.name, 'SLOPE_MAX', SBM.SLOPE_MAX, 'AA_SIG', SBM.AA_SIG, 'CAV', SBM.CAV_DARK, SBM.CAV_DEPTH, flush=True)
d=open(sys.argv[1],'rb').read(); t0=time.time()
ST, SB, O_, ok, pos, nor = SBM.bake(d); print('bake', round(time.time()-t0,1), flush=True)
out=(np.nan_to_num(nor)*np.nan_to_num(pos-SM.HC)).sum(-1)>0
pads=np.load(O/'pads_mask.npy')
def down(a): return cv2.resize(a.astype(np.float32),(1024,1024),interpolation=cv2.INTER_AREA)
okd=down(ok.astype(float))
ST1=down(ST*ok)/np.maximum(okd,1e-6); SB1=down(SB*ok)/np.maximum(okd,1e-6); O1=1-down((1-O_)*ok)/np.maximum(okd,1e-6)
ok1=okd>0.5; out1=down(out.astype(float))>0.5
np.savez(sys.argv[2], st=np.where(ok1,ST1,0), sb=np.where(ok1,SB1,0), O=np.where(ok1,O1,1), ok=ok1, H=np.zeros_like(ST1), out=out1, pads=pads)
pos=cv2.resize(np.nan_to_num(pos).astype(np.float32),(1024,1024),interpolation=cv2.INTER_NEAREST); pos[~ok1]=np.nan
nor=cv2.resize(nor.astype(np.float32),(1024,1024),interpolation=cv2.INTER_AREA)
np.savez(os.environ.get('FITOUT','/sessions/rcw-0139pkygztscpqarkv6msfyr/w/tmpgs/like/f7uv_fit.npz'),pos=pos,nor=nor)
print('ok', ok.sum(), 'holes', (O_<0.2).sum(), 'slope p99', np.percentile(np.abs(ST[ok]),99).round(2))
