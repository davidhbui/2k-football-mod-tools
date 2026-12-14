#!/usr/bin/env python3
"""Build a Gillette install kit: the three rebuilt Federal Financial packages + plan + installer + bat.

    python3 make_kit.py --tag gs1 --game "/path/to/game/0A" --kit "/path/to/Gillette GS1"
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apf_pkg_build as B          # noqa: E402
import federals_donor as MD        # noqa: E402
import gillette_inplace as GI      # noqa: E402

LOOK_FORS = {'gs104': ('GS104: afternoon soft shade light (short, faint player shadows); pad tops reskinned to the chest bone (no kink); collar back raised; helmets 4 % bigger.'),
             'gs103': ('GS103: afternoon = 4:25 game (field in shadow); shoulders back to GS101 with lower tips; neck skin sleeve 7 cm above the collar; turf tape back to stock.'),
             'gs102': ('GS102: wall flag sweep removed; shoulder line levelled for the in-game pad tilt; neck sleeve higher; longer turf tape; weave on every mip level.'),
             'gs101': ('GS101: ribbon ads simplified to match the photos (GEICO | Bud Light, Legal Sea Foods, Gillette, red Optum lounge fascia); wall logo in full colour.'),
             'gs100': ('GS100: field wall logo in full colour (white keyline) on the red panel.'),
             'gs99': ('GS99: field wall laid out like the sideline photos (FOREVER NEW ENGLAND | red logo panel | flag sweep | PATRIOTS), wider lettering; helmets 7 % bigger.'),
             'gs98': ('GS98: field wall in a wide heavy italic, darker navy; shoulder front bump fixed (front line had been held at stock height); neck sleeve lower and tighter.'),
             'gs97': ('GS97: south video 46 m wide (clear of the corner stands); arms untouched on both player models, sleeves kept outside the hanging arm; front of the pads lower.'),
             'gs96': ('GS96: seats under the Encore float -- no grey end wall; their underside and the void below are dark.'),
             'gs95': ('GS95: south video centred on the board and sized to the black panel; shoulders flat in front (no raise by the neck on the chest).'),
             'gs94': ('GS94: south video moved another 0.5 m left and widened to cover the black panel; shoulder pads pre-tipped so the neck-to-shoulder line is level in game; arms untouched.'),
             'gs90': ('GS90: south video re-centred (0.5 m left) and sized to fill the black panel; numbers with smaller holes; name text 30 % wider; pad ends tilted down, collar tighter at the front sides, head 5 cm lower.'),
             'gs78': ('GS78: no flagpoles on the south board building; shoulder pads 8 % slimmer (was 15 %) and lowered on the back so more neck shows.'),
             'gs76': ('GS76: north video black area sized to the video and the video centred on it; jersey numbers / names back to normal height (wider kept); PS3 jersey weave.'),
             'gs74': ('GS74: ad ribbons laid out like the photos (GEICO suites, LEGAL SEA FOODS club front, green Gillette razor ribbon on the upper deck), north video fills the screen, hole below Encore closed, numbers 45 % wider at full height with clean mips, name plates 20 % wider.'),
             'gs73': ('GS73: the ad ribbons use your official logo files (new balance, AUTODESK, GEICO, Legal Sea Foods, Optum, Gillette, TOYOTA, jetBlue, verizon).'),
             'gs72': ('GS72: north video visible again (the black panel behind it was a flat chord standing in front of it); original-height jersey numbers with the wider number mapping.'),
             'gs71': ('GS71: north video size back to its last working value; tier-edge slits under the club closed; jersey numbers 60 % wider (test).'),
             'gs70': ('GS70: afternoon = day sky + sun out (3 pm); closed stair-gap sides and the see-through slits the GS68 flicker fix opened in the suite glass; wider jersey numbers via the player-model mapping.'),
             'gs69': ('GS69: no floating grey walls beside the north board; numbers 12 % wider (were overlapping at 25 %).'),
             'gs68': ('GS68: no flicker where geometry doubled up (every same-plane overlap removed or separated), slim end caps on the corner tiers (no ledges / wedges sticking out at the south board and beside the north gateway), the grey buildings beside the north board stand on the ground (no floating decks).'),
             'gs67': ('GS67: closes the see-through gaps: walls under the overhanging club tiers (sidelines and corners), stair-gap walls both ways, and a glazed concourse building under / behind the north board.'),
             'gs66': ('GS66: Gillette back on top of the south board (banner bay and beam raised above the taller board); the SW corner under the upper deck uses the club tier (no gap under the suites); Encore sits on the corner tier again.'),
             'gs65': ('GS65 (measured from your sideline photo): south board moved back ~19 m and enlarged (60 x 18 m, 14-32 m high); the east upper deck stops at the start of the SE corner; the east club tier carries on round the SE corner toward the board end.'),
             'gs64': ('GS64: corner seats back under the north board ends with ~3.5 m clear below the board; the screen ribbon under the club sections stops in the stair gaps.'),
             'gs63': ('GS63: no corner seats under the ends of the north board (a grey concourse building there instead; the corner seats start where the board ends); stair gaps either side of the red club blocks on both sidelines.'),
             'gs62': ('GS62: measured from your clear photos with solved camera positions -- sideline club, suites and upper deck heights, red block extents, the north board (raised, 100 m wide), continuous lower bowl rising into the south corners, east upper deck wrapping the SE corner; the grey buildings beside the north board are back behind it.'),
             'gs61': ('GS61: rounder south corners (11 m), stair gaps between the corner tiers and the sideline club seats on both south corners, north corner tiers kept below and in front of the north board.'),
             'gs60': ('GS60: the south corners are much squarer (the stands come out toward the south end like the clear photo), Encore + the corner tiers refitted to the new corner.'),
             'gs59': ('GS59 (clear photos): the club tier carries on round the SE and both north corners at the same height; Optum on the south lounge roof with patio tables; white box on top of the east upper deck near the south end.'),
             'gs58': ('GS58 (your clear photos): red club seats only in the middle (east between the 25s, west from the south corner to the north 25), upper deck all blue, light grey Optum lounge roof at the south end; plus ad-only ribbons and the mirrored midfield logo from GS57.'),
             'gs57': ('GS57: the repeating PATRIOTS and out-of-town-scores ribbons are now sponsor-ad ribbons (LEGAL SEA FOODS | Optum | Gillette and TOYOTA | jetBlue | verizon); the midfield logo is mirrored.'),
             'gs56': ('GS56: no big wall beside the seats under Encore; the upper deck starts one bay further from Encore (windows run on under the gap); a stair gap between the blue corner tier and the red sideline club seats.'),
             'gs55': ('GS55: both sideline club tiers are now the big tier like the Encore corner (front ribbon out over the back of the lower bowl, rising to the suites, red seats the whole sideline); suites above it; Encore top ends at its screen and the upper deck + windows continue past it; TERRACE level with Encore.'),
             'gs54': ('GS54: the Encore sign is just silver letters on the grey building (your logo for Encore / BOSTON HARBOR, no plaque); the score/clock board on the south-west corner is set back into the corner (on a wall at the back of the stand, under the Encore ribbon), not sticking out at the front of the seats.'),
             'gs53': ('GS53: the big corner stand under Encore now keeps going round the south-west corner under the upper deck (same front ribbon), with suites above it, until the west sideline.'),
             'gs52': ('GS52: the corner stand under Encore now starts at the board bottom and comes much further out toward the field (21 rows), with the score/clock wall at its board-side end.'),
             'gs51': ('GS51: Encore Terrace is shorter (ends just past its screen, then the west upper deck wraps round), the name band is one grey surface with the Encore sign, no corner seats under the start of Encore (a grey wall with the score/clock board instead).'),
             'gs50': ('GS50: suites = two glass levels with thin dark frames and an LED ribbon between them; Encore: Encore sign + screen near the board end, dark frames, white terrace rail above the LED ribbon; the score/clock board right beside the south board (west edge); the west-suite video board gone.'),
             'gs49': ('GS49: light window frames on the suite glass and the Encore glass; a lighter, open Encore canopy; the west-suite video board is gone and the score/clock board sits at the board-side end of Encore (like the real one), plus everything in GS48.'),
             'gs48': ('GS48: the TOYOTA sign now follows the curved north bridge all the way across; the Encore Terrace name sign and its screen ad (cut from your close-up photo) on the south-west corner building.'),
             'gs5': ('GS4d + your art: the six Super Bowl banners under the south sign beam (bigger, darker navy, grey hanger '
            'plates above), the Gillette word on the beam with spaced white STADIUM on its face, Gillette / STADIUM on top of the north '
            'board either side of the lighthouse, and the full logo on the outside of the north glass building. Note any see-through '
            'or black boxes round the letters, mirrored or upside-down art, and whether the banners look too bright or too dark.'),
             'gs4d': ('GS4c + the end zones reshaped from the new photos. South: a short stand on a field-level glass lounge, '
            'the board lowered to sit right behind it, and above the board two concrete pylons, a sign beam and six (plain navy, art '
            'later) banners. North: the board raised ~6 m, a dark level under it with a sponsor strip and two clocks, and the gateway '
            'moved ~20 m east of centre. Note seats or players clipping into the south lounge, gaps beside the south stand, and the '
            'video positions.'),
             'gs4c': ('GS4 + the videos fitted to their boards. North: video 32 x 18 m filling the board height, in a black '
            'screen just its size; the rest of the board is navy panels (your side-panel art goes there later). South: the board\'s black '
            'screen is narrowed to the video; navy panels either side. Numbers unchanged from GS4. Note any black gap or '
            'video spilling past the black screen.'),
             'gs4': ('Build from 0A.v5 renamed to 0A (your finished uniform build). New: one wide centre video on the north '
            'board, the south video sized to its board, a glass building behind the north board with the gateway passing through '
            'under an arched bridge, red upper-deck sections by the north corners, ribbon boards on the club and upper-deck fronts, '
            'open steel-frame south corners, two club scoreboards on the west sideline carrying the live score digits (one also '
            'shows video), Patriots jersey numbers squashed to 82% height with averaged mips. Still: flat lighting, hills backdrop.'),
             'gs3b': ('GS3 + two fixes/tests. 1) Steam puffs gone. 2) Screen-size test on the NORTH board: the '
            'right screen (as seen from the field, facing the board) has its first size value doubled, the left screen its second; the south '
            'screen is unchanged. Please screenshot the north board straight on and say how each screen changed vs GS3 '
            '(wider? taller? bigger overall?).'),
             'gs3': ('Install from your ORIGINAL 0A/1B (not a GS1/GS2 folder). New: crowd on every seat row (about 43,000), '
            "the floodlights now glow along a steel light truss over each sideline upper deck (Federals' floating light "
            'streaks gone), an open gateway with a bridge under the north board, corner towers closing the north-corner gaps, '
            'a bigger south building closing the gaps beside it. Still flat lighting and the hills backdrop. Note spectators '
            'floating or sunk into seats, black spectators at night, glows in the wrong place, any new gaps.'),
             'gs2': ('Install only after GS1 loads. Patriots home game: navy lower bowl (30 rows) all round, red club seats '
            'between the 25s on both sidelines, glass suites, steep upper deck on the sidelines and south corners, white '
            'canopies with light racks, the big curved north board just above the north stands, the south board under '
            'the end-zone building, the lighthouse behind the north end. Still expected: no crowd, flat lighting, '
            "Federals' floodlight rigs hanging above the canopies. Note seats that look see-through, rows that flicker, "
            'and anything floating.')}
LOOK_FOR = ('Play a Patriots home game (or any game at Federal Financial Stadium). Expect a flat-coloured Gillette '
            'blockout: navy lower and upper bowls, glass club/suite bands on both sidelines, white canopies, the '
            'curved north video board with two game screens, the south board with one screen, and the lighthouse '
            'behind the north end. No crowd and flat lighting are expected in GS1. Note anything floating, missing, '
            'see-through or flickering, and whether day, afternoon and night all load.')

BAT = r"""@echo off
setlocal
rem  Install Gillette Stadium (@@TAGU@@) into a NEW game folder. The source game folder is only read.
rem  Usage: drag your game folder (the one with 0A 0B 1A 1B default.xex) onto this file, or run:
rem     "Install Gillette (@@TAGU@@).bat" "D:\path\to\game"
set "GAME=%~1"
if "%GAME%"=="" set /p GAME=Game folder (with 0A 0B 1A 1B):
set "OUT=%GAME% - Gillette @@TAGU@@"
python "%~dp0apf_pkg_install.py" --game "%GAME%" --out "%OUT%" --plan "%~dp0gillette_@@TAG@@_plan.json"
if errorlevel 1 (echo. & echo INSTALL FAILED - nothing in the source folder was changed. & pause & exit /b 1)
echo.
echo Point Xenia or APF Native (--game_data_root) at:
echo   %OUT%
pause
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--game', type=Path, required=True, help='source 0A (siblings 0B 1A 1B beside it)')
    ap.add_argument('--kit', type=Path, required=True)
    ap.add_argument('--with-numbers', action='store_true', help='also rebuild the Patriots number package (uniform_numbers.py)')
    ap.add_argument('--with-field', action='store_true', help='GS27: midfield logo opaque (field_alpha.py)')
    a = ap.parse_args()
    tag = a.tag
    kit = a.kit; kit.mkdir(parents=True, exist_ok=True)
    tod_swaps, summary = GI.build(tag, HERE / 'out' / tag)
    if summary['outside_allowed']:
        raise SystemExit('verify failed: bytes changed outside the allowed regions')
    items = []
    for tod, pkg_name in MD.OUTERS.items():
        swaps = dict(tod_swaps[tod])
        blk_f = HERE / 'out' / tag / f'gillette_{tag}_block1.bin'
        if blk_f.is_file():                                   # GS5: the texture block with the user's art
            swaps[('stadium', 'SCNE', 1)] = blk_f.read_bytes()
        pkg, rep = B.build_package(a.game, pkg_name, swaps)
        B.verify_package(pkg, a.game, pkg_name, swaps)
        fn = f'gillette_{tag}_{tod}.pkg'
        (kit / fn).write_bytes(pkg)
        rep.update({'package_file': fn, 'tod': tod})
        items.append(rep)
        print(f'{tod:9s} {pkg_name}: {len(pkg):,} bytes (retail {rep["source_entry_size"]:,}), blocks changed {rep["changed_blocks"]}')
    if a.with_numbers:
        import uniform_numbers as UN
        pkg, rep, _ = UN.build(a.game)
        fn = f'gillette_{tag}_numbers.pkg'
        (kit / fn).write_bytes(pkg)
        rep.update({'package_file': fn, 'tod': 'uniform'})
        items.append(rep)
        print(f'numbers   {UN.PACKAGE}: {len(pkg):,} bytes (retail {rep["source_entry_size"]:,})')
    if a.with_field:
        import field_alpha as FA
        for k, (name, pkg, rep) in enumerate(FA.build(a.game)):
            fn = f'gillette_{tag}_field{k + 1}.pkg'
            (kit / fn).write_bytes(pkg)
            rep.update({'package_file': fn, 'tod': 'field'})
            items.append(rep)
            print(f'field     {name}: {len(pkg):,} bytes')
    plan = {'schema': 'apf2k8_pkg_install/v1', 'title': f'Gillette Stadium {tag.upper()} in Federal Financial Stadium',
            'look_for': LOOK_FORS.get(tag, LOOK_FOR), 'packages': items,
            'scne_summary': {k: summary[k] for k in ('scne_sha256', 'changed_bytes', 'outside_allowed', 'groups',
                                                      'hidden_by_indices', 'jumbotrons')}}
    (kit / f'gillette_{tag}_plan.json').write_text(json.dumps(plan, indent=1))
    shutil.copy2(HERE / 'apf_pkg_install.py', kit / 'apf_pkg_install.py')
    (kit / f'Install Gillette ({tag.upper()}).bat').write_bytes(
        BAT.replace('@@TAGU@@', tag.upper()).replace('@@TAG@@', tag).replace('\n', '\r\n').encode())
    print('kit:', kit)


if __name__ == '__main__':
    main()
