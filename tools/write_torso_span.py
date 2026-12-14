#!/usr/bin/env python3
"""Write ONE flat jersey PNG into a package's torso (TSET chunk 1) on a COPY of the disc.

Why this exists: the stock jersey workflow insists on a pre-generated, hash-pinned
compatibility report (reports/assets/...) that a plain git checkout does not contain.
This script builds that one target straight from the disc's own entry table and the
cached resource inventory, then reuses the SAME proved importer
(nfl_jersey_tset_png_import.import_png: mips, palette ladder, VC-LZ fixed-span fit) and
the SAME disc writer the bump-map tool uses.  It writes only the exact retail span and
refuses unless the bytes already there equal the retail template.

Run from the repo root:
    $PY tools/write_torso_span.py \
        --disc ~/Downloads/2k5_ne_bump_test.iso --team 16 --side H --variant 0 \
        --index "<cache>/extracted/ESPN NFL 2K5 (USA)/vc_53450030/0" \
        --inventory "<cache>/indexes/nfl2k5_resource_chunks_v2.json" \
        --png ~/Downloads/ne_home_torso_flat.png [--dry-run]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from nfl_outer import parse_archive  # noqa: E402
from nfl_txtr import HEADER  # noqa: E402
import nfl_jersey_tset_png_import as imp  # noqa: E402
from nfl_jersey_tset_targets import JerseyTarget  # noqa: E402
from nfl_uniform_inventory import (  # noqa: E402
    inventory_chunk_rows, inventory_record, load_inventory_document,
    logical_name_candidates, read_and_validate_span,
)
from mod_editor.core import nfl2k5_bump_texture_writer as bump  # noqa: E402

CHUNK_INDEX = 1  # jersey TSET (jersey00 + jersey00_mud)


def find_outer(index: Path, team: str, side: str, variant: int) -> int:
    archive = parse_archive(index)
    names = logical_name_candidates()
    hits = []
    for entry in archive.entries:
        logical = names.get(entry.name_id)
        if (logical is not None and logical.asset_code == team
                and logical.side_code == side and logical.variant_id == variant):
            hits.append(entry.table_index)
    if len(hits) != 1:
        raise SystemExit(f"{team}{side}{variant}: expected exactly one package, found {hits}")
    return hits[0]


def build_target(index: Path, inventory: Path, outer: int) -> JerseyTarget:
    archive = parse_archive(index)
    entry = archive.entries[outer]
    logical = logical_name_candidates().get(entry.name_id)
    if logical is None:
        raise SystemExit(f"outer {outer}: no logical uniform name")
    inv = load_inventory_document(inventory)
    rows = inventory_chunk_rows(inv, outer, CHUNK_INDEX)
    if len(rows) != 1:
        raise SystemExit(f"outer {outer}: inventory has {len(rows)} rows for chunk {CHUNK_INDEX}")
    record, span, decoded, info = read_and_validate_span(archive, rows[0])
    if record.kind != "TSET":
        raise SystemExit(f"outer {outer} chunk {CHUNK_INDEX} is {record.kind}, not TSET")
    seg = entry.segments[0]
    if len(entry.segments) != 1:
        raise SystemExit("package crosses a pack extent; not supported here")
    pack_offset = seg.pack_offset + record.chunk_offset
    return JerseyTarget(
        asset_code=logical.asset_code, side=logical.side_code, variant=logical.variant_id,
        logical_name=logical.name, outer_index=outer, outer_id=entry.name_id,
        outer_size=entry.size, chunk_index=CHUNK_INDEX, chunk_offset=record.chunk_offset,
        stored_size=record.stored_size, span_size=len(span), system_bytes=record.word_08,
        video_bytes=record.word_0c, decoded_size=len(decoded),
        compression_magic=record.word_10, overlap_scratch_bytes=record.word_14,
        stream_tag=int.from_bytes(span[HEADER.size + 4:HEADER.size + 8], "little"),
        offset_bits=span[HEADER.size + 8], span_sha256=imp.sha256_bytes(span),
        decoded_sha256=imp.sha256_bytes(decoded),
        lz_consumed_bytes=info.consumed_bytes,
        lz_unused_bytes=record.stored_size - info.consumed_bytes,
        layout_signature_sha256="", pack_name=seg.pack_name, pack_ordinal=seg.pack_ordinal,
        pack_offset=pack_offset, xiso_pack_path="", xiso_pack_sector=0,
        xiso_pack_byte_offset=0, xiso_pack_size=0, xiso_pack_sha256="",
        xiso_absolute_span_offset=0,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--disc", required=True, type=Path, help="EXISTING copy to modify in place")
    ap.add_argument("--outer", type=int, help="package number (or use --team/--side/--variant)")
    ap.add_argument("--team")
    ap.add_argument("--side", choices=("H", "A"))
    ap.add_argument("--variant", type=int, default=0)
    ap.add_argument("--index", required=True, type=Path)
    ap.add_argument("--inventory", required=True, type=Path)
    ap.add_argument("--png", required=True, type=Path, help="flat torso diffuse, 512x256")
    ap.add_argument("--mud-mode", default="darken_60", choices=("identity", "darken_60", "wet_93"))
    ap.add_argument("--allow-modified", action="store_true",
                    help="the disc already carries a mod (e.g. SOFTDRINK): accept any torso whose "
                         "wrapper geometry matches retail instead of requiring retail bytes")
    ap.add_argument("--bump-png", type=Path, help="also write this normal map into bump_jersey of the same package")
    ap.add_argument("--bump-source", type=Path, help="retail ISO (read-only) the bump writer uses as its layout source")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    outer = a.outer
    if outer is None:
        if not (a.team and a.side):
            raise SystemExit("give --outer, or --team and --side")
        outer = find_outer(a.index, a.team, a.side, a.variant)
    if bool(a.bump_png) != bool(a.bump_source):
        raise SystemExit("--bump-png and --bump-source go together")

    target = build_target(a.index, a.inventory, outer)
    print(f"target {target.selector} ({target.logical_name}) outer={outer} "
          f"stored={target.stored_size} span={target.span_size}")

    # Hand the importer our constructed target instead of the pinned report.
    imp.select_target = lambda code, side, variant, path=None: (Path("(derived)"), {}, b"", target)
    rebuilt, _previews, report = imp.import_png(
        a.index, a.inventory, Path("(derived)"), target, a.png, None, a.mud_mode)
    q = report["quantization"]
    print(f"fit OK: palette={q['clean_palette_entries']} entries, reduced={q['palette_was_reduced']}, "
          f"attempts={q['palette_fit_attempts']}")

    template = imp.read_and_validate_span(parse_archive(a.index),
        inventory_chunk_rows(load_inventory_document(a.inventory), outer, CHUNK_INDEX)[0])[1]
    with bump._Image.open(a.disc, writable=not a.dry_run) as image:
        idx = bump._parsed_index(image)
        entry, _ordinal = bump._entry_for(idx, outer)
        extents = idx.sub_extents(entry, target.chunk_offset, target.span_size)
        current = image.read_segments(extents)
        if current == template:
            state = "retail"
        elif (a.allow_modified and len(current) == len(template)
              and HEADER.unpack_from(current)[:5] == HEADER.unpack_from(template)[:5]):
            state = "already modified (wrapper geometry matches retail)"
        else:
            raise SystemExit("disc bytes at this span are not retail"
                             + ("" if a.allow_modified else " (add --allow-modified for a modded disc)")
                             + " or the wrapper geometry differs; refusing")
        print(f"disc torso span is {state}")
        if a.dry_run:
            print("dry run: nothing written")
            return 0
        image.write_segments(extents, rebuilt)
        if image.read_segments(extents) != rebuilt:
            raise SystemExit("readback mismatch after write")
    print(f"wrote torso {len(rebuilt)} bytes into {a.disc} and verified readback")

    if a.bump_png:
        result = bump.import_bump(a.bump_source, a.disc, outer, "bump_jersey", a.bump_png)
        print(f"wrote bump_jersey: {result['changed_byte_count']} bytes changed, "
              f"readback ok={result['post_write_readback_matches']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
