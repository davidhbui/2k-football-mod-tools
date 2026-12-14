import sys, zlib, pathlib, json, hashlib
sys.path.insert(0,'/sessions/affectionate-busy-carson/mnt/2k-football-mod-tools/apf_stadium_toolchain_v2/tc/apf_stadium_toolchain/tools')
import datetime as d
if not hasattr(d,'UTC'): d.UTC=d.timezone.utc
import apf_outer, apf_inner
arc=apf_outer.parse_archive(pathlib.Path('/sessions/affectionate-busy-carson/mnt/test folder/0A'))
rows={e.table_index:e for e in arc.entries}
out=pathlib.Path('/tmp/gs/scan'); out.mkdir(parents=True, exist_ok=True)
want=[int(x) for x in sys.argv[1:]]
with apf_inner.ArchiveReader(arc) as rd:
  for r in want:
    e=rows[r]; rec=apf_inner.parse_iff(rd,e,strict_footer=False)
    dd=out/f'outer_{r:04d}'; dd.mkdir(exist_ok=True)
    blocks={}
    for i,f in enumerate(rec.files):
        nm=getattr(f,'name','') or f'unnamed{i}'; ty=getattr(f,'type_name','')
        for k,p in enumerate(f.parts):
            if p.block_index not in blocks: blocks[p.block_index]=apf_inner.decode_block(rd,rec,p.block_index,256<<20)
        if ty in ('SCNE','CDAN','StdS') or nm in('stadium_aovis','ground_aovis','stadium_radiance'):
            for k,p in enumerate(f.parts):
                b=blocks[p.block_index][p.offset:p.offset+p.length]
                (dd/f'{nm}.{ty}.part{k}.bin').write_bytes(b)
        print(r,i,nm,ty,[(p.block_index,p.offset,p.length) for p in f.parts])
