# APF 2K8 stadium toolchain: handoff (from Cleveland WM88)

This folder holds the working tools that put Cleveland Municipal Stadium into APF 2K8's Landmark Coliseum. Builds WM1–WM88 loaded and rendered in Xenia. Reuse these for Soldier Field (or any other 1993 venue) instead of writing a new SCNE writer.

**Proof that it is complete:** a fresh unzip of this folder plus `setup.sh` rebuilt the WM88 day, afternoon and night stadium SCNEs, all three crowds and the ground shadows **byte for byte identical** to the shipped WM88 files.

Detailed format notes and the history of every finding are in the project doc `claude/Stadium-Replacement-Plan.md`. This README covers how to *use* the tools and what you must not break.

---

## 1. Setup in a new session (Linux workspace)

1. Stage `Stadium Kit\toolchain\apf_stadium_toolchain.zip` and unzip it. It contains all scripts, tools and data, and is about 20 MB.
2. Stage the scan files the tools read. They live under `Stadium Kit\scan\` on the user's computer, and should land at `/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/...`. Set `APF_SCAN` if they land elsewhere.

   | Folder | Files needed | Used by |
   |---|---|---|
   | `outer_0258` | stadium.SCNE.part0/1, crowdanchor.CDAN.part0, stadium_aovis.TXTR.part0/1, dry.StdS.part0 | donor SCNE, texture part, aovis |
   | `outer_0472` | stadium_aovis.TXTR.part1, dry.StdS.part0 | day lightmap |
   | `outer_0800` | stadium_aovis.TXTR.part1, dry.StdS.part0 | night lightmap |
   | `pkg_0472_day` | crowdanchor.CDAN.part0, ground_aovis.TXTR.part0/1 | crowd template, day ground map |
   | `pkg_0258_afternoon` | ground_aovis.TXTR.part0/1 | afternoon ground map |
   | `pkg_0800_night` | ground_aovis.TXTR.part0/1, stadium_radiance.TXTR.part0/1 | night |
   | `exterior_0166/0322/0448` | exterior.SCNE.part0/1 | surroundings only |

3. Run `./setup.sh`. It links `v258/` to the outer_0258 SCNE, links `data/*` into the folder, copies the viewer template to `/tmp/claude-0` and pip-installs numpy, pillow and matplotlib.

## 2. One-command build (Cleveland)

```
./build_cleveland.sh wm89 wm88 "what changed"
```

This runs the full pipeline: crowds (3 scenes), stadium SCNE ×3, ground shadows, then recipes and installer. Output goes to `$APF_OUT/wm89` (default `/mnt/user-data/outputs/wm89`), with md5s printed. Every extra part that isn't rebuilt (texture block, stadium_aovis, night radiance, StdS) is carried over from the PREV recipes. **NEW must differ from PREV**: inplace.py overwrites `cleveland_NEW_*.json`.

Then commit the output folder's files to `Stadium Kit\` (device_commit_files), stage them back and compare md5s. The user runs `Install Cleveland in Landmark Coliseum (WM89).bat`.

### What the pipeline does, step by step

| Step | Command | Output |
|---|---|---|
| Crowd per scene | `CLE_CROWD_SHADE=$t CLE_CROWD_OUT=... CLE_CDAN_TEMPLATE=scan/pkg_0472_day/crowdanchor.CDAN.part0.bin python3 cleveland_crowd.py` | `cleveland_crowd_TAG_{t}.cdan.bin` (same length as the template: 102,722 slots / 358 sections; header count lowered) |
| Stadium SCNE ×3 | `CLE_SHADE=day,afternoon,night python3 inplace.py --donor wm --tag TAG --crowd ... --desc ...` | `cleveland_TAG_{t}.scne.bin` + recipe json (6,992,000 bytes, same as donor) |
| Ground sun shadows | `CLE_TAG=NN python3 ground_shadow.py` | `cleveland_ground_aovis_wmNN_{day,afternoon}.bin` |
| Recipes + bat | `package_wm.py NEW PREV 'crowd_{t}' desc` | output folder; the bat comes from `templates/...(WM88).bat` |
| Lightmap patches | `python3 make_lightmaps.py TAG` | stadium_aovis ×3 + night radiance. Only needed if the cle_shade patch constants change; the shipped ones are wm75 (day/afternoon) and wm78 (night) |
| Byte check | `python3 verify_inplace.py file.scne.bin` | (changed bytes, bytes outside allowed regions). The expected outside count is 24 (the steam-emitter hide) |
| Scoreboard/sign atlas | `sb_texture.py` (paints texture 49 into a block-1 copy) | `cleveland_tex_block1_wmNN.bin` (current: wm82) |
| Viewer | `python3 make_viewer.py && python3 build_viewer_html.py TAG` | `/tmp/claude-0/cleveland_viewer.html`. Every new inplace group needs a LABELS entry |
| Surroundings | `ext_build.build(pkg, prefix)` with cle_exterior.py | Landmark exterior 0166/0322/0448 (painter's order; no depth test) |

Required env every time: `CLE_FIELD_X=0 CLE_INSIDE_ONLY=1` (Landmark is centred at x = 0). Use a fresh `CLE_SHADE_KEY` whenever the geometry changes, because the shading cache `/tmp/claude-0/cle_shade_cache.pkl` is keyed by it.

## 3. How the writer works (inplace.py), and the rules that keep the game loading

The writer changes **no structure**: no node or draw record, buffer size, pointer or part length. It only rewrites vertex bytes inside each draw's existing vertex window, index values inside each draw's existing index slice, bounding spheres, material tint floats, and a few marker or table records. This "same topology" boundary is the only approach that loaded reliably. Earlier appended or resized meshes froze for reasons that were never fully pinned down.

- **Groups:** `DONORS['wm']['groups']` maps (group, model part keys, donor materials whose draws may receive it, optional node list). The packer fills the matching draws in order. Leftover window vertices collapse to a hide point; unused index tails repeat the last index (degenerate triangles).
- **Tints:** `DONORS['wm']['tints']` sets each material's 0x00011d02 colour. That is how concrete, seats, steel and so on get their colours, since the donor textures are reused. The in-game gain is about 2.5–4× on flat ground.
- **Lighting:** each vertex's TEXCOORD0.zw points at a 64×16 patch painted into stadium_aovis (day/afternoon: c1 = sun, c0 = sky) or stadium_radiance (night: floodlight intensity). cle_shade computes the right texel per vertex and per seat. See Stadium-Replacement-Plan WM75–WM78.
- **Hard rules (each cost a freeze or an invisible stadium to learn):**
  1. Never put stadium geometry over the field footprint (the game field draws first; opaque stadium geometry covers the lines).
  2. Never write into a donor's light or glow nodes (Landmark group532 except its lamp draws, and group537 is glows only). When hiding a glow-sprite node, move TEXCOORD1 (the sprite centre) too, or the sprites blow up to 100 m.
  3. Keep the lens-flare table (`light_flares`), lightbank markers and jumbotron markers in step with the new lights and screen (move_flares, move_lightbanks, move_jumbotrons).
  4. Don't fill Landmark's shell nodes group76, polySurface22242 and polySurface22235 (NO_FILL_NODES); they are culled from inside.
  5. Check a texture's alpha before using it for solid geometry (dark parts are pinned to DARK_UV).
  6. Material 0 is a special ground shader; avoid it.
  7. Seat-named or seat-material nodes draw with the seat shader, so put seats only there.
  8. The exterior (surroundings) package has **no depth test**: emit draws far to near.
- **Crowd (CDAN):** seat columns 0–2 are the position, col3 is the section type (facing octant) plus a fraction, and cols 4–5 are the spectator's lightmap UV (must be lit, or spectators render black). Always use the outer_0472/pkg_0472 template.
- **Installer:** recipes are `apf2k8_stadium_scne_replacement/v1` JSON for the kit's `apf_stadium_build.py` (on the user's computer in Stadium Kit). The main part must keep its length; `extra_parts` are same-length swaps (block 0 or `"block": 1`), checked against the source sha. The bat resets the test build, installs day → afternoon → night, then the surroundings and the roster test.

## 4. Capacity (Landmark donor, vertices)

| Group | Used (WM88) | Capacity |
|---|---|---|
| steel (metal) | 44,610 | 44,902 |
| structure (concrete, columns) | ~13,900 | 25,842 |
| padwall (blue walls, rails) | 5,972 | 9,856 |
| dark (roof, windows, board backs, black seats) | 1,152 | 4,972 |
| ads (sign atlas) | 592 | 1,376 |
| seats red / yellow / blue | 7,168 / 8,760 / 3,124 | 15,072 / 11,040 / 29,536 |

The model must also be inside-only (CLE_INSIDE_ONLY=1), with merged straight runs and 7.5° arcs, and sloped seating bases (one plane per section, Landmark-style) rather than real steps.

## 5. Adapting it to Soldier Field

The writer is generic; the Cleveland-specific parts are the model and the donor entry.

1. **Donor venue.** Landmark Coliseum (outer 258/472/800) already holds Cleveland. Pick another venue from `scan\stadium_survey.json` (all 31 venues' nodes, draws and materials). Good donors have 0 animation tracks and few nodes. Animated nodes (bird, planes) can't be refilled and must only be hidden. Export its three packages the same way (scan/outer_NNNN, pkg_NNNN_*), then add a `DONORS['xx']` entry with its source, scene ids, kept nodes, groups (which of its materials take which part) and tints. Expect to redo the light rig, flare-table, marker and jumbotron handling for that venue's names.
2. **Model module.** inplace.py, render_cle.py, cle_shade.py, cle_ground.py, ground_shadow.py and make_viewer.py import `cleveland_model as cm`. A Soldier model needs the same interface: `build(p) -> (parts: dict name → Mesh with .arrays() = P, N, UV, T in cm), extra dict (banks, scoreboard, digits))`, `PARAMS`, `FIELD_X`, `front_loop(p, ext)` (stand front for the ground ring), `add_ground`, `PREVIEW_COLORS`. The simplest route is a `soldier_model.py` that keeps those names, imported in place of cleveland_model (or a `STADIUM_MODEL` env switch).
3. **Crowd.** cleveland_crowd.candidate_sections walks Cleveland's deck tables, `seat_spans` and `grandstand_path`. For Soldier, write an equivalent that yields (4 section corners, seat positions); the CDAN writer part (build_cdan) is generic.
4. **Textures.** sb_texture.py and lamp_texture.py repaint donor textures in place with `tex_patch.write_texture` (DXT1/DXT5 with the full mip chain, Xenos tiling) and `tex_patch8` (8-bit). For a new donor, find which texture ids its sign, lamp and seat materials use.

## 6. Gotchas

- `cle_common.py` (Firebird path) still reads `o14/part-00.bin` at import. It is included (4 MB, from the user's own game) so render_cle imports work.
- `ground_shadow.py` needs `CLE_TAG`, or it overwrites `..._wm75_*`.
- The bat template has CRLF line endings; keep them.
- A rebuilt source game (APF-book-build 2) invalidates the test build. The kit's `--reset` refuses to run if the source fingerprint changed; make a fresh test build then.
- Don't list the parent folder `C:\Users\aszem\Desktop\X360 Emulator and Games`; the user declined that.
