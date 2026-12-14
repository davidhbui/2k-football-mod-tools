import pickle,numpy as np,matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
N=pickle.load(open('nodes248.pkl','rb'))
COL={'warning_track':(.45,.62,.35),'level0seats_group':(.75,.15,.15),'level1seats_group':(.2,.35,.75),'level2seats_group':(.85,.65,.15),
 'level3seats_group':(.15,.6,.6),'roof_canopy':(.85,.85,.88),'light_girders':(.3,.3,.32),'foodcourt001':(.7,.66,.6),'luxbox_facade':(.35,.35,.45),
 'jumbotronB_group_north':(.15,.15,.15),'sm_score001':(.15,.15,.15),'signs_group':(.95,.95,.3),'south_signs_group':(.95,.95,.3)}
tris=[];cols=[]
for n in N:
    if n['V']==0 or n['name'].startswith(('tdfx','fire','flag','lightbank')): continue
    P=n['P']/100.0
    c=np.array(COL.get(n['name'],(.62,.6,.57)))
    for m,t in n['draws']:
        if len(t)==0: continue
        t=t[(t<len(P)).all(1)]
        T=P[t]
        tris.append(T); cols.append(np.tile(c,(len(T),1)))
T=np.concatenate(tris); C=np.concatenate(cols)
nrm=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); L=np.linalg.norm(nrm,axis=1); ok=L>1e-6
T,C,nrm=T[ok],C[ok],nrm[ok]/L[ok,None]
light=np.array([.35,.85,.4]); light/=np.linalg.norm(light)
sh=0.4+0.6*np.abs(nrm@light); C=np.clip(C*sh[:,None],0,1)
# field
def field_tris():
    fx,fz=24.4,55.0   # half width (x), half length incl end zones (z)
    q=np.array([[-fx,0,-fz],[fx,0,-fz],[fx,0,fz],[-fx,0,fz]])
    return np.array([q[[0,1,2]],q[[0,2,3]]])
F=field_tris()+np.array([0,0.05,0]); T=np.concatenate([T,F]); C=np.concatenate([C,np.tile([.2,.55,.2],(2,1))])
def view(eye,tgt,fov,fn,title,ax):
    eye=np.array(eye,float); tgt=np.array(tgt,float)
    f=tgt-eye; f/=np.linalg.norm(f); r=np.cross(f,[0,1,0]); r/=np.linalg.norm(r); u=np.cross(r,f)
    V=T-eye; x=V@r; y=V@u; z=V@f
    keep=(z>0.5).all(1)
    s=1/np.tan(np.radians(fov)/2)
    X=x[keep]/z[keep]*s; Y=y[keep]/z[keep]*s; D=z[keep].mean(1)
    o=np.argsort(-D)
    pc=PolyCollection(np.stack([X,Y],-1)[o],facecolors=C[keep][o],edgecolors='none',antialiased=False)
    ax.add_collection(pc); ax.set_xlim(-1.6,1.6); ax.set_ylim(-1,1); ax.set_aspect('equal'); ax.axis('off'); ax.set_title(title)
fig,axs=plt.subplots(2,2,figsize=(20,12.5))
view([260,230,-300],[0,0,0],50,None,'Aerial from a corner',axs[0,0])
view([0,420,0.1],[0,0,0],48,None,'Top-down (long axis vertical)',axs[0,1])
view([-20,2,0],[60,20,0],80,None,'From the field, looking at one sideline',axs[1,0])
view([0,3,-40],[0,20,140],80,None,'From the field, looking at an end zone',axs[1,1])
plt.tight_layout(); plt.savefig('stadium248_preview.png',dpi=70,facecolor='#dfe6ee')
print(len(T))
