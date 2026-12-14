#!/usr/bin/env python3
"""Install rebuilt APF 2K8 packages into a NEW game folder (Windows / macOS / Linux, Python 3.8+, stdlib only).

    python apf_pkg_install.py --game "D:\\APF\\game" --out "D:\\APF\\game-gillette" --plan gillette_GS1_plan.json

What it does (the method from the PC-port notes, section 6.4):
  * the source game folder is only read;
  * the output folder gets hard links to every source file (copies if links aren't possible), except 0A and 1B,
    which are real copies;
  * each package in the plan is appended to the end of the copied 1B (2048-byte aligned), and its directory row in
    the copied 0A is repointed (start block, block count); 1B's block count in 0A grows to match;
  * before anything is written, every replaced row in the SOURCE must hold the exact bytes the plan was built from
    (SHA-256), so a different game version or an already-modded row is refused;
  * afterwards the output 0A is re-read and every replaced row must read back as the planned package (SHA-256).

Run it again with the same --out to rebuild that folder from the source (only a folder this script made).
Point Xenia or APF Native (--game_data_root) at the output folder.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import sys
import time
from pathlib import Path

MAGIC = 0xAA00B3BF
STAMP = '.apf_pkg_install.json'


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read_dir(index: Path):
    with open(index, 'rb') as f:
        head = f.read(0x18)
        magic, align, npack, r0c, nent, r14 = struct.unpack('>6I', head)
        if magic != MAGIC:
            raise SystemExit(f'{index}: not an APF 2K8 0A (magic 0x{magic:08x})')
        packs = []
        for i in range(npack):
            blocks, res, raw = struct.unpack('>II8s', f.read(16))
            packs.append([raw.decode('utf-16-be').rstrip('\0'), blocks])
        rows = [list(struct.unpack('>III', f.read(12))) for _ in range(nent)]
    return align, packs, rows


def read_entry(folder: Path, align: int, packs, start_block: int, nblocks: int) -> bytes:
    """Read nblocks*align bytes at global block start_block, across pack files."""
    want_lo, want_hi = start_block * align, (start_block + nblocks) * align
    out = bytearray()
    vstart = 0
    for name, blocks in packs:
        vend = vstart + blocks * align
        lo, hi = max(want_lo, vstart), min(want_hi, vend)
        if lo < hi:
            with open(folder / name, 'rb') as f:
                f.seek(lo - vstart)
                out += f.read(hi - lo)
        vstart = vend
    if len(out) != want_hi - want_lo:
        raise SystemExit('directory row points outside the archive')
    return bytes(out)


def link_or_copy(src: Path, dst: Path) -> str:
    try:
        os.link(src, dst)
        return 'link'
    except OSError:
        shutil.copy2(src, dst)
        return 'copy'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--game', type=Path, required=True, help='source game folder (0A 0B 1A 1B ...), only read')
    ap.add_argument('--out', type=Path, required=True, help='new game folder to create')
    ap.add_argument('--plan', type=Path, required=True)
    a = ap.parse_args(argv)
    plan = json.loads(a.plan.read_text())
    kit = a.plan.resolve().parent
    game, out = a.game.resolve(), a.out.resolve()
    if game == out:
        raise SystemExit('--out must be a different folder from --game')
    for n in ('0A', '0B', '1A', '1B'):
        if not (game / n).is_file():
            raise SystemExit(f'{game}: missing {n}')
    print(f'plan: {plan.get("title", a.plan.name)}')

    # 1. packages present and intact
    pkgs = []
    for it in plan['packages']:
        p = kit / it['package_file']
        if not p.is_file():
            parts = sorted(kit.glob(it['package_file'] + '.part*'))
            if not parts:
                raise SystemExit(f'missing {p.name}')
            data = b''.join(x.read_bytes() for x in parts)
        else:
            data = p.read_bytes()
        if sha256_bytes(data) != it['new_entry_sha256'] or len(data) % 2048:
            raise SystemExit(f'{it["package_file"]}: corrupt (SHA-256 / size mismatch)')
        pkgs.append((it, data))

    # 2. source rows must hold the bytes the plan was built from
    align, packs, rows = read_dir(game / '0A')
    if [p[0] for p in packs][-1] != '1B':
        raise SystemExit('unexpected pack layout (last pack is not 1B)')
    by_id = {r[0]: i for i, r in enumerate(rows)}
    for it, _ in pkgs:
        nid = int(it['name_id'], 16)
        if nid not in by_id:
            raise SystemExit(f'{it["package"]}: no directory row in the source 0A')
        r = rows[by_id[nid]]
        src = read_entry(game, align, packs, r[1], r[2])
        if sha256_bytes(src) != it['source_entry_sha256']:
            raise SystemExit(f'{it["package"]}: the source row is not the expected retail package '
                             f'(already modded, or a different game version). Nothing was written.')
    print('source rows verified')

    # 3. output folder
    if out.exists():
        st = out / STAMP
        if not st.is_file():
            raise SystemExit(f'{out} exists and was not made by this script; choose a new --out')
        print('rebuilding existing output folder')
        for n in ('0A', '1B'):
            if (out / n).exists():
                (out / n).unlink()
    out.mkdir(parents=True, exist_ok=True)
    how = {}
    for src in game.rglob('*'):
        rel = src.relative_to(game)
        dst = out / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
            continue
        if rel.as_posix() in ('0A', '1B', STAMP) or dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        m = link_or_copy(src, dst)
        how[m] = how.get(m, 0) + 1
    print(f'other files: {how}')
    print('copying 0A and 1B ...')
    shutil.copyfile(game / '0A', out / '0A')
    shutil.copyfile(game / '1B', out / '1B')

    # 4. append packages to 1B, repoint rows
    b_index = len(packs) - 1
    base_block = sum(p[1] for p in packs[:b_index])
    with open(out / '1B', 'r+b') as f:
        f.seek(0, 2)
        end = f.tell()
        if end != packs[b_index][1] * align:
            raise SystemExit('1B size does not match its declared block count')
        placed = []
        for it, data in pkgs:
            start = base_block + end // align
            f.write(data)
            end += len(data)
            placed.append((it, start, len(data) // align))
    packs[b_index][1] = end // align
    with open(out / '0A', 'r+b') as f:
        f.seek(0x18 + 16 * b_index)
        f.write(struct.pack('>I', packs[b_index][1]))
        for it, start, nb in placed:
            i = by_id[int(it['name_id'], 16)]
            f.seek(0x18 + 16 * len(packs) + 12 * i + 4)
            f.write(struct.pack('>II', start, nb))
            print(f'  {it["package"]}: row {i} -> block {start}, {nb} blocks')

    # 5. read back
    align2, packs2, rows2 = read_dir(out / '0A')
    for it, data in pkgs:
        r = rows2[by_id[int(it['name_id'], 16)]]
        if sha256_bytes(read_entry(out, align2, packs2, r[1], r[2])) != it['new_entry_sha256']:
            raise SystemExit(f'read-back failed for {it["package"]}')
    (out / STAMP).write_text(json.dumps({'plan': plan.get('title'), 'source': str(game),
                                         'installed': time.strftime('%Y-%m-%d %H:%M:%S'),
                                         'rows': [it['package'] for it, _ in pkgs]}, indent=1))
    print(f'done: {len(pkgs)} packages installed and read back. Point Xenia / APF Native at:\n  {out}')
    if plan.get('look_for'):
        print('look for: ' + plan['look_for'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
