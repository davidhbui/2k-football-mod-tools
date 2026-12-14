import sys,os,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import _paths, helmet_mesh as HM
from apf_scne_mesh_writer import expand_strip
from PIL import Image
def render(pkgdir, logo, S=12):
    HP,HN,hdr,hidx,HU,HW=HM.helmet(pkgdir)
    L=np.asarray(Image.open(logo).convert('RGBA')).astype(float); lh,lw=L.shape[:2]
    Wd,Hd=int(30*S),int(30*S); img=np.full((Hd,Wd,3),60.0); zb=np.full((Hd,Wd),-1e9)
    X=lambda p:((p[:,2]+15)*S,(22-p[:,1])*S)
    for k in (1,2):
        r=hdr[k]; tris=[t for t in expand_strip(list(hidx[r[1]:r[1]+r[2]])) if len(set(t))==3]
        for t in tris:
            t=list(t); p=HP[t]
            if p[:,0].mean()<0: continue
            xs,ys=X(p); x0,x1=int(max(0,xs.min())),int(min(Wd-1,xs.max())+1); y0,y1=int(max(0,ys.min())),int(min(Hd-1,ys.max())+1)
            A=np.array([[xs[1]-xs[0],xs[2]-xs[0]],[ys[1]-ys[0],ys[2]-ys[0]]])
            if x1<=x0 or y1<=y0 or abs(np.linalg.det(A))<1e-9: continue
            yy,xx=np.mgrid[y0:y1,x0:x1]; bb=np.linalg.inv(A)@np.stack([xx.ravel()-xs[0],yy.ravel()-ys[0]]); l1,l2=bb; l0=1-l1-l2
            ins=(l0>=-1e-4)&(l1>=-1e-4)&(l2>=-1e-4)
            px,py=xx.ravel()[ins],yy.ravel()[ins]; dep=(l0*p[0,0]+l1*p[1,0]+l2*p[2,0])[ins]+(0.05 if k==2 else 0)
            up=dep>zb[py,px]; px,py,dep=px[up],py[up],dep[up]
            if k==1: zb[py,px]=dep; img[py,px]=205; continue
            u=(l0*HU[t[0]]+l1*HU[t[1]]+l2*HU[t[2]])[ins][up]; v=(l0*HW[t[0]]+l1*HW[t[1]]+l2*HW[t[2]])[ins][up]
            ok=(u>=0)&(u<1)&(v>=0)&(v<1); iu=np.clip((u*lw).astype(int),0,lw-1); iv=np.clip((v*lh).astype(int),0,lh-1)
            c=L[iv,iu]; a=(c[:,3]/255.0)*ok; img[py,px]=img[py,px]*(1-a[:,None])+c[:,:3]*a[:,None]
    return Image.fromarray(img.clip(0,255).astype(np.uint8))
if __name__=='__main__':
    out=sys.argv[1]; dirs=sys.argv[2].split(','); logos=sys.argv[3:]
    tiles=[render(dd,lg) for lg in logos for dd in dirs]
    W=tiles[0].width; o=Image.new('RGB',(W*len(dirs),tiles[0].height*len(logos)))
    for i,t in enumerate(tiles): o.paste(t,((i%len(dirs))*W,(i//len(dirs))*t.height))
    o.save(out); print('ok')
