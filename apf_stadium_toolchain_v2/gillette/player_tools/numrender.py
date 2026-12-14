"""Back-number check render: python3 numrender.py out.png NUM files...  (digit textures from /tmp/gs/uni/numbers,
made by uniform_numbers.py; the game lays both digits side by side in u 0..1)."""
import sys,struct,numpy as np; sys.path[:0]=['.','../tc/apf_stadium_toolchain/tools']
import apf_scene
from apf_scne_mesh_writer import expand_strip
from PIL import Image
import uniform_numbers as U
D='/tmp/gs/uni/numbers/'
def col(n):
    c=Image.open(D+f'number_{n}_color.png'); nn=Image.open(D+f'number_{n}_normal.png')
    a=np.asarray(c.resize((256,512))).astype(float)/255
    navy=np.array([25,32,64.]); return navy*(1-a[...,:3].sum(2,keepdims=True).clip(0,1))+a[...,2:3]*[240,235,220]+a[...,0:1]*[200,30,40]+a[...,1:2]*[170,170,175]
def render(f, TEX, W=400, H=420):
    d=open(f,'rb').read(); sc=apf_scene.parse_scene_system_part(d,outer_index=0,inner_index=0)
    n=[x for x in sc['nodes'] if x['meshes']][0]; m=n['meshes'][0]
    V=m['vertex_count']; P=np.frombuffer(d,'>i2',V*4,m['streams'][0]['start']).reshape(-1,4)[:,:3]/32767*np.array(m['position']['scale'])+np.array(m['position']['center'])
    S1=np.frombuffer(d,'>i2',V*12,m['streams'][1]['start']).reshape(-1,12); UV=np.stack([S1[:,3],S1[:,7]],1)/16384
    idx=struct.unpack_from(f">{n['index_count']}H",d,n['index_offset'])
    img=np.full((H,W,3),[25,32,64.]); zb=np.full((H,W),-1e9)
    for k in [0, n['draw_record_count']-2, n['draw_record_count']-1]:
        w=struct.unpack_from('>12I',d,n['draw_record_offset']+k*0x30)
        t=np.array([x for x in expand_strip(list(idx[w[1]:w[1]+w[2]])) if len(set(x))==3]).reshape(-1,3)
        for tri in t:
            p=P[tri]
            if p[:,2].mean()>0: continue
            sx=-p[:,0]*8+W/2; sy=(64-p[:,1])*8; depth=-p[:,2]
            x0,x1=int(max(0,sx.min())),int(min(W-2,sx.max())+1); y0,y1=int(max(0,sy.min())),int(min(H-2,sy.max())+1)
            if x1<x0 or y1<y0: continue
            A=np.array([[sx[1]-sx[0],sx[2]-sx[0]],[sy[1]-sy[0],sy[2]-sy[0]]])
            if abs(np.linalg.det(A))<1e-6: continue
            yy,xx=np.mgrid[y0:y1+1,x0:x1+1]; b=np.linalg.inv(A)@np.stack([xx.ravel()-sx[0],yy.ravel()-sy[0]])
            l1,l2=b; l0=1-l1-l2; ins=(l0>=0)&(l1>=0)&(l2>=0)
            if not ins.any(): continue
            xs,ys=xx.ravel()[ins],yy.ravel()[ins]; dz=l0[ins]*depth[0]+l1[ins]*depth[1]+l2[ins]*depth[2]
            if k==0: c=np.tile([25,32,64.],(len(xs),1))
            elif k==n['draw_record_count']-2: c=np.tile([60,60,90.],(len(xs),1)); dz=dz+0.4
            else:
                uv=l0[ins,None]*UV[tri[0]]+l1[ins,None]*UV[tri[1]]+l2[ins,None]*UV[tri[2]]
                inside=(uv[:,0]>=0)&(uv[:,0]<1)&(uv[:,1]>=0)&(uv[:,1]<1)
                tu=np.clip((uv[:,0]*512).astype(int),0,511); tv=np.clip((uv[:,1]*512).astype(int),0,511)
                c=np.where(inside[:,None],TEX[tv,tu],[25,32,64.]); dz=dz+0.5
            upd=dz>zb[ys,xs]; zb[ys[upd],xs[upd]]=dz[upd]; img[ys[upd],xs[upd]]=c[upd]
    return Image.fromarray(img.clip(0,255).astype(np.uint8))
if __name__=='__main__':
    num=sys.argv[2]; TEX=np.concatenate([col(int(num[0])),col(int(num[1]))],1)
    fs=sys.argv[3:]; out=Image.new('RGB',(400*len(fs),420))
    for i,f in enumerate(fs): out.paste(render(f,TEX),(400*i,0))
    out.save(sys.argv[1])
