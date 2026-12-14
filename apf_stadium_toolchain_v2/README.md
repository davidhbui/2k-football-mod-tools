# APF 2K8 stadium toolchain (v2: Cleveland WM89 + Soldier Field SF92 + Tampa TG11)

This is the handoff for the tools that put 1993 stadiums into APF 2K8. Three venues have been built with them: Cleveland Municipal Stadium in Landmark Coliseum (WM1–WM89), Soldier Field in Metro Stadium (SF39–SF92), and Tampa Stadium in Memorial Stadium (TG1–TG11; pipeline in `/home/claude/tsgame`, model in `/home/claude/ts`). Cleveland and Soldier load and render in Xenia; Tampa loaded from TG5 on (user screenshots). Reuse these tools for every further venue instead of writing a new SCNE writer.

| Venue | Donor (day / afternoon / night outers) | Latest build | Project doc |
|---|---|---|---|
| Cleveland Municipal Stadium | Landmark Coliseum, generic02 (258 / 472 / 800) | WM89 | `claude/Stadium-Replacement-Plan.md` |
| Soldier Field | Metro Stadium, generic05 (248 / 1104 / 543) | SF92 | `claude/Soldier-Field-1993.md` |
| Tampa Stadium | Memorial Stadium, generic01 (745 / 360 / 1434) | TG11 (model TS25 + surroundings TX2) | `claude/Tampa-Stadium-1993.md` |

The venue docs hold the history of every finding. This doc covers how to **use** the tools and the rules you must not break.

