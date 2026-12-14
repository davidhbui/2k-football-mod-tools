import sys,json,numpy as np,math
sys.path.insert(0,'tools')
import cleveland_model as cm
from apf_scne_mesh_writer import read_node_mesh
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
def hull(pts):
    pts=sorted(set(map(tuple,pts)))
    def cross(o,a,b): return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lo=[];up=[]
    for p in pts:
        while len(lo)>=2 and cross(lo[-2],lo[-1],p)<=0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up)>=2 and cross(up[-2],up[-1],p)<=0: up.pop()
        up.append(p)
    return lo[:-1]+up[:-1]
def build():
    d=open('o14/part-00.bin','rb').read()
    tr=read_node_mesh(d,37)['positions']
    th=hull([(round(x-1225.0,1),round(z,1)) for x,_,z in tr])   # Firebird warning track, field-centred
    parts,extra=cm.build()
    cm.add_ground(parts,cm.PARAMS,extra,th)
    return parts,extra,th
if __name__=='__main__':
    parts,extra,th=build()
    tot=0
    for k,m in parts.items():
        P,N,UV,T=m.arrays(); tot+=len(P); print(f'{k:15s} verts {len(P):6d} tris {len(T):6d}')
    print('total verts',tot,extra)
    views=[(35,-60,'aerial SW'),(55,20,'aerial NE'),(12,-90,'from west low'),(8,95,'field view from west end')]
    fig=plt.figure(figsize=(18,14))
    for vi,(el,az,title) in enumerate(views):
        ax=fig.add_subplot(2,2,vi+1,projection='3d')
        polys=[];cols=[]
        light=np.array([0.4,0.8,0.3]);light/=np.linalg.norm(light)
        for k,m in parts.items():
            P,N,UV,T=m.arrays()
            if len(T)==0: continue
            step=1 if len(T)<40000 else 3
            T2=T[::step]
            tri=P[T2][:,:,[0,2,1]]
            sh=np.clip(0.45+0.55*np.abs(N[T2[:,0]]@light[[0,1,2]]),0,1)
            base=np.array(cm.PREVIEW_COLORS[k])
            polys.append(tri); cols.append(np.clip(base[None,:]*sh[:,None],0,1))
        pc=Poly3DCollection(np.concatenate(polys),facecolors=np.concatenate(cols),edgecolor='none')
        ax.add_collection3d(pc)
        R=14000
        ax.set_xlim(-R,R);ax.set_ylim(-R,R);ax.set_zlim(-2000,R*0.6)
        ax.view_init(el,az);ax.set_axis_off();ax.set_title(title)
        ax.set_box_aspect((1,1,0.6))
    plt.tight_layout();plt.savefig('cle_preview.png',dpi=65)
