#!/usr/bin/env python3
"""Rebuild an APF 2K8 package with same-length part swaps (builder side; runs where the toolchain runs).

A package is: IFF header (block descriptors + file table) | stored blocks (H7A-compressed or raw) | name footer.
Each inner file part lives at (block, offset, length) inside a decoded block.  We splice new bytes over parts of
the SAME length, recompress only the blocks that changed (greedy H7A, same shift and codec field as retail), and
re-lay the blocks back to back after the unchanged header.  The result may be longer than the retail allocation,
so it is installed by appending it to 1B and repointing its directory row (apf_pkg_install.py).

    from apf_pkg_build import build_package
    pkg, report = build_package(game_0a, 'stadium_federals_day.iff', {('stadium', 'SCNE', 0): new_part0})
"""
from __future__ import annotations

import hashlib
import os
import struct
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_TOOLS = HERE.parents[1] / 'tools'
sys.path.insert(0, str(REPO_TOOLS))
import datetime as _dt
if not hasattr(_dt, 'UTC'):
    _dt.UTC = _dt.timezone.utc
import apf_inner   # noqa: E402
import apf_outer   # noqa: E402

H7A = os.environ.get('APF_H7A_BIN', '/tmp/gs/bin/h7a')
H7A_SRC = REPO_TOOLS / 'apf_h7a_optimal.c'


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def name_id(name: str) -> int:
    return zlib.crc32(name.upper().encode()) & 0xFFFFFFFF


def _h7a_bin() -> str:
    if not os.path.exists(H7A):
        os.makedirs(os.path.dirname(H7A), exist_ok=True)
        subprocess.run(['gcc', '-O2', '-o', H7A, str(H7A_SRC)], check=True)
    return H7A


def compress(raw: bytes, shift: int) -> bytes:
    r = subprocess.run([_h7a_bin(), str(shift), '--greedy', '32'], input=raw, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f'h7a encoder failed ({r.returncode}): {r.stderr[:200]!r}')
    out = r.stdout
    if apf_inner.decompress_h7a(out, len(raw), shift) != raw:
        raise RuntimeError('H7A round trip failed')
    return out


def open_entry(index_0a: Path, package_name: str):
    arc = apf_outer.parse_archive(Path(index_0a))
    nid = name_id(package_name)
    hits = [e for e in arc.entries if e.name_id == nid]
    if len(hits) != 1:
        raise KeyError(f'{package_name}: {len(hits)} directory rows with id 0x{nid:08x}')
    return arc, hits[0]


def read_source(index_0a: Path, package_name: str):
    """(entry, record, entry_bytes, decoded blocks) for one package of the source game."""
    arc, e = open_entry(index_0a, package_name)
    with apf_inner.ArchiveReader(arc) as rd:
        rec = apf_inner.parse_iff(rd, e, strict_footer=False)
        raw = rd.read(e, 0, e.size)
        blocks = [apf_inner.decode_block(rd, rec, i, 1 << 30) for i in range(len(rec.blocks))]
    return e, rec, raw, blocks


def part_location(rec, inner_name: str, inner_type: str, part: int):
    hits = [f for f in rec.files if (f.name or '') == inner_name and (f.type_name or '') == inner_type]
    if len(hits) != 1:
        raise KeyError(f'{inner_name}.{inner_type}: {len(hits)} matches')
    p = hits[0].parts[part]
    return p.block_index, p.offset, p.length


def extract_part(index_0a: Path, package_name: str, inner_name: str, inner_type: str, part: int) -> bytes:
    _, rec, _, blocks = read_source(index_0a, package_name)
    b, o, n = part_location(rec, inner_name, inner_type, part)
    return blocks[b][o:o + n]


