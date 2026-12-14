# Gillette Stadium (2023+) in Federal Financial Stadium (GS)

Project doc for the fourth venue built with the stadium toolchain (`../README.md`). Build tags are **GS1, GS2, …**
History goes at the bottom, newest last.

## Decisions (user, 2026-10-14)
- **Era:** current Gillette, after the 2023 north-end renovation: the 370 × 60 ft curved video board, the 218 ft lighthouse and the open north plaza.
- **Donor:** the Patriots' own home stadium, so Gillette shows up at every Patriots home game with no roster edit.
- **Target:** Xenia **and** APF Native. Use the same-topology writer (no mesh growth). Native-only growth is a later experiment, not the base.
- **Pipeline:** the Tampa code (`tsgame`, `ts`) isn't available. Build from v2 (Soldier) and re-apply the README's Tampa rules where Gillette needs them: `strip3`-style two-way strips, `LATE_GROUPS` / `DRAW_BEFORE`, per-scene tints (`TOD_OVERRIDE`), and the format-10 writer if the donor's seat texture is 8_8.

## Donor: Federal Financial Stadium (`stadium_federals`, stadium record 6)
The user's roster puts the **Patriots in team slot 32 (USER1, "NE")**, and that slot's stadium pointer is **record 6 = Federal Financial Stadium**. This is the retail Federals' (WAS) home, so the Federals play there too. Checked in `Roster_prefaces_boots.ROS`, `Roster-f0b26a25.ROS` and `Roster_original.ROS`: the `.ROS` is the ROST asset behind a 4-byte header (`00258000`). If the current roster differs, re-check team 32's pointer at `+0xB8`.

| | day | afternoon | night |
|---|---|---|---|
| package | `stadium_federals_day.iff` | `stadium_federals_afternoon.iff` | `stadium_federals_night.iff` |
| outer row (Xbox `0A`, our numbering) | 445 | 1001 | 1430 |

Resolve rows by **name id** (CRC32 of the upper-cased name), not by row number. The README's row numbers (Metro 248 / 1104 / 543) come from the book build and differ from ours (Metro = 240 / 1067 / 523 here).

