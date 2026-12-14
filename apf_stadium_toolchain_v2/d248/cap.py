import sys,struct,collections
sys.path.insert(0,'/home/claude/tc/apf_stadium_toolchain/tools')
import apf_scene
S='/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/outer_0248/'
d=open(S+'stadium.SCNE.part0.bin','rb').read()
sc=apf_scene.parse_scene_system_part(d,outer_index=0,inner_index=0)
cap=collections.defaultdict(lambda:[0,0,0,set()])
for n in sc['nodes']:
    h=(n['hierarchy'] or {}).get('count',1)
    if not n['meshes']: continue
    if h!=1: print('hier',n['name'],h)
    for k in range(n['draw_record_count']):
        w=struct.unpack_from('>12I',d,n['draw_record_offset']+k*0x30)
        c=cap[w[8]]; c[0]+=w[6]; c[1]+=w[2]; c[2]+=1; c[3].add(n['name'])
for m in sorted(cap): v=cap[m]; print(m, 'verts',v[0],'idx',v[1],'draws',v[2], sorted(v[3])[:6])
print('---- excluding foodcourt001 / flags / fx / lensflare')
skip=lambda nm: nm=='foodcourt001' or nm.startswith(('flag_','tdfx','fireworks','lightbank'))
tot=collections.Counter(); per=collections.defaultdict(collections.Counter)
for n in sc['nodes']:
    if not n['meshes'] or skip(n['name']): continue
    for k in range(n['draw_record_count']):
        w=struct.unpack_from('>12I',d,n['draw_record_offset']+k*0x30)
        per[n['name']][w[8]]+=w[6]; tot['all']+=w[6]
for nm,c in per.items(): print(f'{nm:28s}',sum(c.values()),dict(c))
print(tot)
fc=[n for n in sc['nodes'] if n['name']=='foodcourt001'][0]; print('foodcourt hierarchy',fc['hierarchy'])
