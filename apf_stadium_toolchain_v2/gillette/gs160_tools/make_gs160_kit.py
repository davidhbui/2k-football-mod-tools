import sys, os, json, hashlib, shutil
sys.path[:0]=['.','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
import pkg_read as PR
from pathlib import Path
E=os.path.expanduser
SRC=Path(E('~/mnt/Downloads/2k8Textures/Gillette GS159 - ESPN scorebug')); KIT=Path(E('~/mnt/Downloads/2k8Textures/Gillette GS160 - F7 Pro sharper detail (SF14)'))
HP=Path(E('~/w/tmpgs/helmpk')); GP=Path(E('~/w/gs160/gillette_sf14_global.pkg'))
sha=lambda b: hashlib.sha256(b).hexdigest()
KIT.mkdir(exist_ok=True)
p=json.load(open(SRC/'gillette_gs159_plan.json'))
new=[]
for it in p['packages']:
    it=dict(it)
    if it['package']=='global.iff':
        data=GP.read_bytes(); it['package_file']='gillette_sf14_global.pkg'
        r,b=PR.read_pkg(data,int(it['name_id'],16)); parts=[]
        for q in it['parts']:
            nm,typ=q['inner'].rsplit('.',1); f=[x for x in r.files if x.name==nm and x.type_name==typ][0]; pp=f.parts[q['part']]
            d=bytes(b[pp.block_index][pp.offset:pp.offset+pp.length]); q=dict(q); q['new_sha256']=sha(d); q['changed']=q['new_sha256']!=q['source_sha256']; parts.append(q)
        it['parts']=parts; it.pop('new_file_length',None)
    elif it['package'].startswith('uniform_helmet_'):
        i=int(it['package'][15:17]); data=(HP/f'f7_uniform_helmet_{i:02d}.iff.pkg').read_bytes()
        j=json.load(open(HP/f'f7_uniform_helmet_{i:02d}.iff.json'))
        assert j['name_id']==it['name_id'] and j['source_entry_sha256']==it['source_entry_sha256']
        it['package_file']=f'f7pro_sf14_helmet_{i:02d}.pkg'
    else:
        data=(SRC/it['package_file']).read_bytes(); assert sha(data)==it['new_entry_sha256']
    it['new_entry_size']=len(data); it['new_entry_sha256']=sha(data)
    (KIT/it['package_file']).write_bytes(data); new.append(it)
p['packages']=new; p['title']='GS160'
p['look_for']=('GS160: GS159 + sharper F7 Pro helmet detail (SF14): panel steps, brow shelf, crown plate and rear bands read about 1.7x '
               'stronger in the helmet normal maps (all 24 styles), slightly darker grooves/scoops in the shared helmet occlusion, '
               'and the shell geometry follows the model\'s local relief more (DETAIL_GAIN 1.7, moves of 2 mm or less).')
json.dump(p,open(KIT/'gillette_gs160_plan.json','w'),indent=1)
for f in ('apf_pkg_install.py','apf_roster_edit.py','Roster_10_25.ROS'): shutil.copyfile(SRC/f,KIT/f)
print(len(new),'packages ->',KIT)
