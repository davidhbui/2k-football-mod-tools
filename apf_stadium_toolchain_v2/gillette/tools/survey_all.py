import sys, zlib, pathlib, json, collections
sys.path.insert(0,'/sessions/affectionate-busy-carson/mnt/2k-football-mod-tools/apf_stadium_toolchain_v2/tc/apf_stadium_toolchain/tools')
import datetime as d
if not hasattr(d,'UTC'): d.UTC=d.timezone.utc
import apf_outer, apf_inner, apf_scene
arc=apf_outer.parse_archive(pathlib.Path('/sessions/affectionate-busy-carson/mnt/test folder/0A'))
byid={e.name_id:e for e in arc.entries}
keys=['americans','assassins','beasts','cobras','cougars','cyclones','federals','firebirds','gunslingers','indians','ironmen','knights','legends','minutemen','reddogs','rhinos','rollers','rustlers','sailors','scorpions','sharks','topguns','wasps','werewolves','generic00','generic01','generic02','generic03','generic04','generic05']
res=[]
with apf_inner.ArchiveReader(arc) as rd:
  for j,k in enumerate(keys):
    e=byid[zlib.crc32(f'stadium_{k}_day.iff'.upper().encode())&0xffffffff]
    rec=apf_inner.parse_iff(rd,e,strict_footer=False)
    f=[f for f in rec.files if getattr(f,'name','')=='stadium' and f.type_name=='SCNE'][0]
    p=list(f.parts)[0]
    b=apf_inner.decode_block(rd,rec,p.block_index,256<<20)[p.offset:p.offset+p.length]
    sc=apf_scene.parse_scene_system_part(b,outer_index=0,inner_index=0,capture_geometry=False)
    tv=0; sv=0; skin=0; anim=0
    for n in sc['nodes']:
        nv=sum(m.get('vertex_count',0) for m in (n.get('meshes') or []))
        tv+=nv
        if 'seat' in n['name'].lower() or 'bench' in n['name'].lower(): sv+=nv
        if any(x.get('indexed_semantic','').startswith('BLENDINDICES') for x in n.get('vertex_declarations',[])): skin+=nv
    tracks=sc.get('animation_track_count', len(sc.get('animations',[]) or []))
    res.append((j,k,e.table_index,len(sc['nodes']),tv,sv,skin,len(p.length.to_bytes(4,'big')) and p.length))
    print(j,k,e.table_index,len(sc['nodes']),tv,sv,skin,p.length,flush=True)
json.dump(res,open('survey_all.json','w'))
