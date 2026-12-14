import sys,struct; sys.path.insert(0,'tools'); import apf_scene, numpy as np, inplace
def check(path, orig='v258/part-00.bin'):
    o=open(orig,'rb').read(); b=open(path,'rb').read(); assert len(o)==len(b)
    sc=apf_scene.parse_scene_system_part(o,outer_index=0,inner_index=0)
    al=np.zeros(len(o),bool)
    for n in sc['nodes']:
        for m in n['meshes']:
            for st in m['streams']: al[st['start']:st['start']+m['vertex_count']*st['stride']]=True
        al[n['index_offset']:n['index_offset']+n['index_count']*2]=True; al[n['offset']:n['offset']+0x40]=True
        al[n['draw_record_offset']:n['draw_record_offset']+n['draw_record_count']*0x30]=True
    for mat in inplace.DONORS['wm']['tints']:
        t=inplace.material_tint_offset(o,mat); al[t:t+16]=True
    ft=inplace.flare_table(bytearray(o)); al[ft[0]:ft[0]+ft[1]*32]=True
    for t,c in inplace.lightbank_markers(bytearray(o)): al[t:t+16]=True; al[c:c+16]=True
    for sh in ('jumboMarker_01Shape','jumboMarker_02Shape'):
        t,c=inplace.marker_translation(bytearray(o),sh); al[t:t+16]=True; al[c:c+16]=True
    for k in (0,1): so=inplace.jumbotron_section(bytearray(o),k); al[so:so+16]=True
    d=np.frombuffer(o,np.uint8)!=np.frombuffer(b,np.uint8)
    return int(d.sum()), int((d&~al).sum())
if __name__=='__main__':
    for f in sys.argv[1:]: print(f, check(f))
