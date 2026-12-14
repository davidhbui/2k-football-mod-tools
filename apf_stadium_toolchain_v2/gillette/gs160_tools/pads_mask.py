import sys, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools']
import f7_paint as FP
from PIL import Image, ImageDraw
import scipy.ndimage as nd, scipy.sparse as sp, scipy.sparse.csgraph as cg
from pathlib import Path
O=Path.home()/'w/gs160'
d=(O/'helmet_00_stock.scne').read_bytes()
g=np.asarray(Image.open(O/'occ_gs159.png')).astype(int)
P,N,T,UV,t=FP.shell(d,0); V=len(P)
rows=np.r_[t[:,0],t[:,1],t[:,2]]; cols=np.r_[t[:,1],t[:,2],t[:,0]]
_,lab=cg.connected_components(sp.coo_matrix((np.ones(len(rows)),(rows,cols)),shape=(V,V)),directed=False); tl=lab[t[:,0]]
is22=(np.abs(g[...,0]-22)<=6)&(np.abs(g[...,1]-22)<=6)
keep=[]
for k in np.unique(tl):
    im=Image.new('L',(1024,1024),0); dr=ImageDraw.Draw(im)
    for tri in t[tl==k]: dr.polygon([tuple(UV[i]*1024) for i in tri],fill=255)
    m=np.asarray(im)>0; me=nd.binary_erosion(m,iterations=2)
    if me.sum()>=5 and is22[me].mean()>0.9: keep.append(k)
tin=t[np.isin(tl,keep)]
im=Image.new('L',(1024,1024),0); dr=ImageDraw.Draw(im)
for tri in tin: dr.polygon([tuple(UV[i]*1024) for i in tri],fill=255)
pads=np.asarray(im)>0
print('islands',keep,'tris',len(tin),'px',pads.sum())
# coverage check: 22-pixels outside the pad mask (dilated 2)
out=is22&~nd.binary_dilation(pads,iterations=2)
print('unexplained 22 px', out.sum(), ' pad px not 22 (eroded):', (nd.binary_erosion(pads,iterations=2)&~is22).sum())
np.save(O/'pads_mask.npy',pads)
