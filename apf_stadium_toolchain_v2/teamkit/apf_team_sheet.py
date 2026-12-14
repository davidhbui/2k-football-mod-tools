#!/usr/bin/env python3
"""APF 2K8 team rosters as spreadsheets (CSV): export a team, edit it in Excel/Numbers/Sheets, import it back.

  export ROSTER TEAM -o team.csv          one row per roster slot (42), every player field + first/last name
  import ROSTER team.csv -o NEW.ROS        write the edits into a NEW roster file (source never modified)
  teams  ROSTER                            list teams (slot, name, players)

TEAM is a slot number (0-39) or a team name.  To put a real player on a team, overwrite one of its 42 rows: the
row's player_index says which player record it is; change names, number, position, ratings, equipment, etc.
Only cells you change are written; every other byte of the roster is kept and checked.

Positions are written as QB/K/P/WR/CB/FS/SS/HB/FB/TE/OLB/ILB/C/G/T/DT/DE (numbers also accepted).

Names: a new name that fits the old one's space (and is not shared with another player) is written in place;
otherwise it is stored in the roster's unused string space and the player's name pointer is moved to it.
"""
import argparse, csv, struct, sys, os, datetime, hashlib
from pathlib import Path
if not hasattr(datetime, 'UTC'): datetime.UTC = datetime.timezone.utc
HERE = Path(__file__).resolve().parent
for p in (HERE.parents[1], HERE.parents[1] / 'tools'):
    if str(p) not in sys.path: sys.path.insert(0, str(p))
import mod_editor.apf_studio.save_roster_players as S   # noqa: E402  (field table + team membership layout)
import apf_team_kit as K                                   # noqa: E402

F = {f.field_id: f for f in S.FIELDS}
TEXT = {'first_name': 0x4, 'last_name': 0x0}
POOL_END = 0x258000              # header dword: end of the save's string/data area
FIRST_COLS = ['slot', 'player_index', 'first_name', 'last_name']
POS = ['QB', 'K', 'P', 'WR', 'CB', 'FS', 'SS', 'HB', 'FB', 'TE', 'OLB', 'ILB', 'C', 'G', 'T', 'DT', 'DE']


def show(k, v): return POS[v] if k == 'position' and v < len(POS) else v


def parse(k, x):
    x = str(x).strip()
    if k == 'position' and x.upper() in POS: return POS.index(x.upper())
    return int(float(x))


def order():
    cat = ['identity', 'depth_chart', 'tier', 'appearance', 'equipment', 'ability_style', 'base_rating', 'ability']
    return sorted(F, key=lambda k: (cat.index(F[k].category) if F[k].category in cat else 99, list(F).index(k)))


def rel(d, o): return o + struct.unpack_from('>i', d, o)[0] - 1


def read_text(d, t):
    e = t
    while d[e:e + 2] != b'\0\0':
        e += 2
        if e - t > 200: raise ValueError(f'unterminated text at {t:#x}')
    return d[t:e].decode('utf-16-be'), e + 2 - t


def text_refs(d, ps):
    """all player text pointer targets (any field), for sharing checks"""
    from collections import Counter
    c = Counter()
    for p in range(S.PLAYER_COUNT):
        for fo in (0x0, 0x4) + tuple(range(0x118, 0x14C, 4)):
            o = ps + p * S.PLAYER_STRIDE + fo
            if struct.unpack_from('>i', d, o)[0] != 0: c[rel(d, o)] += 1
    return c


def free_start(d):
    e = POOL_END
    while d[e - 1] == 0: e -= 1
    return (e + 16) & ~15                                   # first 16-aligned byte after the last used one, with a gap


def members(d, team):
    ps, ts, mem = S._layout(d)
    return ps, sorted([m for m in mem if m.team_index == team], key=lambda m: m.roster_slot)