## Terms: game field and stadium field (user, 2026-10-04; use these in all stadium work)
- **Game field:** what the game draws itself (the shared field.SCNE packages 55 / 261 / 599 / 1378): the field with its yard lines and end zones, the 6 ft white border, and, where we leave it uncovered, the game's green surround (E_Outside_grass). Its **outer boundary** is where the stadium field begins.
- **Stadium field:** our own ground inside a stadium (grass, dirt track, aprons), from the **outer edge** at the stands' wall inward to the game field. Cleveland: the dirt and grass rings in cle_ground.py. Soldier Field: the `grass` part (Metro material 52), empty since SF43.
- **Rule:** the stadium field must never cover the game field. The game field loses the depth test against stadium geometry even when ours is lower, so the yard lines disappear (WM2, SF39). Current boundaries: Cleveland WM63+ = the yellow-line rectangle (white border + 3 m, ±29.21 × ±59.69 m), with our dirt and grass from there out to the wall. Soldier Field SF43 = the game field only inside the wall (the game's own grass, x −67…+74.6 × z ±102 m, reaches past every wall); the stadium field is only beyond the wall.

---

## 1. The package and setup in a new session

Two zips sit in `Stadium Kit\toolchain\` on the user's computer:

| Zip | Contents | Size |
|---|---|---|
| `apf_stadium_toolchain_v2.zip` (2026-10-07) | All current code for both pipelines, laid out as `/home/claude/{tc,sfgame,sf,d248,ext}`, plus `setup_all.sh` and this README. No game art and no big data. | ~2.5 MB |
| `apf_stadium_toolchain.zip` (v1, 2026-10-04) | The Cleveland toolchain **with its data**: three 13 MB Landmark texture blocks, roster, night ground map, StdS. Only needed to rebuild Cleveland. | ~20 MB |

**Steps:**
1. Stage `apf_stadium_toolchain_v2.zip` and unzip it **into `/home/claude`**. The scripts use absolute paths `/home/claude/tc/apf_stadium_toolchain`, `/home/claude/sfgame`, `/home/claude/sf`, `/home/claude/d248`.
2. Stage the scan files from `Stadium Kit\scan\`. They should land at `/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/...`.

   | Scan folder | Files | Used by |
   |---|---|---|
   | `outer_0248`, `outer_1104`, `outer_0543` | stadium.SCNE.part0/1, crowdanchor.CDAN.part0, stadium_aovis.TXTR.part0/1, ground_aovis.TXTR.part0/1, dry.StdS.part0, stadium_radiance.TXTR.part1 (543) | Soldier: donor SCNE, texture block, crowd template, lightmaps, sun |
   | `exterior_0776`, `exterior_1335`, `exterior_1502` | exterior.SCNE.part0/1 | Soldier: the shared suburb surroundings set (Chicago goes in here) |
   | `sideline_warm_00…10`, `sideline_cold_00…10` | sideline.SCNE.part0 | tarp removal in all 20 sets (10 = practice, no rolls) |
   | `outer_0258`, `outer_0472`, `outer_0800`, `pkg_0472_day`, `pkg_0258_afternoon`, `pkg_0800_night`, `exterior_0166/0322/0448` | see the v1 README | Cleveland only |

   Also stage `Stadium Kit\soldier_roster_sf40.rost.bin` (kit root; the roster recipe starts from it).
3. Run `bash /home/claude/setup_all.sh`. It pip-installs numpy, pillow, scipy and matplotlib, compiles `sfgame/libraster.so` (orient.py's visibility rasterizer) and `ext/libraster2.so` (check renders), runs the Cleveland `setup.sh` if outer_0258 is staged, and decodes Metro's textures to `d248/tex/tNN.png` (metro_donor uses them for alpha checks and tint calibration; they are the user's game art and are never shipped).
4. For Cleveland rebuilds, also unzip v1's `data/` folder into `tc/apf_stadium_toolchain/data/` before setup.

**Proof that v2 is complete:** a fresh unzip of v2 into an empty `/home/claude` (isolated mount namespace), `setup_all.sh`, then `build_sf.py sf88 '<the SF88 description>'` rebuilt all 31 SF88 files and the 40 notarps files **byte for byte identical** to the shipped SF88 build (2026-10-07; 6.5 minutes including the shading maps), and verify_sf reported 0 bytes outside the allowed regions for all three SCNEs.

## 2. Building

### 2a. Soldier Field (Metro Stadium): one command

```
python3 /home/claude/sfgame/build_sf.py sf89 "what changed"
```

Output: `/mnt/user-data/outputs/sf/game/sf89/`, with md5s printed. **31 files:** 3 stadium SCNEs + 3 recipes, 3 crowds, 3 stadium_aovis patches, 3 ground_aovis, night radiance, 2 dry.StdS (day/afternoon), the texture block, 3 Chicago surroundings (scne + tex + recipe each), the roster (bin + recipe), and the installer bat. Plus the **`notarps/` folder** (40 files: 20 sideline sets × bin + recipe). notarps is tag-free and the same every build, so re-commit it only when sideline_patch changes.

Check every SCNE (run it from the Cleveland toolchain folder, because cle_common loads `o14/` relative to it):

```
cd /home/claude/tc/apf_stadium_toolchain && PYTHONPATH=/home/claude/sfgame python3 /home/claude/sfgame/verify_sf.py <file>.scne.bin
```

The answer must be **outside allowed 0** for all three.

**Delivery checklist (every build):**
1. Commit the output files to `Stadium Kit\` (device_commit_files; notarps files to `Stadium Kit\notarps\`), stage them back and compare md5s.
2. A check PNG of the change (before / after, rendered from the built scene where possible) to `Stadium Kit\Model Export\`.
3. Pipeline zip `soldier_game_pipeline_sfNN.zip` (current sfgame + sf code) to `Stadium Kit\soldier\`.
4. Republish the viewer artifact "Soldier Field 1993" (`sf/build_viewer.py SFNN out.html`). The viewer must not embed game art (it uses our own paintings and stand-ins).
5. Add a history entry to `claude/Soldier-Field-1993.md`.
6. The user runs `Install Soldier Field in Metro Stadium (SFNN).bat`.

**Modules (sfgame unless noted):**

| Module | Job |
|---|---|
| `sf/soldier_model.py` | The procedural model (metres, Y up, field centre at origin, +z north, +x west). `Model` collects named parts; `arrays()` / `uv_arrays()` give per-part vertices, indices and UVs. All dimensions live in `P`. |
| `soldier_game.py` | Model → game parts: orientation (back-face rules), merges parts into groups (`MERGE`), world / model UVs, cm scale, field hole, lamp banks, scoreboard cells. |
| `metro_donor.py` | Everything about the donor: source files, groups (part → Metro materials → nodes), kept / hidden nodes, retargets, material copies, normal-map fixes, tints, which textures we repaint. |
| `soldier_inplace.py` | The same-topology writer: fills draws, glows, flare table, lightbank markers, jumbotron markers, scoreboard digits, hidden flags, tints. Writes 3 SCNEs. |
| `soldier_shade.py` | Per-vertex lighting (sun / sky / flood visibility → stadium_aovis patch texels), Chicago sun, dry.StdS, night radiance. Cache `sfgame/shade_cache.pkl`. |
| `soldier_crowd.py` | CDAN crowd from the model's seat spans (Cleveland's generator). |
| `orient.py` + `raster.c` | Visibility vote for face orientation (44 viewpoints, cube maps). |
| `strip2.py` | Triangle strips that start at chain ends (seats need ~1.44 indices per vertex). It grows forward only, so its length depends on the winding: Tampa's `tsgame/strip3.py` builds both ways and keeps the shorter (benches 1.77 → ~1.3 indices per triangle). |
| `*_texture.py` | Our own procedural paintings written over donor textures (pads, steps, tower lamps, limestone, skybox rooms, roof tiles, scoreboard, glass, ads). |
| `chicago_game.py` + `chicago_tex.py` + `sf/chicago_exterior.py` | Chicago surroundings in the shared suburb exterior set. |
| `sideline_patch.py` | Roster recipe (Metro's city + sideline set byte) and tarp-roll removal in all 20 sideline sets. |
| `apf_add_alias.py`, `apf_xex_apply.py` | Archive aliases (exterior_generic05_* → suburb set) and the default.xex surroundings patch. |
| `install_template.bat` | Installer template (`@@TAG@@`, `@@TAGU@@`, `@@DESC@@`), written with CRLF. |
| `sf/build_viewer.py`, `sf/viewer_template.html`, `sf/export_glb.py` | Viewer artifact and GLB/OBJ exports. |
| `render_back.py`, `ext/*`, `d248/*` | Check renders from built scenes, Metro texture dump, panoramas. |

### 2b. Cleveland (Landmark Coliseum)

```
cd /home/claude/tc/apf_stadium_toolchain && ./build_cleveland.sh wm90 wm89 "what changed"
```

Crowds ×3, stadium SCNE ×3, ground maps ×3 (day / afternoon shadows + night floor) and dry.StdS ×2 (Cleveland's sun, since WM89), recipes and installer → `$APF_OUT/wm90` (default `/mnt/user-data/outputs/wm90`). Extra parts that aren't rebuilt (texture block, stadium_aovis, night radiance, night StdS) carry over from PREV. **NEW must differ from PREV** (inplace.py overwrites `cleveland_NEW_*.json`). Required env: `CLE_FIELD_X=0 CLE_INSIDE_ONLY=1`; use a fresh `CLE_SHADE_KEY` whenever the geometry changes (cache `/tmp/claude-0/cle_shade_cache.pkl`). Byte check: `verify_inplace.py` → expected outside count **24** (the steam-emitter hide). Step-by-step table: the README inside the v1 zip.

**The Soldier installer reinstalls Cleveland first** (reset → Cleveland ×3 + surroundings → Soldier). Which Cleveland build is `build_sf.CLEVELAND_TAG` (`wm89` since SF89; the template uses `@@CLE@@` / `@@CLEU@@`), and its recipes (`cleveland_wmNN_*.json`, `cleveland_surroundings_ext4_*.json`) must be in `Stadium Kit\`. After a new Cleveland build, set CLEVELAND_TAG and make a new SF build, so one installer puts both stadiums in. (The Cleveland-only bat resets the test build, which removes Soldier.) **The Tampa installer repeats that whole chain** (`tsgame/build_ts.py`: `CLE_TAG` 'wm89', `SF_TAG` 'sf90' — must become 'sf92', the current Soldier build; `make_bat(tag, desc, out)` regenerates a bat without rebuilding), then installs Tampa: after every new Cleveland or Soldier build, update both tags and regenerate the Tampa bat, so `Install Tampa Stadium in Memorial Stadium (TGnn).bat` always installs all three stadiums at their latest builds.

## 3. The writer: how it works and the hard rules

The writer changes **no structure**: no node or draw record (except a draw's 4-byte material field, see RETARGET), no buffer size, pointer or part length. It rewrites vertex bytes inside each draw's existing vertex window, index values inside its existing index slice, bounding spheres, material tint floats, a few material payload bytes, and marker / table records. This "same topology" boundary is the only approach that loaded reliably; appended or resized meshes froze.

- **Groups:** (group, model part keys, donor materials whose draws may receive it, optional node list). The packer fills matching draws; each chunk is the largest whose strip fits the slice (binary search). Leftover window vertices collapse to a hide point; unused index tails repeat the last index (degenerate triangles).
- **Candidate draw order** (SF70): sorted by (after the last seat node?, material order, −window), so non-seat groups fill draws **before** the seat nodes first.
- **Hiding skinned nodes** (SF53, flags): don't touch their vertices; point every index of their draws at the draw's first vertex (`hide_by_indices`), so every triangle is degenerate.
- **Identity-hierarchy nodes** (Metro foodcourt001: 4 identity groups, no skinning) can be filled (SF39); Cleveland's writer skipped them.

**Hard rules** (each cost a freeze, an invisible stadium or a visible defect to learn):
1. **Never put stadium geometry over the game field** (it draws first and loses the depth test).
2. **Never write into a donor's light or glow nodes** except to move sprites. When hiding a glow sprite, move TEXCOORD1 (the sprite centre) too, or it blows up to 100 m. Spare sprites: park them zero-size 100 cm behind a lamp face (so their flare records sit there too).
3. **Keep the lens-flare table, lightbank markers and jumbotron markers in step** with the new lights and screens (`move_flares` / `place_glows`, `move_lightbanks`, `move_jumbotrons`). No video screen: park both jumbotron records inside the scoreboard box.
4. **Don't fill shell nodes that are culled from inside** (Landmark group76, polySurface22242, polySurface22235).
5. **Check a texture's alpha before using it for solid geometry.** Alpha-tested materials tiled over walls show as see-through bars (SF45). Fix by copying an opaque same-shader material's payload or state (§4).
6. **Material 0 is a special ground shader; avoid it.**
7. **Seats only in seat-named / seat-material nodes** (seat shader).
8. **Surroundings (exterior) packages have no depth test:** emit draws far → near; within a draw, triangle order.
9. **Draw order = node order. Whatever must show through a cut-out must be drawn first** (SF69/SF70). Seat textures are alpha-cut round every seat, so the seating slope and all concrete must be in draws **before** the seat nodes; Metro's slope material only had draws after the seats, so a concrete draw before them was retargeted (`RETARGET ('level1stands', 1, 14, 73)`). Don't fix it by making the seat texture opaque.
10. **The game culls back faces; front faces are CCW in a right-handed frame** (game = model × 100, unmirrored). Every triangle needs the right winding (§5).
11. **Every material copy must also check its normal-map ref** (SF64). Copied payloads carry the source's DXN normal map; over our UVs it paints coloured bands. Set it with `NORMAL_SET` (offset 0x1d8 in the 672-byte layout, 0x234 in the 736-byte layout).
12. **No coplanar overlaps.** Two surfaces in the same plane z-fight (speckled wall SF46, flickering windows SF76). Keep details ≥ 12–15 cm off the wall they sit on.
13. **UVs are 16-bit floats in the game:** restart u at aisles / runs so it stays small (seats max ~74).
14. **Index slices bind before vertex windows** for strip-heavy groups (seats): watch indices used / slice, not only vertices.
15. **verify must report 0 bytes outside the allowed regions** for every scene (Cleveland: 24, the steam hide). Extend the verifier's allowed list whenever the writer legitimately touches something new (material payload copies, normal refs, hidden index slices).

**Crowd (CDAN):** columns 0–2 position, col 3 section type (facing octant) + a fraction, cols 4–5 the spectator's lightmap UV (must be lit, or spectators render black). Keep the template's length (lower the header count). One spot per 50 cm of seat.

## 4. Materials and textures

- **Tints:** each material's 0x00011d02 colour. Flat-colour groups sample one flat texel of their draw's own texture and set tint = colour ÷ texel (`metro_donor.flat_texel`, `K_GAIN` 0.65 linear → tint). Painted textures are calibrated on **our** painting (`painted()`), so re-run the build after repainting. In-game gain is about 2.5–4× on flat ground. `DONOR_TINT_GROUPS` keep the donor's tint 1.0 (panels, glass, ads); dimming ads to 0.33 made them dull (SF71).
- **Alpha state in a payload** = three words: alpha-tested `0 / 1 / 0x00010706`, opaque `2 / 0 / 0x00010001`. Offsets: 0xfc/0x100/0x118 (416-byte b9954b2e layout), 0x180/0x184/0x19c (672-byte 8e4bbb1c), 0x1c8/0x1cc/0x1e4 (736-byte 24427397). Other differences between same-shader materials are texture ids and scalars; no pointers.
- **Copy types** (`soldier_inplace.copy_materials`, all same shader and same payload length):
  - `MAT_COPY (from, to)`: whole payload (e.g. 59 → 75 so the gold seats use the seat texture).
  - `OPAQUE_COPY`: whole payload of an opaque material, to kill alpha bars.
  - `STATE_COPY (from, to, keep offsets)`: the opaque state but keep the target's own texture refs (0x1c4/0x1d8) — gives a free texture slot to paint.
  - `NORMAL_SET (mat, offset, tex)`: set the normal-map ref afterwards (rule 11).
  - `RETARGET (node, draw, old, new)`: point one draw at another material (the only draw-record change).
- **Repainting donor textures:** `tex_patch.write_texture(block, d0, tex_id, image)` writes DXT1/DXT5 with the full mip chain and Xenos tiling (`tex_patch8` for 8-bit). Format 10 (8_8, luminance + alpha, e.g. Memorial's seat texture 36) is written by `tsgame/tex88.py`: level 1 at 0, level 2 at 8192, each padded to 4 KB, then the packed tail with 16/8/4 along x at y 0, 2² at (0, 8) and 1² at (0, 4). A round trip gives a byte-identical base level. Only paint over a texture whose **only users** are materials we control. The stadium texture block (SCNE part1, identical in all three scenes) ships as one extra part (`'block': 1`).
- **Flat normal map** (SF80): fill a DXN texture's base + mips with identical BC4 128/128 blocks (×2, endian-swapped); identical blocks make tiling irrelevant. Use it for stepped or fine surfaces (strong concrete normals stretched along the seat rows looked grainy).
- **All painted textures are our own procedural paintings.** No real brands or logos: invented sponsors only (Lakeshore Lager, Prairie Cola, Midway Motor Oil…). Self-built or freely licensed models only, never models ripped from commercial games.

## 5. Model conventions

- **Frame:** metres, Y up, field centre at origin, +z north, +x west (press-box side for Soldier and Tampa). Game = model × 100 (cm), not mirrored.
- **Interface** (`soldier_model` / `tampa_model`): `P` (dimensions), `build(P)` → `Model` with named parts, `arrays()` / `uv_arrays()`, `full_loop(P)` (stand-front loop for the floor mask), `COLORS` (viewer). `p['_SEAT_SPANS']` feeds the crowd; `p['_SEATS']`, `p['_SB_DIGITS']` feed the writer.
- **Face orientation** (`soldier_game.build`): an `orient.orient` visibility vote over all parts (planar neighbours vote together; unseen faces face the field), then fixed rules that skip the vote, because the vote turns interiors and one-sided pieces the wrong way:
  - `FACE_FIELD` (`lux_room`, `lux_glass`): face the field only where |cos| > 0.3 to the field direction; side-on faces keep the model winding (SF78/SF85).
  - `FACE_DOWN` (`lux_ceil`): ceilings seen from the room below; `FACE_UP` (`lux_floor`): floors (SF88).
  - `KEEP_WINDING` (`lux_part`): parts modelled both ways round.
  - Anything that must be seen from both sides: emit it twice with opposite winding and separate vertices.
- **Seats:** seat-back strip (v 0–0.5) + pan strip (v 0.5–1), u = 2 per metre (one 50 cm seat per repeat), restarted at each aisle edge. **Whole seats only** (SF83): collect seat pieces, join them into runs, keep [ceil(u0 − 0.02), floor(u1 + 0.02)] and clip pieces and crowd spans to match.
- **Curved shells: normals per end point, not per segment** (SF84). A per-segment outward normal opens wedge slits between segments on a curve; on a closed loop wrap at the apex.
- **Glass in front of a box front needs side panels** (SF85), double-sided.
- **Skybox interiors** (SF65/SF88): `lux_glass` (donor's see-through glass) over `lux_room` (painted back walls with a constant bright lightmap, `LIT_ROOMS`), with `lux_floor` / `lux_ceil` / `lux_part`; glass is skipped as a shadow caster.
- **Inside-only, merged straight runs, sloped seating bases** (one plane per section, Landmark-style) with the step texture, not real steps.
- **Light towers:** tower heads face along the rim's inward normal (parallel to the stands, SF81); glow banks follow the `tower_lamps` quads automatically.

## 6. Lighting

- **Stadium lightmap:** each vertex's TEXCOORD0.zw points at a 64 × 16 patch painted into stadium_aovis (day/afternoon: **c1 = sun visibility (255 = lit), c0 = sky**) or stadium_radiance (night: flood). Soldier's patch is at x 32–95, y 4–19 (no kept node uses it). Find a free area in each new donor.
- **Under-seat surfaces** (SF59/SF77): light the slope 70 cm above the surface, without seats as casters, averaged over 15 m (no diagonal patches), then sun × 0.70, sky × 0.90 so the gaps between seats read as light concrete.
- **Sun:** dry.StdS (416 bytes) stores the direction toward the sun **twice, at 0x10 and 0xB0** (night (0, 1, 0)). Compute it for the real city and kickoff time (`soldier_shade.chicago_sun`: lat / lon, declination, equation of time). Chicago: day 13.5 h CDT = bearing 197°, 39° up; afternoon 15.75 h = 233°, 24° up. Cleveland (`cle_shade.cleveland_sun`, since WM89; frame +x north, +z east): day 14.5 h EDT (1 pm kickoff) = 204°, 37° up; afternoon 16.75 h EDT (4 pm kickoff) = 238°, 21° up. Donor suns can point anywhere (Metro's pointed north; Landmark's day sun was 84° up, its afternoon sun due south). The sun drives three things that must agree: the per-vertex stand lighting (stadium SCNE + crowds), the ground shadows and dry.StdS (the game's own lighting of players).
- **Ground map (ground_aovis, 1024²):** rows = z, cols = x, field-centred; c0 = sky, c1 = sun; in game c1 0 = lit, **255 = black**. **Texel size: 18.05 cm for both Metro (SF79) and Landmark (WM89)** — probably one engine-wide value; Memorial's TG1 fit gave 18.25 (1,899 mismatched floor texels against 2,794 at 18.05), so Tampa uses 18.25 until a screenshot says otherwise. Landmark's old 19.35 came from a weaker pads-ring fit and was wrong for WM75–WM88. Still check it for every new donor: project the donor's own stands along its own sun against its own c1 (best scale = fewest mismatched floor texels), and check that the donor's lit floor ends just inside its own walls (Landmark: floor ±49.5 / ±63 m, walls ±51 / ±64.5 m). At the wrong scale black bands lie inside every wall and shadows come out too long. Floor = inside the stand-front loop; c0 ramps over 300 cm outside it. **Stand shadows on the field: c1 ≈ 135** (`SHADOW_C1`; ~47 % brightness, like the game's own player shadows at 55–65 %), not 255.
- **Shadows: the rules for every venue (Tampa TG10–TG11; user 2026-10-08: these are the only shadow rules):**
  1. **Turn the sun to the stadium's real orientation.** The model frame (+z "north end", +x "west" side) is the stadium's own frame, not the compass. Real stadiums are rarely square to it: Tampa's north end points **35° west of true north** (the user's compass on the viewer, confirmed by two aerials); Soldier's **3.8° west** (SF91, fitted on the field border in the user's north-up 2019 satellite images; the rail tracks in the same image lean 0.75° the same way, so the true value is 3.0–3.8°).
     - Keep the model's names and turn only the sun, and anything else placed by compass.
     - Keep the angle in **one place**, `STADIUM_AZ`, the true azimuth of the model's +z (Tampa −35.0). Tampa defines it in `ts/tampa_exterior.py` and `tampa_shade` imports it, so the sun and the surroundings can't disagree. Soldier: `sf/chicago_exterior.STADIUM_AZ = -3.8`, imported by `soldier_shade` (`chicago_sun` subtracts it; `true_az(v)` converts back).
     - In the sun function, model azimuth = true azimuth − STADIUM_AZ, applied before converting to (x, y, z) with x = −east. `tampa_shade.true_az(v)` converts back for checks.
     - Measure the angle before the first build: the user's compass shot, or a dated aerial. Ask if neither exists.
     - Surroundings turn by the same angle. Tampa (TX2):
       - `to_stadium()` turns real (E, N) into the stadium's axes before squeezing, and the ground painting inverts it per texel.
       - City boxes are built square to the compass (`compass_axes()`).
       - Stadium-hugging things (apron, ring road, the outline) stay in the stadium's frame.
       - Check with renders from the user's aerial angles.
     - Soldier (SF91): `chicago_exterior.to_stadium()` / `to_real()`, buildings square to the compass (`compass_axes()` in `Mesh.box`, mast offsets along true east), the ground painting classified per texel in real metres, the stadium-hugging lawn and plaza in the stadium frame (`classify(E, N, Es, Ns)`). The viewer's sun comes from `SUN` (`__SUNPOS__`).
  2. **Seats and crowd take their light from above, with no normal test.**
     - Seats: sample each seat vertex at + `SEAT_LIFT` 70 cm straight up, **N = None** (no normal test, no back-face cut), from the normal shadow maps. Group test `group.startswith('seat_')`; night uses the same lift (flood, N = None).
     - Crowd: sampled the same way at head height (pts + 90 cm, N = None), which is why it always looked right.
     - **Never** sample a seat at its own vertices with its normals. That broke because:
       - the bench lip's foot vertex (8 cm under the nose, facing the field) came out sun 0 everywhere, so every bench front shaded black;
       - the ±120 cm soft-shadow taps (`SOFT`) behind a bench land inside the next row up (the rake rises ~0.6 m in 1.2 m), so random bench rows read dark on empty stands. Tampa TG9, west sideline afternoon: 39 % of bench tops under 0.5.
     - Lifting gives one light value per seat. Only real casters (rims, press box, skybox, roofs, towers) shade it, and the game's own N·L still shades the faces.
     - Soldier uses this rule since SF92 (`soldier_shade.SEAT_LIFT` 70 cm, chairs as well as benches); the SF90 chair rule (back-face cut on seats, crowd facing the field) was removed at the user's request. Cleveland still uses its WM75 per-vertex method.
  3. **Surfaces under the seats** (the slope / steps): as SF59/SF77 above, 70 cm up, seats left out of the casters, averaged over 15 m.
  4. **The shadow-map cache must be keyed on the sun as well as the model** (`{'key': model_key, 'sun': SUN, 'maps': ...}`). Otherwise turning the sun silently reuses the old maps. Soldier's cache is keyed by build tag and, since SF91, the SUN dict as well.
  5. **Check before shipping.**
     - `tsgame/tools/seatsun.py`: plan views of every bench's sun (old vs new, day and afternoon) with true-north and sun arrows.
     - Also render the field's ground c1.
     - Expect empty stands evenly lit except real big-structure shadows. Speckled or row-by-row dark benches mean a sampling fault.
  6. Everything that reads the sun must come from the one `SUN` dict: `dry.StdS` ×2, the stadium_aovis per-vertex light, the crowd, ground_aovis c1 and the viewer's light.
- **Glows:** tower heads (banks ≥ 100 cm tall) get 8 sprites (2 × 4) at 220 cm half size; colonnade lamps 2 small ones. Landmark used 7.2 m sprites, ~3 overlapping per point.

## 7. Surroundings (exterior packages)

- **Names** = CRC32 of the uppercased file name; `exterior_{key}_{dry|snow|night}`. Night game → NIGHT, snowing → SNOW, everything else → DRY.
- **Chooser** (default.xex 0x849D67F4): home city missing → CITY; home city == stadium city → `exterior_<stadium key>`; otherwise the home city's type (CITY / MOUNTAIN / RURAL / SUBURB). **Patch 0x849D6898 → nop** makes every stadium use its own set whoever is at home (SF55; the xex is rewritten unencrypted, uncompressed; only the test build's copy; split in 8 MB parts).
- **Generic stadiums without a set** get archive aliases (`apf_add_alias.py`: new directory rows in the zero padding, sorted, nothing appended; runs after `--reset`). Metro → `exterior_generic05_*` → the shared **suburb** set (never used once the patch is in), which holds Chicago. Memorial → `exterior_generic01_*` → the shared **rural** set (1472 / 619 / 687), which holds Tampa (TG2); Landmark and The Dome stay on the city set. Mountain (1232 / 412 / 974) is the last free shared set.
- **Writer:** Cleveland's ext_build method: release the node, free its mesh chunk, `replace_node_mesh` inside it, never appended; parts keep their length. Budget = the freed chunk (Chicago: 34,012 bytes, ~1,000 vertices).
- **Ground's inner edge** (SF57): rasterise every model triangle below 1.5 m top-down (0.5 m grid), outermost covered point per 0.25°, ring vertex = smallest within ±1.5° minus 2.5 m. Must stay ≥ 3 m behind the field wall and leave no gap to the stadium. Don't build skyline bands (SF86: flat cards read badly in game).
- Tampa Bay's city type is RURAL; Denver MOUNTAIN; every other city CITY.

## 8. Sideline props

- Sets `sideline_{warm|cold}_NN.iff`, NN = **the byte at stadium record +16** in the roster stadium table (record j at 752676 + 36·j − 12; Metro j = 29; city record pointer at +32). warm/cold by weather. Metro now uses set 6.
- Tarp rolls (136-vertex cylinder + 34-vertex cap, 1.4–1.7 m tall, ~10 m long) are in sets 00–09; set 10 (practice) has none. `patch_all_rolls` collapses every draw whose components are all roll-shaped and the matching `_shadow` pieces; `build_notarps` writes the 20 tag-free recipes. Package ids: `sideline_patch.ALL_SETS`. Changing these affects every stadium.

## 9. Installer and kit

- Recipes are `apf2k8_stadium_scne_replacement/v1` JSON for the kit's `apf_stadium_build.py` (in Stadium Kit). The main part keeps its length; `extra_parts` are same-length swaps (`"block": 1` for part1), checked against the source sha. **`new_part_file` resolves relative to the recipe's own folder** (so `notarps\` recipes work from their subfolder).
- Soldier bat order: restore stock xex → reset + Cleveland (CLEVELAND_TAG) ×3 → Cleveland surroundings → Soldier ×3 → Chicago surroundings → sideline sets (notarps loop warm/cold × 00–09) → aliases → roster → xex patch. If the alias step fails, the xex stays stock.
- The bat is written with **CRLF** line endings.
- A rebuilt source game (APF-book-build 2) invalidates the test build; `--reset` refuses if the source fingerprint or default.xex size changed.
- Files over ~15 MB fail to transfer to / from the user's computer: split them (xex in 8 MB parts) or keep big data out of zips.

## 10. Capacity

**Landmark (Cleveland WM88, vertices):** steel 44,610 / 44,902; structure ~13,900 / 25,842; padwall 5,972 / 9,856; dark 1,152 / 4,972; ads 592 / 1,376; seats red / yellow / blue 7,168 / 8,760 / 3,124 of 15,072 / 11,040 / 29,536.

**Metro (Soldier SF70–SF88):** fillable draws 83.5k of 151k vertices. Tightest: blue seats (index-bound, 98.8 % of the slice), concrete 99 % of its pre-seat room, column shafts 97 %, steel 95 %. Big room exists only **after** the seats (limestone 22k, slope-material 11k), fine for things never seen through a seat. ~9,000 vertices of pre-seat room left. 156 of 196 glow sprites, 14 of 14 live digits. Full table: `claude/Soldier-Field-1993.md` → Build budget.

**Memorial (Tampa TG1):** ~118k fillable vertices in fixed windows; the model's 106k separate-quad vertices only fit after welding (58.8k). Seats 31.6k of 41.4k (seven seat-shader draws: 60, 61, 56 ×2, plus 50, 53, 66, 16 via payload copies), concrete 17.7k of 19.0k (tightest), slope 2.8k of 3.6k in node 1. 112 of 112 glow sprites (4 banks × 28), 14 of 14 live digits. Pipeline and full table: `claude/Tampa-Stadium-1993.md` → TG1.

## 11. Starting a new venue (done for Tampa in TG1, `/home/claude/tsgame`)

1. **Donor:** pick from `scan\stadium_survey.json`: few animation tracks, most seat room, no kept animated nodes in the way. Remaining generics: 68/397/930, 240/618/813, 568/897/1182, 360/745/1434 (County, Memorial, Municipal, The Dome). Ask the user to export its three outers + packages into `scan\`.
2. **Donor module:** copy `metro_donor.py` → `<donor>_donor.py`: sources, `OUTERS`, `SEAT_NODES`, `KEEP`, `GLOW_NODE`, `GROUPS`, tints, digit node / materials, free textures to paint (only-user check), a free stadium_aovis patch area, normal-map refs of every material you copy.
3. **Model module:** same interface as soldier_model (TS1 `tampa_model.py` already has it). Seats with per-seat UVs, whole seats, per-endpoint normals, interiors with explicit facing parts.
4. **Game module:** copy soldier_game; set `MERGE`, `CONST_PARTS`, `WORLD_PARTS`, the facing sets, the field hole.
5. **Sun and ground:** the city's sun (lat / lon, kickoff times) into dry.StdS; **set `STADIUM_AZ` from the stadium's real orientation** (§6 shadow rule 1); seats and crowd lit from above with N = None (§6 rule 2); **fit the donor's ground_aovis texel size** before trusting any field shadow; run the §6 rule 5 checks before the first in-game test.
6. **Build, verify (0 outside), render-back check, then the user tests in Xenia.** Expect one round of draw-order and orientation fixes (seat cut-outs, interiors, glass).
7. Surroundings: the donor's own set or an alias + a shared set (Tampa: RURAL type; the xex patch makes the stadium's own set win).
8. Sideline set: pick one whose props fit inside the new wall (set 6's |x| ≤ 40.5 m fitted Soldier); it changes for every stadium sharing that byte.

Model-side tools from the Tampa kit (`Stadium Kit\tampa\`): `cam.py` camera solver from yard-number points, `rast.c` z-buffer render through a photo's camera, overlay and grid-zoom tools.

## 12. Gotchas

- The model writes every quad with its own vertices; weld before packing (position + uv, plus face direction except on seats and poles) or the donor's windows overflow (Tampa TG1).
- `cle_common.py` reads `o14/part-00.bin` at import (4 MB, from the user's own game; included) — soldier_inplace imports it.
- `soldier_inplace` does `os.chdir` to the Cleveland toolchain at import; use absolute paths.
- `ground_shadow.py` (Cleveland) needs `CLE_TAG`, or it overwrites `..._wm75_*`. Since WM89 it writes all three ground maps and the day / afternoon StdS (from `data/cleveland_wm6_*_dry.StdS.bin`, which carry the WM6 fog change).
- Cleveland's floor mask is its floor united with its mirror images (the map's z direction was never pinned down); at 18.05 cm the 1024² map covers ±92.4 m, enough for Cleveland's floor.
- build_sf's md5 listing skips directories (notarps).
- `tower_lamp_texture.py` is Soldier's; Cleveland's `lamp_texture.py` is a different file (the names clashed once).
- The Soldier shading cache (`sfgame/shade_cache.pkl`, ~400 MB, not shipped) is keyed by the **build tag**: every new tag recomputes the shadow maps, and rebuilding the *same* tag after a geometry change would reuse stale maps (delete the cache or use a new tag).
- **Orientation not yet measured for Cleveland:** its sun (WM89) assumes the model frame is square to the compass. If a compass shot or aerial shows a turn, set it as in §6 rule 1 (the sun and the surroundings together). Soldier was measured in SF91 (−3.8°).
- Don't list the parent folder `C:\Users\aszem\Desktop\X360 Emulator and Games`; the user declined that.
- Don't re-add the south curve back walkway at Soldier unless asked.
