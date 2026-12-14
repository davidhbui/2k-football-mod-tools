"""Extract each player_head_id_NNNN.iff: hi_head SCNE + face / hair textures (decoded RGBA png) -> /tmp/gs/heads/NNNN/"""
import sys, json, zlib
from pathlib import Path
sys.path[:0] = ['.', '../tc/apf_stadium_toolchain/tools', '/sessions/affectionate-busy-carson/mnt/2k8Textures']
import datetime as d
if not hasattr(d, 'UTC'): d.UTC = d.timezone.utc
import apf_outer, apf_inner
from build_xbox_gallery import decode_base
from PIL import Image
IDX = Path('/sessions/affectionate-busy-carson/mnt/test folder/0A')
heads = {int(k): v for k, v in json.load(open('/tmp/gs/heads.json')).items()}
ids = sorted(heads)[int(sys.argv[1]):int(sys.argv[2])]
arc = apf_outer.parse_archive(IDX); rows = {e.table_index: e for e in arc.entries}
with apf_inner.ArchiveReader(arc) as rd:
    for hid in ids:
        out = Path(f'/tmp/gs/heads/{hid}'); out.mkdir(parents=True, exist_ok=True)
        if (out / 'done').exists(): continue
        rec = apf_inner.parse_iff(rd, rows[heads[hid]], strict_footer=False)
        blocks = {}
        def part(p):
            if p.block_index not in blocks: blocks[p.block_index] = apf_inner.decode_block(rd, rec, p.block_index, 256 << 20)
            return blocks[p.block_index][p.offset:p.offset + p.length]
        for f in rec.files:
            if f.type_name == 'SCNE':
                (out / f'{f.name}.scne').write_bytes(part(f.parts[0]))
            elif f.type_name == 'TXTR' and f.name in ('face', 'hair'):
                md = apf_inner.parse_txtr_metadata(part(f.parts[0]))
                w, h, rgba = decode_base(apf_inner, md, part(f.parts[-1]))
                Image.frombytes('RGBA', (w, h), rgba).save(out / f'{f.name}.png')
        (out / 'done').write_text('1')
        print(hid, sorted(p.name for p in out.iterdir()))
