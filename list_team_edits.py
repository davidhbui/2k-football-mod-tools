#!/usr/bin/env python3
"""List every SOFTDRINK-2K28 league-project edit for one team code.

Usage:
    python3 list_team_edits.py /path/to/softdrink_assets 16
"""
import json
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit("usage: list_team_edits.py ASSETS_DIR TEAM_CODE")
    assets_dir = Path(sys.argv[1]).expanduser()
    team_code = sys.argv[2]

    project_path = assets_dir / "assets/documents/league-project.json"
    doc = json.loads(project_path.read_text(encoding="utf-8"))

    team_edits = [e for e in doc["edits"] if e.get("asset_code") == team_code]
    def order_value(edit: dict) -> int:
        for field in ("digit", "variant", "style"):
            value = edit.get(field)
            if value is not None:
                return value
        return 0

    team_edits.sort(key=lambda e: (e["kind"], e.get("side") or "", order_value(e)))

    print(f"{len(team_edits)} edit(s) for team code {team_code}\n")
    for edit in team_edits:
        relative = (edit.get("clean_png") or edit.get("png") or "?").replace("@pack/", "")
        full_path = assets_dir / relative
        extra = []
        if "family" in edit:
            extra.append(edit["family"])
        if "digit" in edit:
            extra.append(f"digit={edit['digit']}")
        if "side" in edit:
            extra.append(f"side={edit['side']}")
        if "variant" in edit and edit.get("kind") != "live_number_nameplate":
            extra.append(f"variant={edit['variant']}")
        exists = "OK" if full_path.is_file() else "MISSING"
        print(f"{edit['kind']:<24} {' '.join(extra):<28} [{exists}] {full_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
