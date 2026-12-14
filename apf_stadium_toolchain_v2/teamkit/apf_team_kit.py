#!/usr/bin/env python3
"""APF 2K8 team uniform kits: copy a team's complete uniform between rosters without touching anything else.

  list    ROSTER                         teams, slots and a one-line uniform summary
  capture ROSTER SLOT|NAME -o KIT.json   save the uniform (all 28 selectors + HOME/AWAY palettes)
  apply   KIT.json ROSTER SLOT|NAME -o NEW.ROS [--team-extras]
                                         write the uniform into a team of another roster (new file; source untouched)
  diff    ROSTER_A ROSTER_B              which teams' uniforms differ

A uniform = 2 banks (HOME, AWAY) x 14 eight-byte selector records (byte 0 = asset file number, e.g. jersey 4 ->
uniform_jersey_NN.iff; bytes 1..7 = colour routing, kept as-is) + one 48-byte palette per bank (10 ARGB colours + 8
routing bytes).  Records are written BY VALUE into the destination team's own records: no pointer, player, name or
membership byte changes, so a roster mangled by the in-game uniform builder only has to be the capture source.
--team-extras also copies team-record bytes the in-game builder changed alongside the uniform (0xDB, 0x100-0x103,
0x120-0x125); their meaning is not proven, so they are off by default.
"""
import argparse, json, struct, sys, hashlib
from pathlib import Path

ROOT_OFFSET = 4; TEAM_T, PAL_T, SEL_T, PACK_T, CFG_T = 4, 16, 17, 18, 19
TEAM_STRIDE, CFG_STRIDE, SEL_STRIDE, PAL_STRIDE = 0x180, 0x98, 8, 0x30
TEAM_CFG, TEAM_NAME, TEAM_COUNT_B, TEAM_CAT = 0xBC, 0xA8, 0xC5, 0xD0
CFG_HOME_PAL, CFG_AWAY_PAL = 0x70, 0x74
SLOTS = ['slot0', 'slot1', 'glove', 'helmet', 'jersey', 'logo', 'textlogo', 'font', 'number', 'pants', 'shoe',
         'shoulder', 'sock', 'slot13']
EXTRAS = [0xDB, 0x100, 0x101, 0x102, 0x103, 0x120, 0x121, 0x122, 0x123, 0x124, 0x125]
SCHEMA = 'apf2k8_team_uniform_kit/v1'


def be32(d, o): return struct.unpack_from('>I', d, o)[0]
def rel(d, field): return field + struct.unpack_from('>i', d, field)[0] - 1
def cnt(d, i): return be32(d, ROOT_OFFSET + i * 8)
def root(d, i): return rel(d, ROOT_OFFSET + i * 8 + 4)


def layout(d):
    """table starts (raw saves keep runtime pointers in roots 15-18; 16/17 are recovered from 19 like the toolset does)"""
    cfg = root(d, CFG_T); sel = cfg - (cnt(d, PACK_T) * 5 + 2) - cnt(d, SEL_T) * SEL_STRIDE
    pal = sel - cnt(d, PAL_T) * PAL_STRIDE
    assert cnt(d, TEAM_T) == cnt(d, CFG_T) == 40, 'not an APF 2K8 raw roster (40 teams expected)'
    return dict(team=root(d, TEAM_T), cfg=cfg, sel=sel, pal=pal, nsel=cnt(d, SEL_T), npal=cnt(d, PAL_T))


def text(d, o):
    e = o
    while d[e:e + 2] != b'\0\0' and e - o < 96: e += 2
    try: return d[o:e].decode('utf-16-be')
    except UnicodeDecodeError: return '?'


def teams(d):
    L = layout(d); out = []
    for i in range(40):
        t = L['team'] + i * TEAM_STRIDE; c = rel(d, t + TEAM_CFG)
        assert (c - L['cfg']) % CFG_STRIDE == 0, f'team {i} config pointer is not a config record'
        sel = []
        for k in range(28):
            s = rel(d, c + k * 4); q, r = divmod(s - L['sel'], SEL_STRIDE)
            assert r == 0 and 0 <= q < L['nsel'], f'team {i} selector {k} outside the selector table'
            sel.append(s)
        pal = []
        for f in (CFG_HOME_PAL, CFG_AWAY_PAL):
            p = rel(d, c + f); q, r = divmod(p - L['pal'], PAL_STRIDE)
            assert r == 0 and 0 <= q < L['npal'], f'team {i} palette outside the palette table'
            pal.append(p)
        out.append(dict(slot=i, name=text(d, rel(d, t + TEAM_NAME)), team=t, sel=sel, pal=pal,
                        category=be32(d, t + TEAM_CAT), players=d[t + TEAM_COUNT_B]))
    return out


def owners(T):
    from collections import Counter
    return Counter(x for t in T for x in t['sel'] + t['pal'])


def find(T, key):
    if str(key).isdigit(): return T[int(key)]
    m = [t for t in T if t['name'].lower() == str(key).lower()]
    if len(m) != 1: sys.exit(f'team {key!r}: {"not found" if not m else "ambiguous"}')
    return m[0]


