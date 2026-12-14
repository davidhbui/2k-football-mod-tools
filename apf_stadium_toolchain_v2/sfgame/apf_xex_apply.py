#!/usr/bin/env python3
"""Put the Soldier Field surroundings patch into a build folder's default.xex, or put the stock one back.

    python apf_xex_apply.py --game "<source game>" --out "<build folder>" --xex default_soldier_surroundings.xex
    python apf_xex_apply.py --game "<source game>" --out "<build folder>" --restore

The patched file is the stock default.xex rewritten unencrypted with one uncompressed block and a single
instruction changed: 0x849D6898 `bne cr6,+0x64` -> `nop` in the surroundings chooser, so every stadium loads
its own exterior_<stadium key>_{dry,snow,night} set whoever the home team is (stock: only when the home team's
city is the stadium's city; otherwise the shared city / mountain / rural set).

Safety:
  * only the build folder is written; the source game folder is only read;
  * the source default.xex must be the known stock file (SHA-256 below), and the patched file must be the
    known patched file; anything else is refused and nothing is written;
  * --xex replaces the build folder's default.xex only if it is the stock file or already the patched file;
  * --restore copies the source's stock default.xex back (needed before an apf_stadium_build --reset, which
    refuses when default.xex differs in size from the source);
  * the result is re-read and its SHA-256 checked; a JSON report is written next to this script.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STOCK_SHA256 = "981a57143b0a665b2220f72366e1368c5374b91c77a22d93945439d51a2cd28f"
PATCHED_SHA256 = "dc56c82e52544b1cc103af0d57a7f6d7796a4a6c64c7a9e10aa05c7bf1a4e015"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--xex", type=Path)
    ap.add_argument("--restore", action="store_true")
    ap.add_argument("--report", type=Path)
    a = ap.parse_args(argv)
    rep = {"schema": "apf2k8_xex_apply/v1", "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    rpath = a.report or (HERE / "xex_apply_report.json")
    try:
        src = a.game / "default.xex"
        dst = a.out / "default.xex"
        if not src.is_file() or not dst.is_file():
            raise RuntimeError("default.xex missing in the source game or the build folder")
        s_src = sha(src)
        if s_src != STOCK_SHA256:
            raise RuntimeError(f"the source default.xex is not the expected stock file (SHA-256 {s_src}); nothing written")
        s_dst = sha(dst)
        rep["build_before"] = s_dst
        if a.restore:
            if s_dst == STOCK_SHA256:
                rep["status"] = "already stock"
                print("  default.xex is already the stock file")
                return 0
            shutil.copy2(src, dst)
            if sha(dst) != STOCK_SHA256:
                raise RuntimeError("restore check failed")
            rep["status"] = "restored stock"
            print("  stock default.xex put back")
            return 0
        if a.xex is None:
            raise RuntimeError("give --xex or --restore")
        if not a.xex.is_file():
            # the kit carries the patched file in 8 MB parts (<name>.part00, .part01, ...): join them first
            parts = sorted(a.xex.parent.glob(a.xex.name + ".part*"))
            if not parts:
                raise RuntimeError(f"{a.xex.name} (or its .partNN pieces) not found next to this script")
            tmpj = a.xex.with_name(a.xex.name + ".joining")
            with open(tmpj, "wb") as fo:
                for p_ in parts:
                    fo.write(p_.read_bytes())
            if sha(tmpj) != PATCHED_SHA256:
                tmpj.unlink()
                raise RuntimeError("the joined .partNN pieces do not give the expected patched file; nothing written")
            tmpj.replace(a.xex)
            rep["joined_parts"] = [p_.name for p_ in parts]
            print(f"  joined {len(parts)} parts into {a.xex.name}")
        s_new = sha(a.xex)
        if s_new != PATCHED_SHA256:
            raise RuntimeError(f"{a.xex.name} is not the expected patched file (SHA-256 {s_new}); nothing written")
        if s_dst == PATCHED_SHA256:
            rep["status"] = "already patched"
            print("  default.xex already has the surroundings patch")
            return 0
        if s_dst != STOCK_SHA256:
            raise RuntimeError("the build folder's default.xex is neither stock nor the known patched file; nothing written")
        tmp = dst.with_name("default.xex.new")
        shutil.copy2(a.xex, tmp)
        if sha(tmp) != PATCHED_SHA256:
            tmp.unlink()
            raise RuntimeError("copy check failed; nothing replaced")
        tmp.replace(dst)
        if sha(dst) != PATCHED_SHA256:
            raise RuntimeError("after-copy check failed")
        rep["status"] = "patched"
        print("  default.xex: surroundings patch in place (every stadium uses its own surroundings)")
        return 0
    except (RuntimeError, OSError) as exc:
        rep["status"] = "failed"
        rep["error"] = str(exc)
        print(f"FAILED: {exc}")
        return 1
    finally:
        try:
            rpath.write_text(json.dumps(rep, indent=1))
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
