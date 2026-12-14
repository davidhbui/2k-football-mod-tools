import sys; sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools']
import f7_paint as FP, head_render as HR, numpy as np
from PIL import Image
d=open(sys.argv[1],'rb').read(); P,N,T,UV,t=FP.shell(d)
z=np.load(sys.argv[2]); pos,nor=z['pos'],z['nor']; f=np.load('/tmp/gs/like/f7feat.npz')
ok=f['ok']; st,sb,O=f['st'],f['sb'],f['O']
Tt=np.nan_to_num(np.roll(pos,-1,1)-np.roll(pos,1,1)); Tt/=np.linalg.norm(Tt,axis=-1,keepdims=True)+1e-9
Nn=nor/(np.linalg.norm(nor,axis=-1,keepdims=True)+1e-9); B=np.cross(Nn,Tt)
np_=Nn-st[...,None]*Tt-sb[...,None]*B; np_/=np.linalg.norm(np_,axis=-1,keepdims=True)+1e-9
L=np.array([0.5,0.6,0.3]); L/=np.linalg.norm(L)
sh=(0.35+0.65*np.clip(np_@L,0,1))*O; img=np.repeat((sh*235)[...,None],3,-1); img[~ok]=120
ims=[HR.render(P,UV,[(1,1,t)],{'t':img},yaw,W=420,H=420,texmap={1:'t'}) for yaw in (90,45,135)]
m=Image.open(sys.argv[4]).convert('RGB').resize((420,420)) if len(sys.argv)>4 else Image.new('RGB',(420,420))
c=Image.new('RGB',(1680,420)); c.paste(m,(0,0))
for i,im in enumerate(ims): c.paste(im,(420*(i+1),0))
c.save(sys.argv[3])