**Capacity** (day scene, nodes with hierarchy count 1, draws' vertex windows; `tools/fillable.py`):

| Donor | Fillable vertices | Indices | Seat-node vertices | Skinned / hierarchy | Materials |
|---|---|---|---|---|---|
| **Federal Financial** | **91.9k** | 122k | 49.6k (`seats` 32.2k, `luxbox_seats` 6.5k, benches 10.9k) | 16.6k | 134 |
| Metro (Soldier's donor) | 97.1k | 125k | 48.4k | 54.3k (foodcourt, filled anyway) | 88 |
| Van Dyne Field (wasps) | 171.7k | 226k | 62.5k | 78.8k | 90 |
| Municipal (generic03, free) | 138.2k | 184k | 32.4k | 0 | 91 |

So Federals is **Soldier-sized**. Soldier fit Metro with ~9k pre-seat vertices to spare, so Gillette must be modelled at roughly Soldier's density. If the bowl doesn't fit, the fallback is a bigger donor plus a one-line roster edit (team 32's stadium pointer), e.g. Van Dyne Field (Atlanta's home) or Municipal (free generic).

**What's different about a team-stadium donor.** All three earlier donors were generics; this is the first team stadium.
- **Glows:** there's no single `lightbank_lensflare_group`. Instead there are **96 one-quad `pPlane387…482` sprite nodes** (two rows along the south end at z ≈ −120, y ≈ 40 m) plus 7 single ones high on the sides (`pPlane483…489`), all with TEXCOORD1. `|lights` and `lights12` (1,456 vertices each, 32/33 draws, hierarchy 4, TEXCOORD1) are the sideline light rigs at x ±70, y 54. The glow writer (`place_glows`) needs a multi-node variant.
- **Animated / special nodes to keep or hide:** `rails2` (hierarchy 53), `speakers` (17), `|signage` (4), drapes and flags (3), steam emitters, fireworks and sparklers. Same rules as Metro's flags (`HIDE_INDEX_NODES`).
- **Washington landmarks to empty** (they become fill room): `|fountain` 20.6k, `capitolBuilding` 1.9k, `dome` 1.1k, `pantheon1` 0.8k, `luxbox_exteriors` 7.8k.
- **Screens:** `jumbotron_small` / `jumbotron_small1` (76 vertices each) sit at the **north end, z ≈ +131, x ±45, y ≈ 62 m**, with `jumbotron_back`. That's Gillette's video-board end, so the markers can move onto our board rather than being hidden (README hard rule 3).
- **Still to find:** the lens-flare table, the lightbank markers, the jumbotron marker records, the scoreboard digit node, a free stadium_aovis patch area, and the ground_aovis texel size (fit it; don't assume 18.05 cm).

Plan view: `checks/GS0_donor_vs_gillette_plan.png`. The donor bowl is about ±110 × ±130 m; Gillette's outer outline is −149…+128 × −150…+147 m. Similar scale.

## Frame and orientation
`gillette_frame.py` puts OpenStreetMap geometry (`data/osm_gillette.json`, ODbL) into the toolchain frame: metres, Y up, field centre at the origin, **+z = north end** (lighthouse and video board), **+x = west sideline**.

- **`STADIUM_AZ = −17.75°`**: true azimuth of +z, from a minimum-area rectangle on the OSM pitch polygon (119.9 × 71.6 m).
- The lighthouse comes out at **x −1.0, z +136.5 m**, on the axis behind the north end zone, which supports the fit.
- **Confirm with an aerial or a compass shot before the first lit build** (README section 6, shadow rule 1).

## Sun (Foxborough 42.091° N, 71.264° W, EDT; mid-October; `STADIUM_AZ` applied)
| Scene | Clock time | True bearing / elevation | Model vector (x, y, z) |
|---|---|---|---|
| day | 14.5 h (1 pm kickoff, mid-game, as Cleveland) | 215.9° / 33.0° | (0.675, 0.5448, −0.4976) |
| afternoon | 17.0 h (4:25 pm kickoff) | 248.5° / 11.0° | (0.9795, 0.1911, −0.0646) |

At 17.0 h the sun is only 11° up, so shadows will cross most of the field. 16.5 h (about 16° up) is the softer choice. The user decides.

## What Gillette needs (2023+)
Facts gathered so far (Wikipedia, Boston Globe, Henderson Engineers). Proportions still to be measured from photos:
- **Capacity** 64,628 (2023–present); 82 suites; FieldTurf. Designed by HOK Sport (Populous), modelled on Baltimore's stadium.
- **Bowl:** lower bowl all round. East and West **Putnam Clubs** on the sidelines, **Dell Technologies suite levels**, an **upper deck**. Since 2023 the club, suite and upper concourse levels connect 360°.
- **North end (2023):** a curved video board **370 × 60 ft (112.8 × 18.3 m)**, about 22,200 sq ft, following the arc of the stadium. The new **lighthouse** is **218 ft (66.4 m)** with an observation deck, on the axis (OSM: z ≈ +136.5 m). New plaza and entrance below.
- **South end:** the other video board (the 2010 Daktronics boards were 41.5 × 164 ft and 41.5 ft tall) over the south upper deck. Confirm the current south board from photos.
- **Sideline structures:** canopies over the upper decks with the light banks along them. Get counts and positions from photos.
- **No real brands:** stadium-sponsor signage and ads get invented names (README section 4), so no Gillette, Dell, Putnam or Bank of America wordmarks.

## Pipeline adaptation (from v2)
1. **Paths:** the code hard-codes `/home/claude/...` and `/mnt/user-data/...`. Add one `paths.py` (toolchain root, scan root, out root) and point everything at it, so the same code runs in this workspace.
2. **Scan data:** no export needed. Our `0A` + `0B/1A/1B` (the `test folder` copy) hold every donor. `tools/extract.py <rows>` writes `outer_NNNN/` folders in the README's scan layout (`stadium.SCNE.part0/1`, `crowdanchor.CDAN.part0`, `stadium_aovis`, `ground_aovis`, `stadium_radiance`, `dry/rain/snow.StdS`, `intro_cameras`).
3. **`federals_donor.py`** (copy of `metro_donor.py`): sources, `OUTERS`, `SEAT_NODES` (`seats`, `luxbox_seats`, `benches*`), `KEEP`, the multi-node glow set, `GROUPS`, tints, digit node and materials, free textures to paint (only-user check), free aovis patch, normal-map refs.
4. **`gillette_model.py`**: same interface as `soldier_model` (`P`, `build(P)`, `arrays()`, `uv_arrays()`, `full_loop`, `COLORS`, `_SEAT_SPANS`, `_SEATS`, `_SB_DIGITS`). Model in the OSM frame with `STADIUM_AZ` above.
5. **`gillette_game.py` / `gillette_inplace.py` / `gillette_shade.py` / `gillette_crowd.py`**: copies of the soldier modules, with two-way strips and `LATE_GROUPS` / `DRAW_BEFORE` added to the packer.
6. **Installer (user, 2026-10-15: Gillette on its own, no Stadium Kit):** our own, independent of `apf_stadium_build.py`:
   - `apf_pkg_build.py` (builder side) rebuilds a package with same-length part swaps. It recompresses only the changed blocks (greedy H7A with retail's shift and codec field) and keeps the header layout and name footer.
   - `apf_pkg_install.py` (PC side, stdlib only) makes a NEW game folder: hard links + copies of `0A` / `1B`. It appends each package to `1B` and repoints its `0A` row and `1B`'s block count (PC-port notes §6.4).
   - It refuses unless each source row holds the exact retail package (SHA-256), and reads every row back afterwards.
   - `make_kit.py` builds the whole kit.
   - Cleveland, Soldier and Tampa are **not** chained in. If the user later gets the kit, a Gillette recipe can be added to that chain.

## Needed from the user
- **An aerial or a compass shot** to confirm −17.75°.
- **Reference photos:** both sidelines (deck and canopy profile), the south end, the north end board and lighthouse, and the light banks.
- Whether the **current** roster still has the Patriots in slot 32 → record 6.

## Build history
- **GS0 (2026-10-14):**
  - Donor chosen from the user's roster (team 32 → record 6, Federal Financial Stadium).
  - All 30 team and generic stadiums surveyed for capacity.
  - OSM frame and `STADIUM_AZ` −17.75° fitted.
  - Foxborough sun computed.
  - Plan view `checks/GS0_donor_vs_gillette_plan.png`.
- **GS1 (2026-10-15), pipeline test, not yet tried in game:**
  - **Model** (`gillette_model.py`): coarse procedural blockout, about 2,400 triangles.
    - Rounded-rectangle field wall (±41 × ±63 m, r 15) and lower bowl all round.
    - Sideline club and suite glass bands; upper deck on the sidelines and the south end, none at the north end.
    - White sideline canopies with masts.
    - Curved north board (112.8 × 18.3 m on loop offset 34 m, y 22–40.3) on supports; south board (50 × 12.6 m).
    - Lighthouse at (−1.0, 136.5), 66.4 m: octagonal shaft, gallery, lantern, cap.
    - Flat colours (`COLORS`). Seat colours are placeholders until photos arrive.
  - **Writer** (`gillette_inplace.py` + `federals_donor.py`): Soldier's same-topology packer, trimmed for this donor.
    - Every fillable draw (hierarchy 1, not kept) is filled or collapsed.
    - Kept untouched: `|lights` / `lights12` / `pPlane*` (831 glow sprites = the 831-record flare table), `light_banks`, `lightbank_on_capitol`, effects.
    - Hidden by indices: `rails2`, `speakers`, `|signage`, drapes, flags, and Federals' two small north boards with their live digits.
    - The 3 game screens are moved onto our boards: `jumbotron_0` / `_1` at x ∓20, y 31.15, z 96.6 m; `_2` at the south board, y 46.3, z −113.1 m.
    - Lighting: one fully lit aovis texel (727, 86) for every vertex, plus a painted night-radiance patch there (Cleveland WM73).
    - Crowd emptied (seat count 0). Donor StdS and ground shadows unchanged.
    - **Verify:** 1,279,330 bytes changed, **0 outside allowed regions**.
  - **Packages:** day 17.1 MB, afternoon 17.1 MB, night 19.0 MB (night also rebuilds the VRAM block for the radiance patch).
  - **Install test:** stand-in install on the `test folder` game.
    - Only rows 445 / 1001 / 1430 changed; 1B grew to 278,874 blocks.
    - The original 1B bytes are preserved.
    - All three rows parse with a strict footer, and the SCNE and empty crowd read back byte-identical.
  - **Checks:** `checks/GS1_model.png`, `checks/GS1_render_back.png` (live triangles read back from the built bytes).
  - **Kit:** `~/Downloads/2k8Textures/Gillette GS1/`.
  - **Known in GS1:**
    - Federals' sideline light rigs (`|lights`, `lights12`) still hang at x ±70, y 54 and curve round the corners. Moving them means moving glow sprites with the flare table (GS2).
    - Federals' live scoreboard digits are hidden.
    - Ground shadows are still Federals'.

- **GS1 in game (user, 2026-10-15):** boots. The night scene looks right; there's no crowd, as expected. Not reported yet: day, afternoon, which emulator, screenshots.
- **GS2 (2026-10-15), built ahead of the GS1 in-game test, install only after GS1 loads:**
  - **Model** (`gillette_model.py`; GS1 kept as `gillette_model_gs1.py`), from the user's six reference photos:
    - **Profile-based:** every tier is extruded along the field-wall loop, which has the same point count at every offset so the tiers line up radially.
    - **Zones** by segment midpoint: sideline (|z| ≤ 48), north, south centre (|x| ≤ 24), south corner.
    - **Lower bowl:** 30 rows (rise 0.36, tread 0.85), navy, all round.
    - **Sidelines:**
      - a cross-aisle, then a ribbon;
      - the club tier: 8 rows, red between the 25s (|z| ≤ 22.9), navy beyond;
      - suites at offset 36.2: ribbon / glass / spandrel / glass / ribbon;
      - a steep upper deck: 26 rows, rise 0.55, tread 0.85, front at offset 31 over the suites;
      - a parapet and outer facade;
      - a white canopy (offset 43–57, y 49–51) on posts, with 24 light racks whose lamp faces go in `LAMPS` for GS3's glows.
    - **Upper deck:** a horseshoe (sidelines + south corners), capped where it stops (north corners, both sides of the south building). The corners get a concourse fascia with a glass band.
    - **North:** a concourse wall and the curved board lowered to y 16–34.3 on offset 28.6, just above the north stands.
    - **South centre:** glass concourse, the board (50 × 12.65 m) and the end-zone building (64 × 8 × 16 m) with 7 banner boxes.
    - **Seats:** Federals' seat texture layout (checked on the retail `seats` node: back v 0 → 0.5, pan v 0.5 → 1, u = 2 per metre).
      - Whole seats with a 1.2 m aisle every 2 loop segments; u restarts per section.
      - The slope below is one plane per section through the treads' rear corners.
      - 2,154 rows and about 44,250 seats (real capacity 64,628). `SEAT_SPANS` is kept for the GS3 crowd.
  - **Writer:**
    - **Groups:** `seat_navy` [88, 89], `seat_red` [56], `slope` [41, 24], `wall` [54, 26], `ribbon` [53, 87], `glass` [59, 77], `dark` [75, 94, 68], `white` [65, 66, 33], `lamps` [100] (gain 0.85), `steel` [79, 31, 93, 83], `concrete` [23, 61, 58, 21, 22, 25].
    - Seats use the model's per-seat UVs and `SEAT_TINT` (navy 0.012/0.030/0.120, red 0.32/0.035/0.03).
    - Non-seat groups prefer draws in nodes before the seat nodes (README rule 9). Every non-seat group landed in nodes 1–31, all before `seats` (node 40), except the lamps (node 45, on the canopies, never behind a seat).
    - **Budget:**
      - navy 18,810 vertices in two draws: draw 0 used 15,497 of its 15,499 indices, which is index-bound, as the README warns for seats.
      - red 576; every other group under half its windows.
    - **Verify:** 1,540,699 bytes changed, **0 outside allowed**.
  - **Packages:** day 17.2 MB, afternoon 17.2 MB, night 19.0 MB.
    - The stand-in install verified and read back all three rows.
  - **Checks:**
    - `checks/GS2_views.png` / `GS2_views_b.png`: perspective renders from the photo viewpoints (`render_views.py`, raster2.c z-buffer).
    - `checks/GS2_render_back.png`: the same views read back from the built bytes.
  - **Kit:** `~/Downloads/2k8Textures/Gillette GS2/`.
  - **Held for GS3** (after the GS1 result):
    - moving Federals' floodlight rigs and glow sprites (`|lights`, `lights12`, `pPlane*`; 831 flare records) onto the 24 racks;
    - the crowd from `SEAT_SPANS`;
    - per-vertex lighting (aovis patch + ground shadows + Foxborough sun in `dry.StdS`);
    - the live scoreboard digits.

- **GS2 in game (user, 2026-10-15, Xendroid / Android Xenia fork, 3 day screenshots): loads and works.**
  - The seat rows render with no see-through or flicker. Aisles, red club blocks and navy tiers read correctly.
  - The north board sits just above the north stands with the lighthouse top above it. The two game screens draw on the board at x ±20, at the game's own fixed screen size.
  - The south board shows the third game screen, under the end-zone building with its banner boxes.
  - **To fix in GS3:**
    - Federals' floodlight glows hang as bright streaks in the sky above the canopies.
    - Open gaps at the north-west corner (between the upper-deck end and the north board) and beside the south building show the surroundings: green hills plus a white structure. Gillette sits in flat parking / Patriot Place, so the surroundings set needs replacing eventually.
    - No crowd; flat lighting.

- **GS3 (2026-10-15), from user photos 10/11 + the GS2 screenshots; not yet tried in game:**
  - **Model** (GS2 kept as `gillette_model_gs2.py`):
    - **Light truss:** replaces the white slab canopy. A steel box beam (offset 45, y 53.4–56.6, 1.6 m deep) runs along each sideline run on raked arms from the deck rim every 3 segments, with a lamp strip on its face and end caps. `LAMP_ROWS` drives the glows.
    - **North gateway:** the north lower-bowl sections with |x| < 9 are removed. The gateway has side walls in the lower-bowl profile and a bridge (steel + ribbon, y 8.5–12.4).
    - **North-corner towers:** on the north segments the board doesn't span. Glass and concrete bands from the lower-bowl rim to y 42, 22 m deep, with roof, outer wall and end walls.
    - **South building:** now 68 × 11 × 26 m, closing the slots beside it.
    - Seats: 43,104 in 85 sections.
  - **Glows** (`gillette_glows.py`):
    - All 831 Federals sprites move: 758 material-12 glows go two rows per truss (379 each), half size 200 cm, facing inward and 0.45 down. The 73 material-10/11 quads park zero-size 1 m behind the strip.
    - `|lights` / `lights12` have identity hierarchy transforms, so raw positions are world.
    - All 831 flare records follow their sprites (unique greedy match; some old centres coincide).
    - The 4 lightbank markers go to the truss quarter points.
    - `light_banks` and `lightbank_on_capitol` (lamp-panel geometry) are hidden by indices.
  - **Crowd** (`gillette_crowd.py`):
    - One spot per seat on the pan centre, +10 cm; 43,104 spectators.
    - Our 85 sections are split along their rows at the median until they make up the template's 261.
    - Section records follow the Cleveland layout (corners back → front, centre/radius, the template's w0 and flags, facing octant).
    - The seat table's lightmap UV is the lit texel. The header seat count is lowered and unused slots zeroed; length unchanged.
    - Plan: `checks/GS3_crowd.png`.
  - **Verify:** 1,628,055 bytes changed, **0 outside allowed**. The stand-in install read back the SCNE and crowd in all three rows.
  - **Packages:** 17.8 / 17.7 / 19.6 MB.
  - **Kit:** `~/Downloads/2k8Textures/Gillette GS3/`.
  - **Next (GS4):**
    - real lighting: aovis patch per vertex, ground shadows fitted to Federals' ground_aovis texel size, Foxborough sun in `dry.StdS`, `STADIUM_AZ` −17.75;
    - live scoreboard digits on the boards;
    - the surroundings (hills → flat parking / Patriot Place) via the exterior set + the xex chooser patch (README section 7).

- **GS3 in game (user, 2026-10-15, Xendroid, day + night screenshots): works.**
  - The crowd sits in the seats on every tier. The game screens draw on both boards (team logo at night).
  - The north gateway shows the surroundings through it.
  - **Still to fix:**
    - **Steam puffs** from Federals' 4 steam emitters (`emitter_steamA01/A02/A03/B01`, hierarchy world positions x ±81–84, y 27, z −61 … +62, now behind our suite facades). Fix as Cleveland WM79: move the emitters' hierarchy vectors 1 km under the field.
    - A few small bright sparkles at stand level at night. Source not identified yet: candidates are lens flares or the celebration effect nodes (sparklers at y 45–47, z −133 … −144; fireworks at the ends).

- **GS3b (2026-10-15): GS3 + steam fix + screen-size test.**
  - **Steam:** the 4 steam emitters' hierarchy vector_a/b y set to −100000 cm (Cleveland WM79); read back OK.
  - **Jumbotron records:** each `STADIUMPREPAREJUMBOTRONS` section (5 records) is laid out as value-then-label: POSITION (0x801f78b9), forward (0xa7cff784, unnamed), UP (0xed7eea1a), RIGHT (0x439eb7a4), then a 5th (x, y, 1) labelled 0x1b12e734 (unnamed).
  - **The 5th value:**
    - Federals: north (121.0, 83.2), south (105.7, 119.9).
    - Other donors: Memorial (93.9, 85.4), Metro (117.3, 106.8), Landmark (76.3, 69.4), Liberty Park four screens (79.6–123.1).
    - In GS3 the north screens measured about 12.9 × 8.6 m and the south about 25 × 13 m, so the value doesn't map linearly to width × height.
    - **Test:** right-hand north screen (k0) x × 2, left-hand (k1) y × 2, south unchanged. The user compares with GS3.
  - **Night sparkles in GS3:** probably the crowd's camera flashes. Asked whether they flicker.
  - **Kit:** `~/Downloads/2k8Textures/Gillette GS3b/`.
  - **Aerial photos 15–17 received** (for the surroundings and the south building):
    - **Surroundings:** forest all round, with parking lots east and west, Patriot Place buildings south of the lighthouse plaza, a practice bubble and a water tower to the north-east.
    - **North end (lighthouse end):** a glass-fronted entry building with the lighthouse in front of it.
    - **South end:** the banner building, with practice fields beyond.

- **GS3b in game (user screenshot, night, north board):** the size test settled the 5th jumbotron value.
  - It is (width, height): linear and independent per axis.
  - On the north board about 0.135 m per unit: 241.9 × 83.2 measured about 33 × 11.3 m against the 18.3 m board.
- **GS4 (2026-10-15):**
  - **Screens:**
    - k0 is the north centre video (x 0, y 25.15, z 91.2 m), size (224, 126), about 30 × 17 m. Forward / UP / RIGHT records and the marker rotation rows are set to face −z squarely.
    - k1 is hidden at (0, −1e7, 0) cm.
    - k2 (south) keeps its width; height × 0.95 → (105.7, 113.9).
    - All five section labels are asserted.
  - **Model:** a glass-fronted building behind the north board (offset nb_off + d + 0.5 … +14, ground to the board top + 1.2 m, end walls), from aerials 15/16. The gateway now looks into it.
  - **Uniform** (`uniform_numbers.py`): the Patriots number package `uniform_number_04.iff` (row 862), taken from **0A.v5**.
    - All 20 textures (10 colour DXT1 + 10 normal DXN) squashed to 82 % of the glyph height, anchored 40 % high. Colour uses NEAREST, normals BILINEAR on a flat background; every mip regenerated (majority).
    - The "0" goes from w/h 0.60 to 0.73 (real 2026 numbers about 0.73).
    - Package 1,601,536 bytes; installed by append like the stadium.
    - Before/after: `~/Downloads/2k8Textures/numbers_before_after.png`.
  - **The user's "test folder" `0A` is the Aug 17 one, not 0A.v5:** row 1449 shows the REDCOATS wordmark there and PATRIOTS in v5, and 862 differs too. GS4's plan is built from 0A.v5, so the user must rename it to `0A`.
  - **Verify:** 0 outside allowed. The stand-in install from 0A.v5 read back all 4 rows (445 / 1001 / 1430 / 862) with a strict footer.
  - **Kit:** `~/Downloads/2k8Textures/Gillette GS4/`.
  - **Open:**
    - **Helmet logo:** the Patriots crest already fills its texture (x 2–509), so a bigger logo needs the shared decal box in `global.iff` `helmet_00`, which changes every team. Per-team (HLB) needs APF Native code; the user plays on Xendroid.
    - **Shoulder pads / neck:** player-model geometry, not attempted.

- **GS4 rebuilt (2026-10-15, user):** numbers with **averaged (box) mips**: `uniform_numbers.MIP_MODE = 'box'`, PIL BOX resize per level, replacing majority.
  - **Source:** the user's own Patriots digits as installed in 0A.v5 (row 862), which decode to the pure 4-colour masks. The uploads' `859_number_1/7` PNGs carry anti-aliasing, so v5 is the cleaner source.
  - **Mip check:** `~/Downloads/2k8Textures/numbers_mips_majority_vs_box.png`. v5's mips already showed DXT1 red + green → olive blends at 64 px.
  - **Package:** 1,603,584 bytes; the stand-in install from 0A.v5 read back all 4 rows.
- **Lighting levers found (for GS5):** `dry` / `rain` / `snow.StdS` (416 bytes, per stadium and time of day) are data-only light rigs inside the packages we already rebuild, so they work on Xendroid.
  - **Layout:** two blocks at 0x00 and 0xA0. Each has:
    - an RGB at +0x00 (day 0.42 grey; afternoon 0.26 / 0.23 / 0.10; night 0);
    - the sun direction at +0x10;
    - an HDR sun colour at +0x20 (day 3.05 / 3.05 / 2.70; afternoon 4.45 / 4.10 / 2.45);
    - +0x30 (24 / 77);
    - +0x40 = 40;
    - an up vector at +0x50;
    - a sky colour at +0x60 (day 1.40 / 1.65 / 2.05);
    - a scalar at +0x70;
    - an RGB at +0x80;
    - (200, 0.001, 1) at +0x90.
  - **Tail:** 0x100 … 0x18F (exposure / bloom / colour?) and 0x190 (9900, 37500, 0.14, 0.36), which reads like fog start / end.
  - **Field meanings are unproved.** Map them with A/B builds against the 2K5 broadcast references (`docs/modern_color/README.md`: turf HSV about 82° / 0.42 / 0.45, neutral whites, skin 120–158 / 86–113 / 69–86).

- **Helmet HM1 (2026-10-16, user: "update the helmet models to look more like current-day NFL helmets"):** `helmet_warp.py`, `helmet_kit.py`.
  - **Scene:** global.iff (row 1310) / `helmet_00` SCNE, 874,112 bytes.
    - `helmet_hi` has 3,856 vertices in 13 draws: material 0 pads / chin, 1 shell, 2 logo carrier, 3–9 stickers, 10 / 11 brow and inner pads, 12 visor.
    - `helmet_lo` has 799; there are 30 cage nodes and a visor.
    - Everything is snorm16 × 4 with a per-node box in the POSITION declaration (+0x10 centre, +0x20 scale). POSITION.w is the decal side flag; NORMAL.w and TANGENT.w carry U / V.
  - **The warp:** one smooth space warp applied to every node, so decals stay flush and cages stay attached.
    - Scale 1.06 about the head centre (0, 4, 1.5), plus z stretch 1.06.
    - Crown +1.0 cm, a centre ridge of 0.45 cm.
    - Rear flare 2.4 back / 1.2 down; forehead bumper +1.6.
    - Jaw flaps 2.4 down / 1.8 forward.
  - **Normals and boxes:** normals through the inverse-transpose Jacobian, tangents through the Jacobian. Boxes and bounding spheres are refitted (helmet_hi box 13.97 → 16.18).
  - **Checks:**
    - Asserted outward-only from the head centre.
    - 316,544 bytes changed, 0 outside allowed.
    - The package is global.iff, 25.1 MB. The stand-in install of GS4 + helmet read helmet_00 back byte-identical.
  - **Kit:** a second plan in the GS4 kit, `gillette_gs4_with_helmet_hm1_plan.json`. Before/after render: `checks/HM1_before_after.png`.
  - **Limits:** same topology, so silhouette only. Real SpeedFlex details (the forehead flex cut-out, a smaller ear hole, vents) would need new geometry, which is a PC-only (append-grown SCNE) job like HLB.

- **HM1 shelved (user, 2026-10-16):** "the helmet just looks bigger in your preview, maybe we wait until the pc version".
  - **Reference photo:** a 2025 Patriots player in a SpeedFlex. Its signatures are the faceted shell with a raised centre seam, the forehead flex panel, a small ear hole, wide flared jaw guards, and an oversized mask.
  - **PC-only plan:** a new helmet mesh, append-grown SCNE as HLB did. Decals rebuilt on the new shell; logo per team.
  - The GS4 kit keeps the HM1 files but its READ ME marks them shelved.

- **GS4 rebuilt with photo items 1–6 (2026-10-16, user, before testing GS4)** (model saved as `gillette_model_gs4.py` first):
  1. **Red upper sections:** sideline upper-deck sections whose midpoint is within 14 m of the side zone's north end (`red_upper_z`).
  2. **Ribbons:** on the club riser top 1 m, the upper-deck front fascia, and the south-corner concourse.
  3. **Club scoreboards:** two on the west sideline at x 76.3 m, z ±27.1, y 19.2, 7.2 m wide, on dark backing boxes.
  4. **South corners:** open steel frames with recessed glazing at offset ca + 3, floor slabs, edge beams and columns at every loop point.
  5. **North gateway:** an arched truss under the bridge (spring 4 m → crown 8.5 m, both faces). The glass building is skipped on the gate segments, with a passage ceiling at 11 m and building above.
  6. **Live digits:** Federals' scoreboards `polySurface17854` / `17856` (face material 94 / texture 126 HOME-AWAY-DN-YDS-QTR-BALL ON, digits 103–116 / texture 141) are moved rigidly onto the club boards by `move_boards`.
     - The donor plane is a PCA of the face vertices with the sign from the vertex normals.
     - Uniform scale ×0.238. Normals (snorm 10:10:10, top bits kept) and tangents are rotated.
     - The ad draws (materials 101, 102) are hidden by indices.
     - **Material 94 removed from the `dark` group:** it is the board face's own material. Re-tinting it would have blacked out the board.
  - **Jumbotron k1:** now the north club board's video (28.8 × 19.8 units, the donor board's own scale), facing −x.
  - **Verify:** 1,666,698 bytes changed, 0 outside allowed. The stand-in install from 0A.v5 read back all 4 rows.
  - **Kit:** the GS4 kit rebuilt in place. The HM1 plan is regenerated against the new packages (still shelved).
  - **Preview:** `checks/GS4_render_back.png`.

- **GS4c (2026-10-16, user's GS4 screenshots: "the video doesn't quite fit")** (model saved as `gillette_model_gs4b.py` first):
  - Measured from the screenshots: north video ≈ 93% of the 18.3 m board height (0.135 m/unit confirmed); south video ≈ 0.50 × 50 m wide, 0.93 × 12.65 m tall at (105.7, 113.9), i.e. 0.238 m/unit across and 0.1036 m/unit up.
  - North: `JUMBO_SIZE[0]` = (237, 133) → 32 × 17.95 m. The board is black only for the centre 33 m (`nb_screen_w`); the rest is navy `ribbon` panels. The north end is straight for |x| < 20 m, so the flat video plane fits.
  - South: `JUMBO_SIZE[2]` = (103.4, 115.8) → 24.6 × 12.0 m. The black screen is 26 m (`sb_screen_w`), with navy panels to the 50 m board width.
  - Numbers package reused unchanged from GS4. Verify: 1,666,745 bytes changed, 0 outside allowed. Source rows identical to GS4's plan.
  - Art templates: north panels now 2048 × 940 (39.9 × 18.3 m); added south_board_left/right 1024 × 1080 (tex 22).
  - Preview: `checks/GS4c_screens.png`.
  - Sandbox note: `/tmp` was wiped between sessions; `/tmp/v5` is no longer needed because the user's `test folder/0A` is now the v5 index.

- **GS4d (2026-10-16, user's end-zone photos)** (model saved as `gillette_model_gs4c.py` first):
  - **South (photos 2/4):** the camera horizon comes from the soccer goal (2.44 m crossbar).
    - New tier `lower_s` (15 rows from 4.6 m, rise 0.42) on a field-level glass lounge (`lounge_glass` 1.4–3.4 m), with a stand-front ribbon. Sections whose segments are all `south_centre` use it (`SOUTH_S`).
    - Step walls to the full corner bowls; a walkway to the board, with a ribbon under it.
    - Board: `sb_off` 16, `sb_y0` 11.5.
    - Banner building:
      - base box (below the corner seats' top only inside the tier) and upper box to the board top;
      - pylons at |x| 12–19.5 to 35.5 m;
      - steel sign beam at 31.9–34.6;
      - dark recess behind;
      - wings to 26.5 m (below the corner upper-deck soffit);
      - six banners, 2.75 × 7.0 m at a 3.35 m pitch, recorded in `BANNERS` (banner 1 on the west/left).
    - The old roof banner boxes are removed.
  - **North (photos 1/3/5):** sizes are measured against stand tops and the board's own 18.3 m height.
    - `nb_y0` 22 (estimates ran from 20 to 23.4).
    - Dark recess under the board (`board_mask`).
    - Sponsor strip, 52 × 2.6 m, at 16.4–19.0 m.
    - Clocks at x +4.2 (play) and −12.2 (game), y 13.6.
    - Gateway centred at x −20 (`gate_x`; east = right of the lighthouse from the field).
  - **`render_views.render` was mirrored** (it put +x on screen right when facing north). Fixed. Earlier check images are mirrored east–west.
  - **Build:** verify 1,674,197 bytes changed, 0 outside allowed; source rows identical to GS4; numbers package reused.
  - **Templates:** `wordmark_sign` replaced by `sign_gillette` (tex 35) + `sign_stadium` (tex 38); added `north_ad_strip` (tex 93); `glass_building` moved to tex 34.
  - **Preview:** `checks/GS4d_render_back.png`.

- **Banner art (2026-10-16):** the user's six-banner strip (`data/art_src/banners_strip_user.png`, 1500 × 500) was cut into `gillette-art/banner_1..6.png`.
  - Crop: navy outer edges, x (2–240, 252–491, 503–742, 754–993, 1005–1244, 1256–1497), y 9–490. Output 400 × 808, Lanczos.
  - The art is 1:2.02, so the banner geometry changes to 2.75 × 5.56 m, hung 0.3 m under the beam (`banner_h`, `yb0`; takes effect from GS5). The banner template is now 400 × 808.
  - Also fixed `BANNERS` order: banner 1 is at −x (east), which is on the left as seen from the field facing south.

- **Sign art (2026-10-16):** the user's lockup (`data/art_src/gillette_lockup_user.png`, navy on white) is cut by `cut_signs.py` into four files in `gillette-art/`:
  - `sign_gillette` (1791 × 512): navy, with a white outline;
  - `sign_stadium` (1862 × 400): navy, with a white outline, for the north board top;
  - `sign_stadium_white` (2034 × 400): white letters, for the south beam face (photo 4);
  - `glass_building` (2048 × 512): the whole lockup, with the background transparent by flood fill so the badge whites survive.

  The real word proportions are about 3.5:1 and 4.65:1, so the planned sign rectangles were updated to match:
  - south: Gillette 10 × 2.85 m on the beam top, STADIUM 11 × 2.35 m on the beam face;
  - north: Gillette 13 × 3.7 m and STADIUM 15 × 3.2 m.

  Both STADIUM variants fit in tex 38. The 300 × 300 lighthouse logo is kept in `art_src` but not used yet.

- **GS5 (2026-10-16): the user's art in the game.**
  - **Art fixes (photo 12):**
    - `cut_signs.spaced()` re-lays STADIUM letters (connected components) with a gap of 0.55 × the mean letter width, in pale grey-white (8.36:1).
    - Banners' navy shifted from (18, 56, 99) to (22, 36, 74).
    - Banners are now 3.05 × 6.16 m at a 3.4 m pitch, from the ledge up, with grey hanger plates to the beam; the recess is grey (steel).
  - **Textures (`gillette_art.py`):** each texture's only user is the material we fill.
    - tex 80 (DXT1, mat 62): banners in a 3 × 2 grid of 341 × 512 cells.
    - tex 35 (DXT5, mat 36): Gillette, 2 strips.
    - tex 38 (DXT5, mat 37): navy STADIUM (2 strips) and white spaced STADIUM (3 strips).
    - tex 34 (DXT5, mat 35): the lockup, 2 strips.
    - Transparent texels carry the nearest letter colour.
    - The statue shader 139c83a5 (mats 36/37) also gets flat DXN normals (tex 36, 39) and uniform 8-bit maps (tex 37, 40 = 48).
  - **Written into SCNE part1** (`texture_block`, same file in all three times of day); `make_kit` swaps `('stadium', 'SCNE', 1)`.
  - **Writer:**
    - Art groups (`MD.ART_GROUPS`) keep model UVs and the donor tint 1.0 (no `material_setup`).
    - Placements: `art_banner` on |fountain draw 8, `art_gillette` / `art_stadium` on capitolBuilding draws 2 / 3, `art_glass` on windowbig4 draw 0.
  - **Verify:** 1,678,492 bytes changed, 0 outside allowed; source rows identical to GS4.
  - **`render_art_back.py`:** draws the art from the built scene's positions and TEXCOORD0 plus the decoded built block. Correct orientation and order. Output: `checks/GS5_art_render_back.png`.
  - **Untested in game:** the alpha-test of the statue / window shaders on our cut-outs, and brightness at tint 1.0.

- **GS6 (2026-10-16, user photos 13–16: lighthouse and north exterior).**
  - **Lighthouse (`chamfer_prism`):**
    - OSM footprint: chamfered square 11.6 m across with 3.6 m chamfers (`lh_a0` 5.8, `lh_c0` 2.55).
    - Taper 0.95: from afar (photo 13) it is nearly straight; the strong taper in photos 14/16 is perspective.
    - Pale glazed chamfers (steel group).
    - Glass band 55.2–59.7 m, balcony slab and glass rail, lantern cab to 64.9 m, flat roof to 66.4 m.
  - **Glass building:** steel / slab at `gb_glass_y0` 18.5 m; the facade is now in the steel tone (photo 14 reads pale), with a dark open level set back 3 m beneath it.
  - **Exterior signs:**
    - Gillette 13 m over a navy 18 × 3 m plate carrying the white spaced STADIUM (15 m), at the lighthouse x ± 24 m, on the roof edge (photos 14/15/16).
    - They replace the `glass_building` lockup. Tex 34 / mat 35 are no longer written; the window draw is hidden.
  - **North board-top words:** 11.5 m each, centred at x +8.6 (Gillette) and −10.6 (STADIUM), flush with the lighthouse (photos 1/13).
  - **Verify:** 1,683,822 bytes changed, 0 outside allowed. Check image: `checks/GS6_vs_photos.png`.

- **GS6b (user feedback on GS6):**
  - **Lighthouse:**
    - Taper 0.75 (wide base, then tapering).
    - Terrace widest at 1.18 × top; cab 0.86; roof cap 0.95; cab and band in pale (steel).
    - Ladders (`ladders()`): pale panels 2.6 m tall with 0.45 m navy rungs on each chamfer. The chamfer face is now navy (ribbon).
  - **North board-top words:** raised `nb_sign_lift` 1.6 m on steel posts and a rail.
  - **Verify:** 0 outside allowed. Check image: `checks/GS6b_vs_photos.png`.

- **GS7 (user GS6b screenshot: a see-through sliver at the sideline/corner junction).**
  - Radial end walls, both faces, at each sideline-run end:
    - from ca to the upper-deck back, between `lower_top` and the deck soffit;
    - and below `lower_top` down to the ground.
  - Cause (likely): one-sided outer facades plus an open radial line of sight along the club / suite levels into the corner. My check renders draw double-sided, so they did not show it. A culled model render (no holes found) is in the notes.
  - Verify: 1,693,177 bytes changed, 0 outside allowed.

- **GS8 (2026-10-17, user: "missing a real Gillette feel"; uniform photos).**
  - **LED ribbons:**
    - New part `led` for the bowl ribbons (lower-bowl back, club riser, suite bands, upper-deck fascia, south stand front, under the south board, gateway bridge, corner ribbon). `band(..., led=k)` gives tiling UVs: u = arc / (8 × height), v = design strip k/4.
    - Group `art_led` uses mats 53/87 (tints 1.0).
    - Textures: tex 64 (256 × 128, only user 53) and tex 116 (256 × 256, only user 87), each with 4 designs in quarter strips (`gillette_art.led_atlas`, our procedural team-colour graphics). Tex 65 (53's normal) flattened.
    - The flat navy panels (`ribbon` part) move to mats 73/27.
  - **Glass** colour #1f2d3a → #4a5e72.
  - **Numbers:** `ANCHOR` 0.40 → 0.12 (cache keyed by anchor).
  - **Renderer:** `render_art_back.paint` now wraps u (tiling).
  - **Verify:** 1,694,281 bytes changed, 0 outside allowed. Check image: `checks/GS8_render_back.png`.

- **GS9 (2026-10-17): photo ads, wall wraps, lighting pass.**
  - **Art:**
    - From `data/art_src/photo_north_night.png`:
      - sponsor strip crop (368, 369, 864, 394) → `north_ad_strip.png` → tex 93 / mat 72, 4 strips, 52 × 2.6 m;
      - Toyota crop (719, 444, 902, 455) → tex 52 / mat 45, a 16 m sign on the bridge face.
    - Wall wraps: our procedural `wall_design` 0/1 → tex 95 (mat 73) and tex 17 (mat 27), 2 strips, 6 m tile. Part `wallart`. Flat navy panels moved to mats 54/26.
    - LED design 2 is now a stats ribbon.
    - Flat normals for tex 94, 53, 96, 18.
  - **Lighting (`gillette_shade.py`, the Soldier method):**
    - Suns (`SUN_TIME` day 13.0, afternoon 15.0 EDT):
      - day (0.351, 0.636, −0.688), true bearing 189°, 39° up;
      - afternoon (0.763, 0.492, −0.419), 223°, 29° up.
      - A 4:25 pm sun (17° up) shaded the whole field.
    - Patch: stadium_aovis (32, 4) 64 × 16 (only the moved scoreboards use the float16 lightmap among kept nodes).
    - Per-vertex lightmap UV per time of day: `fill_scene` records each filled window, then `apply_lightmap` writes TEXCOORD0.zw. Three scenes, one per time of day.
    - Crowd at head height. Seats lifted 70 cm; the slope uses the no-seat maps, smoothed.
    - Night: 10 flood banks from `LAMP_ROWS`, `FLOOD_REF` = p90 on the seats, `write_night_radiance`.
    - `dry.StdS` sun at 0x10 / 0xB0.
    - ground_aovis at 18.25 cm per texel (`tools/fit_ground.py` on Federals' afternoon: 1,107 mismatches vs 1,493 at 18.0; no flips), c1 135 in shadow. Thin lit leaks closed with a 21 px max/min filter.
    - Shadow maps are orthographic depth renders via ext/raster2 (all maps in ~2 s), cached in `/tmp/gs/shade_cache.pkl`.
  - **Packages:** each time of day swaps the SCNE part0, CDAN, stadium_aovis part1, ground_aovis part1, plus dry.StdS (day/afternoon) or stadium_radiance (night), plus SCNE part1 (art).
  - **Verify:** 0 outside allowed per time of day.
  - **Checks:** `checks/GS9_render_back.png`, `checks/GS9_lighting_preview.png` (model shaded from the same lightmap values).
  - **Not done:** StdS colour / exposure fields (still unproved); the north board's flank panels still navy.

- **GS10 (2026-10-17, user's GS9 screenshots and photos 30/31).**
  - **Z-fighting fixes:**
    - The north board face pieces are pushed 0.25 m toward the field. They were coplanar with the north-corner tower bands at offset `ca` = `nb_off`.
    - The GS7 sideline end walls are skipped at the north ends, where they doubled the upper-deck support wall.
  - **North board side panels (`art_board`, mat 28 / tex 19, 1024² DXT1):**
    - Cut from `photo_north_board_day.png` (left 140–400 × 722–1012, right 1395–1920 × 722–1012) and `photo_north_board_sendoff.png` (Suffolk / WIN 150–256 × 66–202).
    - Top half of the texture = left panel, bottom half = right.
    - Curved 12-point UV grids hug the screen edge at `s_mid ± hs`, 7 cm proud. Height = board − 1.4 m LED band. Widths: aspect × height (left 28.3 m, right 30.6 m).
    - A 1.4 m LED stats band (LED design 2) runs the full board width at the bottom.
  - **Re-cuts** from the day photo: sponsor strip (304, 1120, 1474, 1182); Toyota (1079, 1335, 1499, 1362).
  - **Blue signs:** `sign_gillette_blue` / `sign_stadium_blue` (navy → royal (29, 67, 200), outline kept). Gillette atlas: navy rows 0–256, blue rows 256–512.
  - **Wall wraps:** tiles of 16 m (sides) and 24 m (ends). Sides: plain navy with one PATRIOTS. Ends: red with a small NEW ENGLAND (photo 29).
  - **Verify:** 0 outside allowed per time of day. Check image: `checks/GS10_render_back.png`.

- **GS11 (2026-10-17, user photos 33-38: board shape, ads vs live info, red/white/blue wall).**
  - **Live boards:** `BOARD_MOVES` → `nb_score_l` / `nb_score_r`.
    - Federals' 2 score/clock boards (face aspect 0.735) are placed 12 m wide (scale ~0.397) on the north board, 0.3 m from each side of the video screen.
    - z is pulled forward by the corner-curve drop (`dz`) so the flat face never intersects the curved board.
    - The club boards keep only their dark boxes (k1 video still on the north one).
  - **Ads:** 4 columns (`board_ad_1..4.png`, cut from photos 34/33/33/31) fill the rest of each flank. They are 2 × 2 cells in tex 19 (`board_atlas` / `board_uv(k)`).
  - **Board shape:**
    - The board box (back, top, bottom, end caps) is now black (`dark`).
    - The dark wall under the board is replaced by an open steel gantry: beams at the floor and under the board, columns every 2 loop points.
    - `north_corner_mask` (north segments not under the board): the upper deck wraps round them (seats 47,084, 91 sections). The south-corner steel-frame concourse is used under the deck; the GS3 corner towers are disabled.
  - **Wall wraps:** red pads, white-navy-white bands every 6 m, white words (2056 × 240 design at true aspect), 12 m tile.
  - **Verify:** 0 outside allowed per time of day. Check image: `checks/GS11_vs_photo.png`.

- **GS12 (2026-10-17, user: the ads are tilted/curved wrong; the wall wrap still wrong).**
  - **Board ads:** rectified with a 4-point perspective transform to 512 × 600 flat images (`board_ad_1..4.png`), then mapped flat onto the curved grid. Corner quads:
    - photo 34: moderna/WIN (261,240) (440,255) (435,459) (254,454);
    - photo 33: Suffolk/BofA (309,443) (421,447) (416,587) (299,586);
    - photo 33: Ariens/Dunkin (974,436) (1092,427) (1100,574) (981,578);
    - photo 31: Boston/Bud (1690,720) (1910,718) (1913,1010) (1692,1012).
  - **Wall wrap (photo 34):** navy, white star fields, the user's crest, a slanted red-white-red band and PATRIOTS. 2400 × 240 design (10:1), 14 m tile, the same all round.
    - The crest is the user's mask `edits/logo_l0.png` recoloured: B = navy, R = red, G = white; black background → transparent.
  - **Verify:** 0 outside allowed. Check image: `checks/GS12_render_back.png`.

- **GS13 (2026-10-17, user: model renders 39-42, photo 43 (wall), logo PNG).**
  - The renders are a third-party 3D model, used only as a shape reference; nothing was taken from the model files. Renders 2-4 show the older south end.
  - **Wall:** `wall_design` now has NEW ENGLAND PATRIOTS, a star row, red/white horizontal stripe panels and the user's logo (`data/art_src/patriots_logo_user.png`), in a 14 m tile.
  - **South field lounge:** recessed (`lounge_recess` 5.5 m). Glass runs 0 → 3.7 m at the recess offset, with an overhang soffit back to the fascia.
  - **Verify:** 0 outside allowed. Check image: `checks/GS13_render_back.png`.
  - **Noted from the renders, not built:**
    - a narrow seat tier between the sideline suites and the upper deck;
    - the board sitting on a vented box over the south stand.

- **GS14 (2026-10-17, user: "stripes a lot longer"; build the mezzanine and the vented box).**
  - **Wall:** 24 m tile (4114 × 240 design). Long red bands (y 0.30–0.70) with a white centre stripe (0.45–0.55) over x 0.27–0.66 and 0.76–1.0, on dark navy. Short panels: NEW ENGLAND PATRIOTS, stars, logo.
  - **Mezzanine:** `mezz` tier (o0 32, y0 28.6, 5 rows), sideline runs only. LED fascia, soffit, loge glass behind, end caps. Upper deck y0 28.5 → 34.0.
    - Seats now 48,764 in 107 sections.
    - Steel group 3,842 of 4,300 vertices (tight).
  - **South:** `sb_y0` 11.5 → 14.0, on a dark box with steel slats every 1.6 m plus the LED ribbon. Beam, pylons and wings +2.5 m.
  - **Verify:** 0 outside allowed. Check image: `checks/GS14_render_back.png`.

- **GS15 (2026-10-17, user's in-game afternoon shots of both ends + photos 47/48).**
  - **North video is ~58 m wide in game.** It spans the area between the GS11 ad columns, so across it is ~0.245 m/unit (like the south's 0.238). The GS4 north calibration of 0.135 was wrong across; up it is about right.
  - **Board layout:** `nb_screen_w` 58. Ads fill out to the board ends. `BOARD_MOVES` returned to the club boards (live digits there again).
  - **Tex 19:** now 8 cells of 256 × 512. South ad columns (cells 4/5) are cut from `photo_south_board.png` (231, 257, 341, 410) and (781, 256, 888, 410), 0.72 × the board height wide, beside the screen. The viewer's left facing south is −x.
  - **South vented box:** concrete instead of dark.
  - **Gantry:** a glass inner face at `nb_off` + depth + 0.5, from `lower_top` + 2.5 to `nb_y0` + 0.5.
  - **Shade:** `SKY_LO` 140 → 175. Glass #4a5e72 → #7d90a3.
  - **Verify:** 0 outside allowed. Check image: `checks/GS15_render_back.png`.

- **GS16 (2026-10-17, user photos 49/50: "much more open on the south end").**
  - `upper_mask` is side runs plus the north corners only (south corners dropped).
  - The south corner concourse is two levels capped at `lower_top` + 9.6, with a terrace rail, columns every 2 points, and a catwalk at ca + 9–11.5 m, y `lower_top` + 14.
  - Banner-building wings removed.
  - Seats 40,254 in 97 sections.
  - Verify: 0 outside allowed.

- **GS17 (2026-10-17, user: the north end is more open too).**
  - North corners get the `ncorn` tier (o0 31, y0 23, 12 rows, R 0.5) in place of the full upper deck. The upper-deck loop runs per tier (side → `upper`, `north_corner_mask` → `ncorn`). The corner concourse sits under the ncorn soffit (21.5 m).
  - `up_back` / `up_top` are recomputed for the truss after the loop.
  - Seats 37,236.
  - Verify: 0 outside allowed.

- **GS18 (2026-10-17, review items 1–5).**
  - Exterior signs: roof → `y1n` − 10 (on the facade); posts removed.
  - Bridge: concrete face, Toyota sign as wide as the bridge (arc length − 0.6).
  - Truss: h 3.2 → 1.5, d 1.6 → 0.8; arm radius 0.45 → 0.22.
  - `red_z` 27.4 (20-yard lines).
  - Lighthouse: glazed band and cab now in the `lamps` group, balcony and roof in `white`, body #ecebe4.
  - Verify: 0 outside allowed. Steel 3,442 of 4,300 vertices.

- **GS19 (2026-10-17, photos 51-53: "the upper level is longer").**
  - `wrap` = corner segments with |x| ≥ `upper_wrap_x` 30 carry the full upper deck (about half of each corner arc).
  - `ncorner` and the south-corner concourse exclude them. Wrapped corners get the concourse up to the upper-deck soffit.
  - The truss stays on the sideline straights.
  - Seats 48,764. Verify: 0 outside allowed.

- **GS20 (2026-10-17, user: the wrap goes too far round at the north end).**
  - Separate wrap thresholds: south |x| ≥ 30, north |x| ≥ 38.5 (`upper_wrap_x_n`).
  - Seats 46,056.
  - Verify: 0 outside allowed.

- **GS21 (2026-10-17, first in-game night screenshots: the stand structure is near black; crowd orange).**
  - `NIGHT_RAD` stands (6, 30) → (48, 120); crowd (14, 46) → (40, 85). WARM (1, 0.93, 0.82) → (1, 0.98, 0.93).
  - The low end acts as an under-deck light floor, since the truss floods can't reach under the decks.
  - Open question: the north video showed black in all the night shots (it worked in the afternoon). It may be camera or replay-dependent. Not changed.
  - Verify: 0 outside allowed.

- **GS22 (2026-10-17, GS21 night screenshots).**
  - At night only jumbotron k0 stays black; k1 (club board) and k2 (south) play. So k0 ↔ k1 are swapped: k1 → `north_centre` (237 × 133), k0 → the club board.
  - Night-only tint scale for glass (0.42, 0.38, 0.30) in the night SCNE (`NIGHT_TINT_SCALE`).
  - **Open: black boxes round the north-board Gillette/STADIUM at night.** The same material and draw is clean at the south (beam and building behind it). Likely the alpha-tested quad is seen against the night skybox (clear colour shows through). Not fixed yet.
  - Verify: 0 outside allowed.

- **GS23 (2026-10-17, user: cut the sign geometry to the art; the stands round the north board still wrong).**
  - **`gillette_art.sign_cutout`:** a quad strip per texture strip. Per column it takes the art's top and bottom opaque rows (26 columns, 1.2 % margin) and maps UVs to match. Used for the north-board gillette_blue / stadium words. Gillette 130 / 172 vertices, STADIUM 143 / 237.
  - **North end:**
    - The `ncorn` tier (o0 30.6, y0 15.6, R 0.52, D 0.8, 18 rows) runs over all north segments except the gateway and the wrap (`ntier`).
    - Board `nb_off` 28.6 → 46, `nb_y0` 22 → 28.5.
    - Sponsor strip at y 24.9–27.5, clocks at 24.2.
    - Light-rig masts at the ncorner midpoints, offset 52, lamp bank at 49.4–52.6.
    - East corner: a glass club building over the tier.
  - Seats 49,383. Steel 3,786 / 4,300.
  - Verify: 0 outside allowed. Images: `checks/GS23_render_back.png`, photo comparison in the kit.

- **GS24 (2026-10-17, user on the GS23 comparison: no stands under the board; boxes left of it; glass too big).**
  - `ntier` covers north segments with |x| > `ntier_x` 20 only. The gantry is under the rest of the board. Board `nb_off` 30, `nb_y0` 27.
  - GS23 masts and the Encore box removed.
  - Suite bands: glass 2.4 m × 2 with a 3 m concrete spandrel. Glass colour #34404e (night scale 0.9 / 0.8 / 0.6). The wrapped corners use the suite bands; the other corners use dark recesses.
  - Seats 48,465. Verify: 0 outside allowed.

- **GS25 (2026-10-17, drone + south-end photos 66-72).**
  - `ntier_x` 24.
  - GS15 gantry glass face removed (open behind the board).
  - Encore: segments with 24 < x < 40, z < 0 (`encore_x`).
    - Bands from `lower_top` + 9.6: concrete / glass 3.8 / concrete / glass 3.8 / concrete / glass rail. Floor 16 m deep, white canopy at +15, outer wall, end walls.
    - The south-west upper-deck wrap starts at x ≥ 40.
  - Seats 45,750. Verify: 0 outside allowed.
  - Preview note: the mirrored "Gillette STADIUM" over the north board in the art render-back is the facade signs behind the board; that render draws art without depth. In game the board hides them.

- **GS26 (2026-10-17, user photo 73: the area under the big board is a walkway, not windows).**
  - North building below the board bottom removed: the facade starts at `nb_y0`, with a soffit there; the gate passage ceiling and recess are removed.
  - Walkway deck from ca to `nb_off` + depth + 14 at `lower_top` + 2.5, with an underside and a white rail.
  - Gantry plates and the lower steel beam removed; columns and the under-board beam kept.
  - Verify: 0 outside allowed.

- **GS27 (2026-10-17, GS26 night screenshots).**
  - **Corners:** the club / suite / mezzanine block runs over side + `wrap` segments (wrap is now computed before it). `SIDE_RUNS` is the straights only (trusses). The wrap concourse frames are dropped. Seats 48,909. Steel 1,638.
  - **North video still black in every night shot**, even after the GS22 slot swap. North screen `zf` = `nb_off` − 1.0, i.e. 0.75 m proud of the board face (it was 0.15 m; the working south screen is 0.40 m) — a depth-precision test.
  - **Midfield logo:** `field_alpha.py` sets material 6 A 0.6 → 1.0 in all four field SCNEs (name ids 0x09478873 / 0x2a1c6b95 / 0x5f132f88 / 0xde584911, our rows 53 / 252 / 578 / 1333). Built with `make_kit --with-field`.
  - Verify: 0 outside allowed.

- **GS28 (user: the building right of the south board is a big slab at night).** Encore floors in `lamps` (lit interiors), white frames and mullions every loop point, an LED band (design 0) between the floors, a glass rail on top. Verify: 0 outside allowed.

- **GS28 in game (user, night + IG frames): north video PLAYS (GS27 fix: screen 0.75 m proud of the board -- the 0.15 m offset was a depth-fight). Midfield logo opaque. Encore reads OK.**
- **GS29:** `lounge_recess` 5.5 -> 1.6 with a red LED trim (design 1) on the lounge roof edge (IG frames 1/2); Encore `encore_x` (24, 36), canopy o_+4..+12 at +13.6; the SW upper-deck wrap still starts at x 40 (`encore_wrap_x`; 36 overflowed the seat windows by 48 vertices). Seats 48,909. Verify 0 outside allowed.

- **GS30 (2026-10-17, review items 1-4 + "afternoon too orange").**
  - `SH.NIGHT_LIT` groups (glass, lamps, art_gillette, art_stadium, art_banner) get the max flood / sky texel at night; `MD.NIGHT_HEX` glass #d8cfb8 (night SCNE tint from texel).
  - Mezzanine removed; `upper` y0 34 -> 29.5; suite facade capped to the deck soffit. Seats 45,978.
  - Afternoon dry.StdS = day StdS bytes (ambient 0.42 grey, sky 1.4/1.65/2.05, fog / tail) + afternoon sun dir + sun RGB (3.45, 3.3, 2.85) (retail afternoon: ambient 0.26/0.23/0.10, sun 4.45/4.10/2.45, sky 0.8/0.9/1.0).
  - Verify 0 outside allowed.

- **GS31 (2026-10-17, GS30 afternoon screenshots + photo 91).**
  - Glass: mat 59 only; tex 75 (8-bit 64x128) = `gillette_art.glass_pattern` (4x2 panes, mullions/transoms, gradient, ~30 % lit); world-space UVs (6 m x 3 m tile, along-facade u from the horizontal normal); tint calibrated on the pattern mean. Corner dark recesses -> glass.
  - Afternoon "dusk": `SH.DUSK_LIT` (glass, lamps, art signs) get the max sun/sky texel; `MD.DUSK_HEX` glass #b5a88e, lamps #fff6e0.
  - South pylons: two dark slots, white cap, reveal at beam, flagpole + flag each. South STADIUM -> `sign_cutout` (cols 12); art_gillette capacity is 172 vertices, so only the north blue words and the south STADIUM are cut-outs.
  - Encore z-fight: south-corner concourse mask excludes `encore`.
  - Verify 0 outside allowed. Glass 310 / 3474.

- **GS32 (2026-10-17, patriots.com virtual venue).** `wall_design`: navy; slanted 5-bar red/white blocks at 0-6 / 29-35 / 84-90 %; PATRIOTS; star field + logo at 36-50 %; FOREVER NEW ENGLAND; stars 91-100 %. 24 m tile. Verify 0 outside allowed.

- **GS33 (2026-10-17, virtual venue views from both sidelines; section 131/132 is west).** Press boxes (4 x 5.2 x 5.2 m concrete + glass face) on the upper-deck rim at the 50: one west (x+), two east at z +-6. Wall: stripe skew 0.12 H; stars fade (|dx| / 7 U)^1.5 toward the logo. Verify 0 outside allowed.

- **GS34:** wall stripe blocks red-white-red (3 bars, 4 % wide). Virtual-venue comparisons: `checks/GS34_vs_virtual_venue_1..3.png` (/tmp/gs/vv.py). Seen there: our seats are much darker than the real royal blue; the north board is wider and curved. Verify 0 outside allowed.

- **GS35 (2026-10-18, user photo 105 + GS34 comparisons).** South tower scaled off the 50 m board (0.039 m/px): beam (32.65, 34.85), pylons x 12-19.2 as two stepped plain blocks (inner to beam top - 0.2, outer -1.2 and set back 0.6), dark bay, banners 2.55 x 5.15 @ 3.2 from top0 + 0.25; GS31 slots/caps/flags (the "crosses") removed; flagpoles behind the beam. SEAT_TINT navy (0.028, 0.070, 0.300) royal blue, red (0.38, 0.04, 0.035). North: LED ribbon (y0 - 2.6 .. y0 - 1.2) replaces the under-board steel beam. Steel 1,520. North board is already the real 370 x 60 ft. Verify 0 outside allowed. Comparisons `checks/GS35_vs_photos_1..3.png`.

- **GS36 (2026-10-18, GS35 in-game shots + 2021 DAL broadcast frames).** Wall: one 24 m design cut into 4 quarter strips (tex 17 first, 256x64 per 6 m), laid in >=5.5 m pieces with continuous u; blocks upright. Encore 24-40 with concourse/glass/floor under it (hole). Glass pattern mullions 150 / transoms 160 (moire). Afternoon sun 15.75 h (bearing 234, 23 deg), sun RGB (3.7, 3.35, 2.7). /tmp/gs was wiped this session -- re-run tools/extract.py; numbers package reused from GS34 (re-encoding 20 textures exceeds the 180 s call). Verify 0 outside allowed.

- **GS37 (2026-10-18):** wall skew 0.35 H again (user: slanted); glass_pattern calm (gradient 118-82, mullions 112); north-corner grey blocks over `ntier` at tier back + 0.5, tier top -> board top, window bands every 4 m, roof, outer wall, end caps; south bay steel / beam dark; south STADIUM back to quads; Encore eb lower_top + 4. Verify 0 outside allowed.

- **GS38:** north-corner blocks top = nb_y0 - 1; SE corner = open walkway (decks at lower_top+3.5, +10, south board top + 4; 7 m deep; dark fascia/soffit, white rail; dark columns every 2 points); SE upper-deck wrap removed (`_wx` 99 for x<0, z<0). Seats 41,726. Note: start make_kit with nohup and sleep in the SAME bash call (a detached run dies when the call ends). Verify 0 outside allowed.

- **GS39:** south_centre_x 31; lower_s 24 rows; side sections (|x| > sb_w/2 - 3) `lower_ss` 40 rows (top 21 m) with back/rim/end caps; sb_off 22.5, sb_y0 15, sb_h 14.5; encore (31, 41.5). SHADOW_C1 100; afternoon sun RGB (3.75, 3.5, 3.0). Seats 41,867. Verify 0 outside allowed.

- **GS40 (user overhead with circles: GS39 had it backwards).** lower_ss off, south_centre_x 24; new `scorn` tier (o0 29.5, y0 22, R 0.5, D 0.85, 14 rows; top 28.5, back 41.4) over south_corner segments not in the wrap, via the upper-deck tier loop; SE walkway decks behind it (sc_back+1..+8 at sc_top+1.5 and board top+5); Encore o_ = sc_back+0.6, eb = sc_top+1.2, no under-fill. Seats 45,383. Verify 0 outside allowed.

- **GS41 (user photos 133/134 + overhead):** lower_s o0 8.5 (lounge glass at 2.5, dark roof g1+0.45, fascia ribbon), scorn o0 22 / y0 16 (overhangs the lower bowl), SE walkway decks sc_back+1.5..+9.5 at 3 levels, south board sb_off 26 / y0 14, screen 49 m, JUMBO_SIZE[2] (201, 135); south ad columns removed. Comparison render now part of every build: /tmp/gs/cmp41.py -> checks/GS41_compare.png. Verify 0 outside allowed.

- **GS42 (user: walkway too high, tower block too thick):** walkway decks sc_top-4 / sc_top+1.5 / board top+0.5; bldg_d 26 -> 7; pylons half-depth 4 -> 2.5; flagpoles z zs-4. Verify 0 outside allowed.

- **GS43 (north comparison):** board `sel` = 25 points on a 160 m-radius arc (x +-55.4, z = wall_z + nb_off - x^2/320); nb_y0 27 -> 19, nb_depth 3 -> 1.5; ad strip 15.6-18.2, clocks 14.6; corner blocks top nb_y0 + nb_h - 3 with walkway decks + rails per floor. North comparison script /tmp/gs/cmpN.py. Verify 0 outside allowed.

- **GS44:** ivy walls (mat 58) beside the gateway, bridge rail, Encore louvered canopy, suite box frames. (Under-board sponsor ribbon trial reverted after the 1 pm field photo.)
- **GS45 (user GS44 in-game shots):** south Gillette `sign_cutout` cols 12 (north 14; art_gillette 128/172 verts); south STADIUM strips baked opaque on (30,32,38) in tex 38 (hole); Encore bands dark/glass/led2/glass/dark/white name band + dark screen + mullions + lattice canopy (posts, slats at eb+15.6) + rail, outer wall to eb+12.6; LED design 0 = new balance|AUTODESK|GEICO, design 2 = OUT OF TOWN SCORES|TEXANS 34|JAGUARS 31. Verify 0 outside allowed.

- **GS46 (user Encore close-ups):** encore_x (25, 41.5) -- segments x 27.2 / 29.5 had been getting the SE-style walkway decks (the "too long walkway"); eb = sc_top - 3; extra led ribbon eb-2.2..eb-1. User: capacity does not matter -- the only real limits are the donor's fixed vertex windows per material (seat_navy ~25k), not seat count.

- **GS47:** Toyota art redrawn (1600x100, 4x TOYOTA white on red), quad = bridge arc - 0.3 centred on the bridge polyline; north words 16 / 15 m at x +11.2 / -12.6, nb_sign_lift 0.4. Verify 0 outside allowed.

## Rebuilding in a new session
1. `python3 tools/extract.py 445 1001 1430`: writes the donor scan to `/tmp/gs/scan`. It reads the `test folder` game; edit the path in the script if needed.
2. `python3 make_kit.py --tag gsN --game "<game>/0A" --kit "<kit folder>"`: builds the scene, verifies it, rebuilds the three packages and writes the plan, installer and bat.
   - The H7A encoder (`tools/apf_h7a_optimal.c`, greedy mode) is compiled to `/tmp/gs/bin/h7a` on first use.

### GS48
- Toyota bridge sign laid along the curved bridge polyline (`gillette_art.sign_along`, shared-vertex grid per atlas strip, u continuous along arc length) instead of a flat quad; 14 of 30 vertices.
- Encore name sign + screen ad from `data/art_src/photo_encore_closeup.png` on tex 34 / mat 35 (`art_encore` group, 12 of 12 vertices). Dark screen frame sized to the ad.
- Verify: 0 bytes outside allowed. Numbers package reused from GS34.

### GS49 / GS50 (2026-10-19)
- Screenshots 115338–115530 look SOUTH (not north): the "grey walls" were the west suites and Encore.
- Suites: bands glass 17.2–20.4 / LED 20.4–21.6 / glass 21.6–25.0 (box-seat photo); thin steel mullions (`mullions()`), no steel boxes.
- Encore: name sign at s 2 m from the board-side end, screen ad right after (both on mat 35); steel mullions; white terrace rail at eb+4.6–5.75; canopy kept as GS48.
- Boards: k0 → 'hide'; polySurface17856 (club_board_n) moved to y −1e5 m; polySurface17854 (score/clock) beside the south board's west edge (x 27.8, y 16.9, z −88.6, facing +z).
- Verify 0 outside allowed. steel 3682/4300, white 1550/1804.
- Surroundings: the game shows the RURAL shared set (exterior_rural_{dry,snow,night}, rows 1424 / 597 / 664; 1,376 vertices, node `exterior_saved:Rural_exterior`) -- green hills, trees, silo, pylons. Federals' own set (exterior_federals_*, rows 1134 / 1069 / 1152) is a 248-vertex city block + tree card and is NOT what shows, so the Patriots' home city type is RURAL in the user's roster. Replacing rural changes every rural-city home team's surroundings.
- **FX1 (2026-10-19), user chose "rewrite rural":** `fox_exterior.py` builds Foxborough into exterior_rural_{dry,snow,night} (0xeb692ec2 / 0x62dce4ad / 0x6d522a66). 1,084 vertices in 3 draws (ground mat 0 / tex 0 painted map 256²; tree rings + clumps mat 5 / the game's own tree card; buildings mat 3 / tex 2 own facade atlas), far -> near. Ground inner edge = stadium footprint below 1.5 m + 2.5 m. Packages added to the GS50 kit (tod 'surroundings').
- User sent current_xbox_roster.ROS (saved /tmp/gs; uploads) and says the end-zone art colour mapping is already right.
- **GS51:** encore_x (25, 34.6) + encore_wrap_x 34.6 (Encore = 4 segments, band 31 m; segments 84-89 now wrap). Name art = `encore_band.png` (sign + its median border grey, pads 3 % / 9 %) on a 4-column grid over the whole band eb+8.0…12.6. Seg 80 (`scorn_gap_x` 28.5): no corner seats, concrete wall at scorn o0 lower_top…eb with the score/clock board (width 3.6 m) on it. Verify 0 outside; seat_navy 18858/25056.
- **GS52:** SW corner tier own params 'scorn_w' (o0 16.05, y0 12.5, N 21; same back 33.9 / top 22.5 as scorn), gap wall + clock follow it. seat_navy 18963/25056. Verify 0.
- **GS53:** CORNER_W = wrap segments in the SW corner (84-89): scorn_w tier instead of the club tier, suites above it (led/glass/led/glass from tier top 22.5 to the deck soffit). seat_navy 19314/25056. Verify 0.
- **GS54:** gap wall moved to the tier back (scorn_w back 33.9) with a landing at lower_top; clock at ytw−1.6 on it. Encore band = letters only (photo mask for divider/TERRACE, user logo encore_logo_user.png for Encore/BOSTON HARBOR, (R) removed) silver on band grey. Verify 0.
- **GS55:** club = scorn_w geometry (o0 16.05, y0 12.5, N 21), red along all 'side' segments (navy budget: 18/17 navy rows overflowed the seat_navy draws), front LED + raked soffit (soffit()); suite_bands 22.5-27.65; encore_x (25, 32.8) = 3 segments, band 23.2 m (sign 2.9 m, ad 2.6 m); TERRACE deskewed (-2.24 deg) and moved left. navy 19443/25056, red 3492/7168. Verify 0.
- **GS56:** GS7 end walls skipped where the SW corner tier continues; club end wall = rake profile + suite block behind. CW_ENDS [83, 89]: no upper deck on 83 (roofed suite block), no corner tier on 89 (stair gap, dark back wall). Verify 0; navy 19161/25056.
- **GS57:** LED designs 1/2 = sponsor ads (no scores, user); field mat 6 u mirrored (field_alpha.mirror_u). **GS58:** red club east |z|<=23, west z<=23; red_upper_z 0; collinear seat points dropped (navy 21141 -> 17343 of ~20.1k index budget); lounge roof concrete. Verify 0.
- **GS59:** scorn + ncorn = club geometry (o0 16.05, y0 12.5; ncorn N 24); SE club end walls skipped; lounge Optum quads (led strip 1 Optum block, orange on grey) + 9 steel tables; white box on the east upper deck z -38. navy 17964, steel 3810/4300. Verify 0.
- **GS60:** loop(): south corners radius wall_r_s 8 (north 15). encore_x (25, 35.5), encore_wrap_x 35.5, scorn_gap_x 31; CW_ENDS sorted by x (SW corner wrap now includes side seg 0). Encore band 19.3 m. navy 18612. Verify 0.
- **GS61:** wall_r_s 11; encore_x (25, 34) gap_x 29; SE stair gap seg (first south_corner after side, x<0) with dark back wall; ncorn N 13 (top 18.5 < nb_y0 19). navy 18036. Verify 0.
- **GS62 (calibrated cameras):** `data/cams/` -- camera solves of the user's clear photos from field lines (chamfer fit to the white-line mask, model: pos, yaw, pitch, roll, f, k1). clear_2 (south, Encore roof: x 28, y 36.4, z -108; median 0.37 px), clear_5 (west sideline upper deck at the 50: x 114, y 50, z -0.7; median 0 px). clear_3 solve unreliable (symmetric field; flipped to the NW corner but still off). Measured: club front 15 m / 15.5 m, red top ~25 m at 27 m, LED fascia 28.4, upper floor 34, top rail 51.5, truss 57; north board 23-40.5 m, ~100 m wide, z ~92; east red block z +-43. Params: club (15, 15.5, 0.6, 0.72, 17), upper (30, 35.6, 0.62, 0.88, 27), suite_off 27.5 + bands 25.1-34, rim 1.0, truss 48/57, nb_y0 23 nb_h 17.5 nb_len 104, ad_y 19.4-22, JUMBO_SIZE[1] (237, 116); south corners scorn/scorn_w (28.8, 12.9, 0.5, 0.85, 20) continuous; SE upper wrap (upper_wrap_x_se 27); ncorn N 12; north grey buildings back at offset 45.5. Verify 0, navy 18825.
- **GS63:** BOARD_OVER mask (north segments the board plan passes over): no ncorn tier there; concourse wall + glass bands ca+1 from lower_top to nb_y0. Club: stair-gap segment beyond each red-block end (landing + back wall). navy 18324. Verify 0.
- **GS64:** ncorn_b (N 7) on board-over north corner segments + walkway/concourse wall to nb_y0; club front LED band split at GAPSEG. Verify 0.
- **GS65:** south board triangulated (east end x -30 z -108, 14-32 m; top/bottom rays consistent at the same x,z): sb_w 60 sb_h 18 sb_off 45. upper_wrap_x_se 36 (east upper deck ends ~x -36 in the SE corner). scorn (15, 15.5, 0.55, 1.0, 20). Verify 0.
- **GS66:** beam_y (38.1, 40.3), pylon_top 40 (banners were above the beam, hiding Gillette). CORNER_W segments use the 'club' tier (scorner_cw); scorn_w = scorn (15, 15.5, .55, 1.0, 20) so Encore sits on it. Verify 0.
- **GS67:** hole check = front-face-only render, magenta where nothing is drawn (data/cams/holes.py). soffit_wall() at ca under overhanging tiers; gap walls both=True + front closure; north glazed concourse wall behind the board (nb_off + depth + 0.5, ground to nb_y0). concrete 3409/5970. Verify 0.
- **GS68:** fix_coplanar() at the end of build (shapely; drop exact dups, push higher-rank tri 0.2 m along its normal; zfight2 check 0). Tier end caps follow the soffit; north support walls from max(o0, ca). North grey buildings: no decks/rails. Numbers NB2: WIDEN 1.25 (uniform_numbers.py), package gillette_gs68_numbers_wide.pkg. Verify 0.
- **NB3 (jersey):** global.iff 'player' SCNE draw 59 (mat 48, 149 verts: front 49 / back 100) = number panel, coincident with torso draw 0. jersey_number_wrap.py: x widened up to 1.22 (largest scale that still lands on the torso), z re-seated by z-ray onto torso triangles, +1.2 units lift where moved. Package gillette_nb3_jersey_wrap.pkg in the GS68 kit. player_lo (LOD) untouched.
- **GS70:** player SCNE UV = NORMAL0.w (u*16384) / TANGENT0.w (v*16384); jersey_number_uv.py squeezes u of the last draw (hi mat 48 / lo mat 47, u -0.095..1.095) about 0.5 by 1/1.15. sky_afternoon.py: afternoon skies <- day skies. SUN afternoon 15.0, rgb (3.95,3.8,3.45). fix_coplanar: skip slivers <15 %, drop fully covered hidden tris, same-part per-tri push, cross-part whole-plane push 0.04. Gap side caps. Verify 0.
- **GS71:** JUMBO_SIZE[1] back to (237,133) (north video dark since GS62's 116). SOFF map + radial closure strips wherever the soffit changes (tier rake / gap). jersey_number_uv WIDEN 1.6 test (nb5).
- **GS72:** north video hidden since GS43: 'dark' board piece was a 2-point chord (2.6 m in front of the arc centre at the screen). Now follows the arc; zf = wall_z+nb_off-1.6; JUMBO_SIZE[1] (237,126). Numbers: no squash package (retail heights) + nb5 UV widen 1.6.
- **GS74:** LED designs: 0 GEICO, 1 LEGAL SEA FOODS, 2 Gillette razor (green), 3 Optum (lounge roof UV row 3). JUMBO_SIZE[1] (334,132). SOFF closure strips to tier back. numbers pkg = box mips only (SQUASH 1, WIDEN 1). jersey_number_uv WIDEN 1.45 + name plate (draw before the number panel) NAME_WIDEN 1.2.
- **GS75 (NB7):** number v squeeze 1/1.18 about 0.5 (glyph spans the whole panel y 50.2..19.1 on the back); name v squeeze 1/1.4 anchored at v 1 (text y 50.7..56.8). Stadium = GS74.
