#!/usr/bin/env python3
"""Mac-friendly APF 2K8 roster editor (raw Xbox Roster.ROS = 4-byte prefix + ROST resource).

Fields, verified against the retail legends and APFe's enum tables:
  head      player +0x0A  u16  player_head_id_NNNN (face + hair).  APFe "Photo".   0..   (7600..7908 = real heads)
  pbp       player +0x08  u16  play-by-play name id.
  throw     player +0x1B  high nibble  ThrowMotion   (Aikman 4, Marino/Kosar 3, Unitas/Baugh/Brodie 2, Elway 9,
                                                       Montana 12, Generic 0,1,5,6,7,8,10,11,13,14,15)
  hold      player +0x15  bits 5..2   QBHoldBall    (Moon 0, Aikman 1, Baugh 2, Elway 3, Marino 4, Generic1 5,
                                                       Stabler 6, Unitas 7, Montana 8, Generic2 9, Staubach 10,
                                                       Young 11, Starr 12)
  clear_morph  zero the created-face slider bytes (every real-face player has them zero)

Writes a NEW file; the source is never modified.  Usage:
  python3 apf_roster_edit.py IN.ROS OUT.ROS --player "Christian Gonzalez" --head 7904 [--clear-morph]
  python3 apf_roster_edit.py IN.ROS --list QB
"""
import argparse, struct, sys, json, hashlib
from pathlib import Path

ROST_LEN = 2_294_304
PREFIX = 4
STRIDE = 0x14C
THROW = {'generic1': 0, 'generic2': 1, 'unitas': 2, 'marino': 3, 'aikman': 4, 'generic3': 5, 'generic4': 6,
         'generic5': 7, 'generic6': 8, 'elway': 9, 'generic7': 10, 'generic8': 11, 'montana': 12,
         'generic9': 13, 'generic10': 14, 'generic11': 15}
HOLD = {'moon': 0, 'aikman': 1, 'baugh': 2, 'elway': 3, 'marino': 4, 'generic1': 5, 'stabler': 6, 'unitas': 7,
        'montana': 8, 'generic2': 9, 'staubach': 10, 'young': 11, 'starr': 12}


def _root_players(rost):
    # root pair 0: (count, self-relative pointer) -> player table
    count = struct.unpack_from('>I', rost, 0)[0]
    field = 4; rel = struct.unpack_from('>i', rost, field)[0]
    return field + rel - 1, count


def _s16(b, o):
    e = o
    while bytes(b[e:e + 2]) != b'\0\0':
        e += 2
    return bytes(b[o:e]).decode('utf-16be', 'replace')


def _name(rost, rec):
    out = []
    for f in (rec + 4, rec):
        rel = struct.unpack_from('>i', rost, f)[0]; out.append(_s16(rost, f + rel - 1))
    return ' '.join(out)


def load(path):
    data = bytearray(Path(path).read_bytes())
    rost = memoryview(data)[PREFIX:PREFIX + ROST_LEN]
    base, count = _root_players(rost)
    assert count == 2254 and base == STRIDE, (count, base)
    return data, rost, base, count


def get(rost, rec):
    return {'head': struct.unpack_from('>H', rost, rec + 0x0A)[0], 'pbp': struct.unpack_from('>H', rost, rec + 0x08)[0],
            'throw': rost[rec + 0x1B] >> 4, 'hold': (rost[rec + 0x15] >> 2) & 15, 'position': rost[rec + 0x34]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('out', nargs='?')
    ap.add_argument('--player', action='append', default=[])
    ap.add_argument('--head', type=int); ap.add_argument('--throw'); ap.add_argument('--hold')
    ap.add_argument('--clear-morph', action='store_true'); ap.add_argument('--list')
    a = ap.parse_args()
    data, rost, base, count = load(a.src)
    recs = [base + i * STRIDE for i in range(count)]
    if a.list:
        pos = {'QB': 0}.get(a.list.upper())
        for r in recs:
            g = get(rost, r)
            if pos is None or g['position'] == pos:
                print(_name(rost, r), g)
        return
    real = [r for r in recs if get(rost, r)['head'] >= 7600]
    morph = [o for o in range(0x38, 0x90) if all(rost[r + o] == 0 for r in real)]
    changed = []
    for who in a.player:
        hits = [r for r in recs if _name(rost, r).lower() == who.lower()]
        if len(hits) != 1:
            sys.exit(f'{who!r}: {len(hits)} matches')
        r = hits[0]; before = get(rost, r)
        if a.head is not None:
            struct.pack_into('>H', rost, r + 0x0A, a.head)
        if a.throw is not None:
            v = THROW[a.throw.lower()] if not a.throw.isdigit() else int(a.throw)
            rost[r + 0x1B] = (v << 4) | (rost[r + 0x1B] & 15)
        if a.hold is not None:
            v = HOLD[a.hold.lower()] if not a.hold.isdigit() else int(a.hold)
            rost[r + 0x15] = (rost[r + 0x15] & ~(15 << 2) & 0xFF) | (v << 2)
        if a.clear_morph:
            for o in morph:
                rost[r + o] = 0
        changed.append((who, before, get(rost, r)))
    if not a.out:
        sys.exit('no output file given')
    assert Path(a.out).resolve() != Path(a.src).resolve(), 'refusing to overwrite the source'
    Path(a.out).write_bytes(bytes(data))
    src = Path(a.src).read_bytes()
    diff = [i for i in range(len(src)) if src[i] != data[i]]
    print(json.dumps({'out': a.out, 'changed': changed, 'bytes_changed': len(diff),
                      'sha256': hashlib.sha256(bytes(data)).hexdigest()}, indent=1, default=str))


if __name__ == '__main__':
    main()
