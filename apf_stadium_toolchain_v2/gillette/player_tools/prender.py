"""Body + hi_head preview.  python3 prender.py out.png headY headZ files...   env YAW / PITCH turn the head;
VIEWS=side uses profile cameras.  Run from the gillette folder."""
import sys,struct,os,numpy as np; sys.path[:0]=['.','../tc/apf_stadium_toolchain/tools']
import apf_scene, render_views as R
from apf_scne_mesh_writer import expand_strip
from PIL import Image
SKIN=(225,170,135); JER=(55,60,110); COL=(40,160,60)
def tris(d,colfn,off=(0,0,0),only=None):
    sc=apf_scene.parse_scene_system_part(d,outer_index=0,inner_index=0); n=[x for x in sc['nodes'] if x['meshes']][0]; m=n['meshes'][0]
    P=np.frombuffer(d,'>i2',m['vertex_count']*4,m['streams'][0]['start']).reshape(-1,4)[:,:3]/32767*np.array(m['position']['scale'])+np.array(m['position']['center'])+np.array(off)
    idx=struct.unpack_from(f">{n['index_count']}H",d,n['index_offset']); T=[];C=[]
    for k in range(n['draw_record_count']):
        if only is not None and k not in only: continue
        w=struct.unpack_from('>12I',d,n['draw_record_offset']+k*0x30)
        t=np.array([x for x in expand_strip(list(idx[w[1]:w[1]+w[2]])) if len(set(x))==3]).reshape(-1,3); t=t[(t<len(P)).all(1)]
        c=colfn(k,w[8])
        if c is None: continue
        T.append(P[t]); C.append(np.tile(np.array(c,float),(len(t),1)))
    return np.concatenate(T),np.concatenate(C)
def body_col(k,mat):
    if k==0 or mat in (0,): return JER
    if k==2: return COL
    if k in (1,3): return SKIN
    if k in (54,55): return (200,40,40)
    if k in (58,59): return (90,90,140)
    return (150,150,150)
if __name__=='__main__':
    HEAD=(0,float(sys.argv[2]),float(sys.argv[3])); files=sys.argv[4:]; out=sys.argv[1]
    hd=open('/tmp/gs/hi_head.scne','rb').read()
    HT,HC=tris(hd,lambda k,m:SKIN if k in (0,) else ((230,230,230) if k in (2,3,4,5) else None),HEAD)
    YAW=np.radians(float(os.environ.get('YAW','0'))); PITCH=np.radians(float(os.environ.get('PITCH','0')))
    piv=np.array([0,HEAD[1]-4.0,-2.3])
    Ry=np.array([[np.cos(YAW),0,np.sin(YAW)],[0,1,0],[-np.sin(YAW),0,np.cos(YAW)]]); Rx=np.array([[1,0,0],[0,np.cos(PITCH),-np.sin(PITCH)],[0,np.sin(PITCH),np.cos(PITCH)]])
    HT=(HT-piv)@(Rx@Ry).T+piv
    V={'default':[((0,62,-80),(0,55,0),30),((70,62,-30),(0,55,0),30),((-50,70,-50),(0,57,-2),24),((0,62,80),(0,55,0),30)],
       'side':[((90,58,0),(0,52,0),30),((70,62,45),(10,52,0),30),((25,60,90),(10,52,0),30),((-70,62,45),(-10,52,0),30)],
       'wide':[((0,55,-140),(0,45,0),40),((0,55,140),(0,45,0),40),((120,55,60),(0,45,0),40),((0,110,-90),(0,50,0),40)]}[os.environ.get('VIEWS','default')]
    ims=[]
    for f in files:
        T,C=tris(open(f,'rb').read(),body_col)
        TT=np.concatenate([T,HT]); CC=np.concatenate([C,HC])
        for e,a,fv in V:
            n=np.cross(TT[:,1]-TT[:,0],TT[:,2]-TT[:,0]); keep=(n*(np.asarray(e)-TT.mean(1))).sum(1)>0
            im=np.asarray(R.render(TT[keep],R.shade(TT[keep],CC[keep]),e,a,330,330,fv)).copy()
            sky=(np.abs(im.astype(int)-[196,210,226]).sum(-1)<4); im[sky]=[255,0,255]
            ims.append(Image.fromarray(im))
    c=Image.new('RGB',(330*4,330*len(files)))
    for i,im in enumerate(ims): c.paste(im,((i%4)*330,(i//4)*330))
    c.save(out)
