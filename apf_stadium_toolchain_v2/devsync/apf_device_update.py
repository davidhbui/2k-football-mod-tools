#!/usr/bin/env python3
"""Keep ONE game folder up to date in place, so a sync tool (Syncthing, rsync ...) only sends what changed.

    python3 apf_device_update.py --game STOCK_FOLDER --dest SYNCED_FOLDER --plan KIT/xxx_plan.json

apf_pkg_install.py builds a fresh folder each time (new 1.1 GB 0A + 1B), so a sync tool sends the whole thing again.
This script instead edits --dest in place:
  * a package whose row already holds the exact planned bytes is left alone;
  * a package already appended to 1B earlier (same SHA-256) is reused: only its 12-byte directory row changes;
  * a new/changed package is appended to the end of 1B and its row repointed;
  * rows modded earlier but not in this plan are put back to the stock row.
So switching kits changes a few KB of 0A plus the NEW package bytes at the end of 1B - that is all a block-level
sync has to send.  1B only grows; run with --fresh now and then to rebuild it from stock (one full sync).
Same safety checks as apf_pkg_install.py: stock rows must match the plan's source SHA-256, and every row is read
back afterwards.  The stock --game folder is only read.
"""
import argparse, json, shutil, struct, sys, time
from pathlib import Path
from apf_pkg_install import read_dir, read_entry, sha256_bytes, link_or_copy, STAMP

STATE = '.apf_device_update.json'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--game', type=Path, required=True); ap.add_argument('--dest', type=Path, required=True)
    ap.add_argument('--plan', type=Path, required=True); ap.add_argument('--fresh', action='store_true')
    a = ap.parse_args(argv)
    game, dest = a.game.resolve(), a.dest.resolve(); kit = a.plan.resolve().parent
    if game == dest: sys.exit('--dest must differ from --game')
    plan = json.loads(a.plan.read_text())
    pk = []
    for it in plan['packages']:
        p = kit / it['package_file']
        data = p.read_bytes() if p.is_file() else b''.join(x.read_bytes() for x in sorted(kit.glob(it['package_file'] + '.part*')))
        if sha256_bytes(data) != it['new_entry_sha256'] or len(data) % 2048: sys.exit(f'{it["package_file"]}: corrupt')
        pk.append((it, data))
    align, spacks, srows = read_dir(game / '0A'); by_id = {r[0]: i for i, r in enumerate(srows)}
    for it, _ in pk:
        r = srows[by_id[int(it['name_id'], 16)]]
        if sha256_bytes(read_entry(game, align, spacks, r[1], r[2])) != it['source_entry_sha256']:
            sys.exit(f'{it["package"]}: stock row is not the package the plan was built from')
    st_path = dest / STATE
    if a.fresh or not st_path.is_file():
        if dest.exists() and any(dest.iterdir()) and not st_path.is_file() and not (dest / STAMP).is_file():
            sys.exit(f'{dest} has files not made by these scripts; choose an empty folder')
        dest.mkdir(parents=True, exist_ok=True)
        for src in game.rglob('*'):
            rel = src.relative_to(game); d = dest / rel
            if src.is_dir(): d.mkdir(parents=True, exist_ok=True); continue
            if rel.as_posix() in ('0A', '1B'): continue
            if not d.exists(): d.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, d)   # real copies: synced
        print('full copy of 0A and 1B (one-time) ...')
        shutil.copyfile(game / '0A', dest / '0A'); shutil.copyfile(game / '1B', dest / '1B')
        state = {'appended': {}, 'modded': []}
    else:
        state = json.loads(st_path.read_text())
    _, dpacks, drows = read_dir(dest / '0A'); bi = len(dpacks) - 1; base = sum(p[1] for p in dpacks[:bi])
    assert [p[1] for p in dpacks[:bi]] == [p[1] for p in spacks[:bi]], 'dest packs differ from stock; use --fresh'
    want = {int(it['name_id'], 16): (it, data) for it, data in pk}
    row_w = {}; appended = state['appended']; written = 0
    with open(dest / '1B', 'r+b') as f:
        f.seek(0, 2); end = f.tell(); assert end == dpacks[bi][1] * align, '1B size disagrees with 0A; use --fresh'
        for nid, (it, data) in want.items():
            i = by_id[nid]; h = it['new_entry_sha256']
            if sha256_bytes(read_entry(dest, align, dpacks, drows[i][1], drows[i][2])) == h: continue
            if h in appended: start, nb = appended[h]
            else:
                start, nb = base + end // align, len(data) // align
                f.write(data); end += len(data); written += len(data); appended[h] = [start, nb]
            row_w[i] = (start, nb)
    dpacks[bi][1] = end // align
    for nid in state['modded']:
        if nid not in want:
            i = by_id[nid]; row_w[i] = (srows[i][1], srows[i][2])           # back to stock
    with open(dest / '0A', 'r+b') as f:
        f.seek(0x18 + 16 * bi); f.write(struct.pack('>I', dpacks[bi][1]))
        for i, (start, nb) in row_w.items():
            f.seek(0x18 + 16 * len(dpacks) + 12 * i + 4); f.write(struct.pack('>II', start, nb))
    _, p2, r2 = read_dir(dest / '0A')
    for nid in set(want) | set(state['modded']):
        i = by_id[nid]; got = sha256_bytes(read_entry(dest, align, p2, r2[i][1], r2[i][2]))
        exp = want[nid][0]['new_entry_sha256'] if nid in want else sha256_bytes(read_entry(game, align, spacks, srows[i][1], srows[i][2]))
        if got != exp: sys.exit(f'read-back failed for row {i}')
    state['modded'] = sorted(want); state['plan'] = plan.get('title'); state['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    st_path.write_text(json.dumps(state, indent=1))
    print(f'{plan.get("title")}: {len(row_w)} rows changed, {written / 1e6:.1f} MB appended to 1B '
          f'(1B now {end / 1e6:.0f} MB); everything read back OK.\n  {dest}')
    if plan.get('look_for'): print('look for: ' + plan['look_for'])


if __name__ == '__main__':
    main()
