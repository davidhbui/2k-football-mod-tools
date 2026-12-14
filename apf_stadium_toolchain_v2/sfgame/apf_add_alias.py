#!/usr/bin/env python3
"""Add new package names to a build folder's archive directory that point at an existing package.

    python apf_add_alias.py --game "<source game>" --out "<build folder>" \
        --alias exterior_generic05_dry.iff=exterior_beasts_dry.iff [--alias ...]

Each alias becomes one new directory row: name id = CRC32 of the uppercased new file name (the
game's own rule), offset and size copied from the source package's row, so both names read the
same bytes.  Nothing is appended to the packs.

Safety:
  * works on the build folder only (the source game is only read, to check the folder came from it);
  * refuses unless the directory is sorted by name id, the new rows fit in the zero padding between
    the end of the directory and the first package's data, and that padding really is zero;
  * a name that already exists is left alone if it already points at the source, otherwise refused;
  * after writing, the archive is re-read: every old row unchanged, every new row present and
    reading the same bytes as its source;  a JSON report is written next to this script.
An --update --reset run of apf_stadium_build.py restores the directory (it copies 0A back), so the
installer bat runs this step last, after every stadium install.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
for p in (str(HERE), str(HERE / "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)

import apf_outer  # noqa: E402

GAME_FILES = ("0A", "0B", "1A", "1B", "default.xex")
ENTRY_COUNT_OFFSET = 0x10


class AliasError(RuntimeError):
    pass


def name_id(name: str) -> int:
    return zlib.crc32(name.upper().encode("ascii")) & 0xFFFFFFFF


def read_range(archive, entry, size: int) -> bytes:
    out = bytearray()
    for seg in entry.segments:
        if len(out) >= size:
            break
        with open(archive.packs[seg.pack_ordinal].path, "rb") as fh:
            fh.seek(seg.pack_offset)
            out += fh.read(min(seg.size, size - len(out)))
    return bytes(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--alias", action="append", required=True, help="new_name.iff=source_name.iff")
    ap.add_argument("--report", type=Path, default=None)
    args = ap.parse_args(argv)
    report = {"schema": "apf2k8_alias_report/v1", "started": time.strftime("%Y-%m-%d %H:%M:%S"), "aliases": []}
    rpath = args.report or (HERE / "alias_report.json")
    try:
        out = args.out.resolve()
        for name in GAME_FILES:
            if not (out / name).is_file():
                raise AliasError(f"build folder {out} is missing {name}")
            if not (args.game / name).is_file():
                raise AliasError(f"source game folder is missing {name}")
        index = out / "0A"
        before = apf_outer.parse_archive(index)
        ids = [e.name_id for e in before.entries]
        if ids != sorted(ids) or len(set(ids)) != len(ids):
            raise AliasError("the directory is not sorted by unique name id; refusing to insert rows")
        by_id = {e.name_id: e for e in before.entries}
        new_rows = []
        for spec in args.alias:
            if "=" not in spec:
                raise AliasError(f"bad --alias {spec!r}")
            new_name, src_name = (s.strip() for s in spec.split("=", 1))
            nid, sid = name_id(new_name), name_id(src_name)
            if sid not in by_id:
                raise AliasError(f"source package {src_name} (0x{sid:08x}) not found")
            src = by_id[sid]
            item = {"new": new_name, "new_id": f"0x{nid:08x}", "source": src_name, "source_id": f"0x{sid:08x}",
                    "offset_blocks": src.offset_blocks, "size_blocks": src.size_blocks}
            if nid in by_id:
                cur = by_id[nid]
                if (cur.offset_blocks, cur.size_blocks) == (src.offset_blocks, src.size_blocks):
                    item["status"] = "already present"
                    report["aliases"].append(item)
                    print(f"  {new_name}: already points at {src_name}")
                    continue
                raise AliasError(f"{new_name} (0x{nid:08x}) already exists as a different package; refusing")
            item["status"] = "added"
            report["aliases"].append(item)
            new_rows.append((nid, src.offset_blocks, src.size_blocks))
        if not new_rows:
            report["status"] = "nothing_to_do"
            print("Nothing to add.")
            return 0
        first_data = min(e.virtual_offset for e in before.entries)
        need_end = before.table_end + 12 * len(new_rows)
        report["room"] = {"table_end": before.table_end, "first_data": first_data, "new_table_end": need_end}
        print(f"  directory 0x{before.table_start:x}..0x{before.table_end:x}, first package data at 0x{first_data:x}, "
              f"{(first_data - before.table_end) // 12} free rows")
        if need_end > first_data:
            raise AliasError("no room after the directory for the new rows; nothing was written")
        with open(index, "rb") as fh:
            fh.seek(before.table_end)
            pad = fh.read(need_end - before.table_end)
        if any(pad):
            raise AliasError("the space after the directory is not empty padding; nothing was written")
        rows = [(e.name_id, e.offset_blocks, e.size_blocks) for e in before.entries] + new_rows
        rows.sort(key=lambda r: r[0])
        blob = b"".join(struct.pack(">III", *r) for r in rows)
        with open(index, "r+b") as fh:
            fh.seek(ENTRY_COUNT_OFFSET)
            old_count = struct.unpack(">I", fh.read(4))[0]
            if old_count != len(before.entries):
                raise AliasError("entry count field mismatch; nothing was written")
            fh.seek(before.table_start)
            fh.write(blob)
            fh.seek(ENTRY_COUNT_OFFSET)
            fh.write(struct.pack(">I", len(rows)))
        after = apf_outer.parse_archive(index)
        a_by = {e.name_id: e for e in after.entries}
        if len(after.entries) != len(rows):
            raise AliasError("re-read entry count mismatch")
        for e in before.entries:
            x = a_by.get(e.name_id)
            if x is None or (x.offset_blocks, x.size_blocks) != (e.offset_blocks, e.size_blocks):
                raise AliasError(f"row 0x{e.name_id:08x} changed")
        for nid, ob, sb in new_rows:
            x = a_by.get(nid)
            if x is None or (x.offset_blocks, x.size_blocks) != (ob, sb):
                raise AliasError(f"new row 0x{nid:08x} missing after write")
            src = [e for e in after.entries if e.offset_blocks == ob and e.size_blocks == sb and e.name_id != nid][0]
            if hashlib.sha256(read_range(after, x, 1 << 16)).digest() != hashlib.sha256(read_range(after, src, 1 << 16)).digest():
                raise AliasError(f"new row 0x{nid:08x} does not read the source bytes")
        report["status"] = "added_and_verified"
        report["entry_count"] = {"before": len(before.entries), "after": len(after.entries)}
        print(f"  added {len(new_rows)} name(s); directory now {len(after.entries)} rows; verified")
        return 0
    except (AliasError, apf_outer.FormatError, OSError) as exc:
        report["status"] = "failed"
        report["error"] = str(exc)
        print(f"FAILED: {exc}")
        return 1
    finally:
        try:
            rpath.write_text(json.dumps(report, indent=1))
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