def export(d, team, out):
    ps, mem = members(d, team); cols = FIRST_COLS + order()
    with open(out, 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.writer(fh); w.writerow(cols)
        for m in mem:
            o = ps + m.player_index * S.PLAYER_STRIDE; rec = d[o:o + S.PLAYER_STRIDE]
            row = [m.roster_slot, m.player_index] + [read_text(d, rel(d, o + TEXT[k]))[0] for k in ('first_name', 'last_name')]
            w.writerow(row + [show(k, F[k].decode(rec)) for k in cols[4:]])
    return len(mem)


def do_import(d, team, rows):
    ps, mem = members(d, team); by_idx = {m.player_index: m for m in mem}
    out = bytearray(d); refs = text_refs(d, ps); free = free_start(d); allowed = set(); log = []
    for r in rows:
        pi = int(r['player_index'])
        if pi not in by_idx: sys.exit(f'row slot {r.get("slot")}: player_index {pi} is not on this team')
        o = ps + pi * S.PLAYER_STRIDE; rec = bytearray(out[o:o + S.PLAYER_STRIDE]); changed = []
        for k in order():
            if k not in r or r[k] in ('', None): continue
            v = parse(k, r[k]); old = F[k].decode(rec)
            if v == old: continue
            F[k].encode_into(rec, F[k].validate(v)); changed.append(f'{k} {old}->{v}')
        for b in range(S.PLAYER_STRIDE):
            if rec[b] != out[o + b]: allowed.add(o + b)
        out[o:o + S.PLAYER_STRIDE] = rec
        for k, fo in TEXT.items():
            new = (r.get(k) or '').strip()
            ptr = o + fo; t = rel(out, ptr); old, space = read_text(out, t)
            if not new or new == old: continue
            enc = new.encode('utf-16-be') + b'\0\0'
            if len(enc) <= space and refs[t] == 1:                         # in place
                out[t:t + space] = enc + b'\0' * (space - len(enc)); allowed.update(range(t, t + space))
                changed.append(f'{k} {old!r}->{new!r}')
            else:                                                          # new allocation in free string space
                t2 = free; free = (free + len(enc) + 1) & ~1
                if free > POOL_END - 64: sys.exit('out of free string space')
                assert not any(out[t2:t2 + len(enc)])
                out[t2:t2 + len(enc)] = enc; allowed.update(range(t2, t2 + len(enc)))
                out[ptr:ptr + 4] = struct.pack('>i', t2 - ptr + 1); allowed.update(range(ptr, ptr + 4))
                assert rel(out, ptr) == t2; refs[t] -= 1
                changed.append(f'{k} {old!r}->{new!r} (new space)')
        if changed: log.append((r.get('slot'), pi, changed))
    out = bytes(out)
    bad = [i for i in range(len(d)) if d[i] != out[i] and i not in allowed]
    assert not bad, f'unexpected byte changes at {[hex(x) for x in bad[:8]]}'
    # read back: every cell in the sheet now matches the roster
    for r in rows:
        o = ps + int(r['player_index']) * S.PLAYER_STRIDE; rec = out[o:o + S.PLAYER_STRIDE]
        for k in order():
            if r.get(k) not in ('', None): assert F[k].decode(rec) == parse(k, r[k]), (r['player_index'], k)
        for k, fo in TEXT.items():
            if (r.get(k) or '').strip(): assert read_text(out, rel(out, o + fo))[0] == r[k].strip(), (r['player_index'], k)
    K.teams(out)                                                       # team/uniform tables still parse
    return out, log


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('teams'); p.add_argument('roster')
    p = sp.add_parser('export'); p.add_argument('roster'); p.add_argument('team'); p.add_argument('-o', required=True)
    p = sp.add_parser('import'); p.add_argument('roster'); p.add_argument('csv'); p.add_argument('-o', required=True)
    p.add_argument('--team', help='team slot/name (default: the team the sheet was exported from)')
    a = ap.parse_args(argv)
    d = Path(a.roster).read_bytes(); T = K.teams(d)
    if a.cmd == 'teams':
        for t in T: print(f'{t["slot"]:2d}  {t["name"]}  ({t["players"]} players)')
    elif a.cmd == 'export':
        t = K.find(T, a.team); n = export(d, t['slot'], a.o); print(f'{t["name"]}: {n} players -> {a.o}')
    else:
        rows = list(csv.DictReader(open(a.csv, encoding='utf-8-sig')))
        team = K.find(T, a.team)['slot'] if a.team else None
        if team is None:
            ps, ts, mem = S._layout(d); idx = {m.player_index: m.team_index for m in mem}
            teams_ = {idx.get(int(r['player_index'])) for r in rows}
            if len(teams_) != 1 or None in teams_: sys.exit('sheet rows are not all on one team; pass --team')
            team = teams_.pop()
        out = Path(a.o)
        if out.exists() or out.resolve() == Path(a.roster).resolve(): sys.exit(f'{out}: choose a new output file')
        new, log = do_import(d, team, rows)
        for slot, pi, ch in log: print(f'  slot {slot} (player {pi}): ' + '; '.join(ch))
        out.write_bytes(new); print(f'{T[team]["name"]}: {len(log)} players changed, verified -> {out}')
        print('sha256', hashlib.sha256(new).hexdigest())


if __name__ == '__main__':
    main()