def build_package(index_0a: Path, package_name: str, swaps: dict) -> tuple[bytes, dict]:
    """swaps: {(inner_name, inner_type, part_index): new_bytes}.  Returns (package bytes, report)."""
    e, rec, raw, blocks = read_source(index_0a, package_name)
    new_blocks = [bytearray(b) for b in blocks]
    changed = set()
    rep = {'package': package_name, 'name_id': f'0x{e.name_id:08x}', 'source_row': e.table_index,
           'source_entry_size': e.size, 'source_entry_sha256': sha(raw), 'parts': []}
    for (nm, ty, k), data in swaps.items():
        b, o, n = part_location(rec, nm, ty, k)
        if len(data) != n:
            raise ValueError(f'{nm}.{ty} part {k}: new length {len(data)} != {n}')
        old = bytes(new_blocks[b][o:o + n])
        if old != data:
            new_blocks[b][o:o + n] = data
            changed.add(b)
        rep['parts'].append({'inner': f'{nm}.{ty}', 'part': k, 'block': b, 'offset': o, 'length': n,
                             'source_sha256': sha(old), 'new_sha256': sha(data), 'changed': old != data})
    stored = []
    for i, blk in enumerate(rec.blocks):
        src = raw[blk.start_offset:blk.start_offset + blk.stored_length]
        if i not in changed:
            stored.append(src)
            continue
        data = bytes(new_blocks[i])
        if blk.is_compressed:
            w = blk.wrapper
            body = compress(data, w.shift)
            stored.append(struct.pack('>5I', apf_inner.H7A_MAGIC, len(data), apf_inner.H7A_HEADER_SIZE + len(body),
                                      w.unknown, w.shift) + body)
        else:
            stored.append(data)
    header = bytearray(raw[:rec.header_size])
    cursor = rec.header_size
    for i, (blk, st) in enumerate(zip(rec.blocks, stored)):
        o = apf_inner.IFF_HEADER_SIZE + i * apf_inner.IFF_BLOCK_SIZE
        struct.pack_into('>8I', header, o, blk.name_hash, blk.type_hash, blk.unknown_08, blk.uncompressed_length,
                         blk.unknown_10, cursor, len(st) if blk.is_compressed else blk.uncompressed_length, blk.indexed)
        cursor += len(st)
    body = b''.join(stored)
    new_len = rec.header_size + len(body)
    struct.pack_into('>I', header, 0x08, new_len)
    if rec.footer is None:
        raise ValueError('package without a name footer is not supported')
    footer = raw[rec.file_length:rec.file_length + 8 + rec.footer.payload_size]
    pkg = bytes(header) + body + footer
    pad = (-len(pkg)) % 2048
    pkg += bytes(pad)
    rep.update({'changed_blocks': sorted(changed), 'new_file_length': new_len, 'new_entry_size': len(pkg),
                'new_entry_sha256': sha(pkg)})
    return pkg, rep


def verify_package(pkg: bytes, index_0a: Path, package_name: str, swaps: dict) -> None:
    """Parse the rebuilt package in isolation and check every part reads back as intended."""
    import tempfile
    e, rec0, _, blocks0 = read_source(index_0a, package_name)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # a one-entry archive: 0A header + directory row + the package as pack '0A' data
        align = 2048
        head = struct.pack('>6I', apf_outer.MAGIC, align, 1, 0, 1, 0)
        name = '0A'.encode('utf-16-be').ljust(8, b'\0')
        hdr_len = len(head) + 16 + 12
        start = (hdr_len + align - 1) // align
        total_blocks = start + len(pkg) // align
        blob = head + struct.pack('>II8s', total_blocks, 0, name) + struct.pack('>III', e.name_id, start, len(pkg) // align)
        blob = blob.ljust(start * align, b'\0') + pkg
        (td / '0A').write_bytes(blob)
        arc = apf_outer.parse_archive(td / '0A')
        with apf_inner.ArchiveReader(arc) as rd:
            rec = apf_inner.parse_iff(rd, arc.entries[0], strict_footer=True)
            blocks = [apf_inner.decode_block(rd, rec, i, 1 << 30) for i in range(len(rec.blocks))]
    assert len(rec.files) == len(rec0.files)
    for f0, f in zip(rec0.files, rec.files):
        assert (f0.name, f0.type_name, [tuple(vars(p).values()) if hasattr(p, '__dict__') else tuple(p) for p in f0.parts]) == \
               (f.name, f.type_name, [tuple(vars(p).values()) if hasattr(p, '__dict__') else tuple(p) for p in f.parts])
        for k, p in enumerate(f.parts):
            got = blocks[p.block_index][p.offset:p.offset + p.length]
            want = swaps.get((f.name, f.type_name, k), blocks0[p.block_index][p.offset:p.offset + p.length])
            assert got == want, (f.name, f.type_name, k)
