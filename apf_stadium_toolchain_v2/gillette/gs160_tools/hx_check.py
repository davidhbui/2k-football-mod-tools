import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']; sys.path.append(os.path.expanduser('~/w/gs160'))
import shoulder_reshape as SR, sleeves_sl1 as SL, rast as MK, head_extras as HX
from PIL import Image, ImageDraw
d=open(os.path.expanduser(sys.argv[1]),'rb').read(); n,m,s0,C,S,P,dr,idx=SR._mesh(d); V=m['vertex_count']; s1=m['streams'][1]
st=np.frombuffer(d[s1['start']:s1['start']+V*24],'>i2').reshape(V,12)
T=SL._tris(dr,idx,HX.HAIR_DRAW,V); uv=np.stack([st[:,3]/16384,st[:,7]/16384],1)
guard=(uv[T][:,:,0].mean(1)>HX.GUARD_UV[0]-0.01)
fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); cc=P[T].mean(1)
# outward reference: guard -> away from a point 3 cm behind its centre; lock -> away from the strand's own axis (centroid per lock via x clustering)
ok=[]
for t,(f,c,g) in enumerate(zip(fn,cc,guard)):
    if g: ref=np.array([0,8.3,c[2]-3.0]) if abs(c[0])<HX.GUARD_W-0.05 else np.array([0,c[1],c[2]])
    else:
        vs=P[T[t]]; ref=np.array([vs[:,0].mean(), c[1], vs[:,2].mean()])
        # use neighbouring vertices of the same lock: approximate axis = mean of verts within 1.2cm in x/z at similar y
        near=P[(np.abs(P[:,1]-c[1])<1.5)&(np.abs(P[:,0]-c[0])<1.3)&(np.abs(P[:,2]-c[2])<1.3)]
        sel=np.isin(np.arange(V),np.unique(T)); 
        ref=np.array([near[:,0].mean(),c[1],near[:,2].mean()]) if len(near) else ref
    ok.append(f@(c-ref)>0)
ok=np.array(ok); print('guard tris',int(guard.sum()),'facing out',f'{ok[guard].mean():.0%}','| lock tris',int((~guard).sum()),'facing out',f'{ok[~guard].mean():.0%}')
parts=[(P,SL._tris(dr,idx,0,V),(95,62,45)),(P,SL._tris(dr,idx,1,V),(95,62,45)),(P,T[guard],(240,240,235)),(P,T[~guard],(25,20,18))]
c0=np.array([0,10,4.0]); W=300
imgs=[MK.draw(parts,y,p,c0,W/34,W=W) for y,p in ((-90,0),(180,10),(-150,10),(-20,0))]
can=Image.new('RGB',(W*4,W)); [can.paste(x,(i*W,0)) for i,x in enumerate(imgs)]
# helmet back rim line estimate (head y ~3.8) on the side view
dd=ImageDraw.Draw(can); yy=W/2-(3.8-10)*W/34; dd.line((0,yy,W,yy),fill=(200,200,60)); dd.text((4,4),'yellow: est. helmet back rim',fill=(200,200,60))
can.save(os.path.expanduser('~/mnt/Downloads/2k8Textures/_work/hx.png')); print('ok')
