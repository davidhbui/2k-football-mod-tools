import sys, zlib, pathlib, struct, collections, json
sys.path.insert(0,'/sessions/affectionate-busy-carson/mnt/2k-football-mod-tools/apf_stadium_toolchain_v2/tc/apf_stadium_toolchain/tools')
import datetime as d
if not hasattr(d,'UTC'): d.UTC=d.timezone.utc
import apf_outer, apf_inner, apf_scene
arc=apf_outer.parse_archive(pathlib.Path('/sessions/affectionate-busy-carson/mnt/test folder/0A'))
byid={e.name_id:e for e in arc.entries}
keys=sys.argv[1:]
u32=lambda b,o: struct.unpack_from('>I',b,o)[0]
with apf_inner.ArchiveReader(arc) as rd:
  for k in keys:
    e=byid[zlib.crc32(f'stadium_{k}_day.iff'.upper().encode())&0xffffffff]
    rec=apf_inner.parse_iff(rd,e,strict_footer=False)
    f=[f for f in rec.files if getattr(f,'name','')=='stadium' and f.type_name=='SCNE'][0]
    p=list(f.parts)[0]
    b=apf_inner.decode_block(rd,rec,p.block_index,256<<20)[p.offset:p.offset+p.length]
    sc=apf_scene.parse_scene_system_part(b,outer_index=0,inner_index=0,capture_geometry=False)
    mc=u32(b,0x30); mp=0x38+u32(b,0x38)-1
    shader=[b[mp+m*0x28+8:mp+m*0x28+12].hex() for m in range(mc)]
    fill_v=0; fill_i=0; hier_v=0; seat_fill=0; per_shader=collections.Counter(); glow=0; ndraw=0
    for n in sc['nodes']:
        if not n['meshes']: continue
        h=(n['hierarchy'] or {}).get('count',1)
        nm=n['name'].lower()
        if 'lensflare' in nm or 'glow' in nm:
            glow+=sum(m.get('vertex_count',0) for m in n['meshes'])//4; continue
        if any(t in nm for t in ('tdfx','firework','sparkler','flag')): continue
        for kk in range(n['draw_record_count']):
            w=struct.unpack_from('>12I',b,n['draw_record_offset']+kk*0x30)
            if h!=1: hier_v+=w[6]; continue
            fill_v+=w[6]; fill_i+=w[2]; ndraw+=1
            per_shader[shader[w[8]] if w[8]<mc else '?']+=w[6]
            if 'seat' in nm or 'bench' in nm: seat_fill+=w[6]
    print(f'{k:12s} row {e.table_index:5d}  fillable {fill_v:7,} v / {fill_i:7,} i in {ndraw} draws; seat-node {seat_fill:6,}; skinned/hier {hier_v:6,}; mats {mc}; glow sprites ~{glow}; shaders {len(per_shader)}', flush=True)