def capture(d, t, src_name=''):
    bank = lambda b: {SLOTS[k]: {'file': d[t['sel'][b * 14 + k]], 'record': d[t['sel'][b * 14 + k]:t['sel'][b * 14 + k] + 8].hex()}
                      for k in range(14)}
    palette = lambda b: {'colors': ['#%08X' % be32(d, t['pal'][b] + 4 * j) for j in range(10)],
                         'tail': d[t['pal'][b] + 40:t['pal'][b] + 48].hex()}
    return {'schema': SCHEMA, 'team': t['name'], 'source_slot': t['slot'], 'source_roster': src_name,
            'home': {'selectors': bank(0), 'palette': palette(0)}, 'away': {'selectors': bank(1), 'palette': palette(1)},
            'team_extras': {hex(o): d[t['team'] + o] for o in EXTRAS},
            'note': 'colors are ARGB; selector "file" = asset number (uniform_<part>_NN.iff), record = all 8 bytes'}


def kit_bytes(kit):
    """[(bank, kind, index, bytes)] the kit writes"""
    out = []
    for b, bk in enumerate(('home', 'away')):
        for k, nm in enumerate(SLOTS):
            r = bytes.fromhex(kit[bk]['selectors'][nm]['record']); assert len(r) == 8
            assert r[0] == kit[bk]['selectors'][nm]['file'], f'{bk} {nm}: "file" and record byte 0 disagree'
            out.append(('sel', b * 14 + k, r))
        p = kit[bk]['palette']; assert len(p['colors']) == 10
        out.append(('pal', b, b''.join(struct.pack('>I', int(c.lstrip('#'), 16)) for c in p['colors']) + bytes.fromhex(p['tail'])))
    return out


def apply(d, kit, t, extras=False):
    T = teams(d); own = owners(T); out = bytearray(d); changed = []
    for kind, i, val in kit_bytes(kit):
        off = t['sel'][i] if kind == 'sel' else t['pal'][i]
        if own[off] != 1:
            # shared record (stock teams can share): writing it would also change another team
            if bytes(out[off:off + len(val)]) != val:
                sys.exit(f'{t["name"]}: {kind} {i} record is shared with another team; refusing to change it')
            continue
        if bytes(out[off:off + len(val)]) != val: changed.append((kind, i)); out[off:off + len(val)] = val
    if extras:
        for o, v in kit['team_extras'].items():
            o = int(o, 16)
            if out[t['team'] + o] != v: changed.append(('team', o)); out[t['team'] + o] = v
    return bytes(out), changed


def verify(a, b, t, extras):
    allowed = set()
    for s in t['sel']: allowed.update(range(s, s + 8))
    for p in t['pal']: allowed.update(range(p, p + 48))
    if extras: allowed.update(t['team'] + o for o in EXTRAS)
    bad = [i for i in range(len(a)) if a[i] != b[i] and i not in allowed] if len(a) == len(b) else ['size']
    assert not bad, f'unexpected byte changes at {bad[:8]}'


def summary(d, t):
    s = lambda b, nm: d[t['sel'][b * 14 + SLOTS.index(nm)]]
    return ' '.join(f'{nm}={s(0, nm)}/{s(1, nm)}' for nm in ('helmet', 'jersey', 'pants', 'sock', 'shoulder', 'number', 'font'))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('list'); p.add_argument('roster')
    p = sp.add_parser('capture'); p.add_argument('roster'); p.add_argument('team'); p.add_argument('-o', required=True)
    p = sp.add_parser('apply'); p.add_argument('kit'); p.add_argument('roster'); p.add_argument('team')
    p.add_argument('-o', required=True); p.add_argument('--team-extras', action='store_true')
    p = sp.add_parser('diff'); p.add_argument('a'); p.add_argument('b')
    a = ap.parse_args(argv)
    if a.cmd == 'list':
        d = Path(a.roster).read_bytes()
        for t in teams(d): print(f'{t["slot"]:2d}  {t["name"][:16]:16s} {"user" if t["slot"] >= 24 else "stock"}  {summary(d, t)}   (home/away)')
    elif a.cmd == 'capture':
        d = Path(a.roster).read_bytes(); t = find(teams(d), a.team)
        Path(a.o).write_text(json.dumps(capture(d, t, Path(a.roster).name), indent=1)); print('captured', t['name'], '->', a.o)
    elif a.cmd == 'apply':
        kit = json.loads(Path(a.kit).read_text()); assert kit.get('schema') == SCHEMA, 'not a team kit'
        src = Path(a.roster); out = Path(a.o)
        if out.exists() or out.resolve() == src.resolve(): sys.exit(f'{out}: choose a new output file')
        d = src.read_bytes(); t = find(teams(d), a.team); new, ch = apply(d, kit, t, a.team_extras)
        verify(d, new, t, a.team_extras)
        T2 = teams(new); assert capture(new, T2[t['slot']])['home'] == kit['home'] and capture(new, T2[t['slot']])['away'] == kit['away']
        out.write_bytes(new)
        print(f'{kit["team"]} kit -> slot {t["slot"]} ({t["name"]}): {len(ch)} records changed, verified; wrote {out}')
        print('sha256', hashlib.sha256(new).hexdigest())
    elif a.cmd == 'diff':
        A, B = Path(a.a).read_bytes(), Path(a.b).read_bytes(); TA, TB = teams(A), teams(B)
        for x, y in zip(TA, TB):
            ka, kb = capture(A, x), capture(B, y)
            parts = [f'{bk} {nm}' for bk in ('home', 'away') for nm in SLOTS if ka[bk]['selectors'][nm] != kb[bk]['selectors'][nm]]
            parts += [f'{bk} palette' for bk in ('home', 'away') if ka[bk]['palette'] != kb[bk]['palette']]
            if parts: print(f'{x["slot"]:2d} {x["name"]} -> {y["name"]}: ' + ', '.join(parts))


if __name__ == '__main__':
    main()
