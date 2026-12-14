import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np, pkg_read as PR, shoulder_reshape as SR, apf_pkg_build as B
def helmet(pkgdir=None):
    if pkgdir:
        plan=json.load(open([os.path.join(pkgdir,f) for f in os.listdir(pkgdir) if f.endswith('_plan.json')][0]))
        it=[x for x in plan['packages'] if x['package']=='global.iff']
        if it:
            it=it[0]; r,b=PR.read_pkg(open(os.path.join(pkgdir,it['package_file']),'rb').read(),int(it['name_id'],16)); d=PR.part(r,b,'helmet_00','SCNE',0)
    else:
        e,rec,raw,blocks=B.read_source(_paths.IDX,'global.iff')
        f=[f for f in rec.files if f.name=='helmet_00' and f.type_name=='SCNE'][0]; d=bytes(blocks[f.parts[0].block_index][f.parts[0].offset:f.parts[0].offset+f.parts[0].length])
    n,m,s0,C,S,P,dr,idx=SR._mesh(d); V=m['vertex_count']; s=m['streams'][0]
    st=np.frombuffer(d,np.uint8,V*32,s['start']).reshape(V,32)
    dec=n['vertex_declarations'][0]; q=np.frombuffer(st[:,0:8].tobytes(),'>i2').reshape(V,4).astype(float)
    P=q[:,:3]/32767*np.array(dec['vector_20'][:3])+np.array(dec['vector_10'][:3])
    N=np.frombuffer(st[:,8:14].tobytes(),'>i2').reshape(V,3)/32767.
    U=np.frombuffer(st[:,14:16].tobytes(),'>i2')/16384.; W=np.frombuffer(st[:,22:24].tobytes(),'>i2')/16384.
    return P,N,dr,idx,U,W
