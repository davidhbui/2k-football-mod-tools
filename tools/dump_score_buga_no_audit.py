#!/usr/bin/env python3
"""Render the CURRENT retail score_buga frame art directly from pack0,
bypassing the full scorebug_presentation_audit.json pipeline entirely.

We already know from nfl_scorebug_png_import.py's hardcoded NFL_TARGETS/
`expected` tuple exactly where this texture lives: outer archive entry 346,
chunk index 53 within that entry, P8 format, 64x64. This reads that one
chunk straight out of your extracted vc_53450030/0 and writes a PNG.

Usage (run from the repo's tools/ directory, or put tools/ on PYTHONPATH):
    python3 dump_score_buga_no_audit.py \
        --index "/Users/davidbui/.cache/2k5-mod-studio/<hash>/extracted/ESPN NFL 2K5 (USA)/vc_53450030/0" \
        --out score_buga_current.png
"""
from __future__ import annotations
import argparse
from pathlib import Path

from nfl_outer import parse_archive, read_entry_range
from nfl_txtr import parse_chunks, decode_chunk, parse_texture, texture_to_rgba, write_png

OUTER_INDEX = 346
CHUNK_INDEX = 53
EXPECTED_NAME = "score_buga"
EXPECTED_WIDTH = 64
EXPECTED_HEIGHT = 64


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, required=True,
                         help="path to the extracted vc_53450030/0 pack file")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    archive = parse_archive(args.index)
    entry = archive.entries[OUTER_INDEX]
    whole_entry = read_entry_range(archive, entry, 0, entry.size)

    chunks = parse_chunks(whole_entry, allow_trailing=True)
    chunk = chunks[CHUNK_INDEX]
    print(f"chunk {chunk.index}: kind={chunk.kind} stored={chunk.stored_size} "
          f"system={chunk.system_bytes} video={chunk.video_bytes}")

    decoded, info = decode_chunk(whole_entry, chunk)
    texture = parse_texture(decoded, chunk)
    print(f"texture: name={texture.name!r} format={texture.format_name} "
          f"{texture.width}x{texture.height} mips={texture.mip_levels}")

    if texture.name != EXPECTED_NAME or (texture.width, texture.height) != \
            (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        print("WARNING: this doesn't match the expected score_buga identity -- "
              "stopping before writing anything.")
        return 1

    rgba = texture_to_rgba(decoded, chunk, texture)
    write_png(args.out, texture.width, texture.height, rgba)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
