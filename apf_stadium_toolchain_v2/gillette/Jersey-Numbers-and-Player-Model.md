# Jersey numbers, name plates and the player model (APF 2K8, Xbox 360 build)

Notes on how the Patriots jersey look was changed (NB2–NB11, shipped alongside the Gillette stadium kits
GS68–GS79). Everything here was tested in Xendroid by the user unless marked otherwise.

## Where things live

| What | Package | Inner file(s) | Tool |
|---|---|---|---|
| Patriots number digits (colour + normal map, 0–9) | `uniform_number_04.iff` | `number_N_color`, `number_N_normal` TXTR (512×512) | `uniform_numbers.py` |
| Player body mesh, close-up | `global.iff` | `player` SCNE | `jersey_number_uv.py` |
| Player body mesh, distant (LOD) | `global.iff` | `player_lo` SCNE | `jersey_number_uv.py` |
| Jersey weave / detail map | archive row 659 | `weave_jersey0` TXTR (64×64, 8_8_8_8, tiled) | `jersey_weave.py` |

All are installed by appending rebuilt packages with `apf_pkg_install.py` (the source game folder is only read).
`global.iff` rebuilds are ~25 MB.

## The key discovery: where the player mesh keeps its UVs

The `player` / `player_lo` meshes have **no TEXCOORD stream**. The vertex declarations list only POSITION0
(snorm16×4, stream 0), NORMAL0 / TANGENT0 (snorm16×4, stream 1), BLENDINDICES0 and BLENDWEIGHT0.
The texture coordinates are packed into the spare 4th component of the normal and tangent:

- **u = NORMAL0.w / 16384**
- **v = TANGENT0.w / 16384**

(stream 1, stride 24: NORMAL0.w is the short at byte 6, TANGENT0.w the short at byte 14 of each vertex).

This is why the first attempt (NB3, widening the number panel's *positions*) looked like it did nothing:
the edit itself was fine, but it was judged against texture changes made at the same time. Changing the
**u/v shorts** works and is what all the number / name changes use.

Positions: POSITION0 is snorm16 scaled by the mesh's `center` / `scale` (player: centre (0, −19.57, 5.63),
scale 129.68; 1 model unit ≈ 1 cm). Editing positions **does** show in game (confirmed by NB9, the shoulder
slimming).

### Draws that matter (hi `player`; `player_lo` has the same pieces at different indices)

| Draw (hi / lo) | Material (hi / lo) | Piece |
|---|---|---|
| 0 | 0 | torso / jersey body |
| 1 | 1 | front neck "V" (skin) |
| 2 | 2 | collar ring |
| 3 | 3 | back-of-neck stub (skin), joins the head mesh |
| 58 / 50 | 47 / 46 | **name plate** (back), u −0.06..1.06, v −0.51..1.22 (text at v 0..1) |
| 59 / 51 | 48 / 47 | **number panel** (front 49 verts + back 100), u −0.10..1.10, v −0.10..1.10 |

The number panel spans the back from just under the name plate (y ≈ 50) down to y ≈ 19 (model units). The game
lays both digits of a number side by side inside that u 0..1 range.

## What we did, in order

| Step | Change | Result |
|---|---|---|
| (early) | Digit textures squashed to 82 % height, pinned high (`SQUASH`, `ANCHOR`) | Less stretched digits; later removed |
| NB2 | Digit glyphs widened 25 %, then 12 %, inside the texture (`WIDEN`) | Digits touched / overlapped at 25 % — the same image is used for both digits, so there's no room in the texture |
| NB3 | Widened the number panel's positions | No visible change (see above) |
| NB4–NB5 | **Squeezed u of the number panel about 0.5** (`u' = 0.5 + (u − 0.5) / W`) — 1.15, then 1.6 as a test | Works. Whole number (both digits + gap) gets W× wider on the jersey, no overlap |
| NB6 | Number width 1.45; name plate u squeezed 1.2 (wider name text); digit textures back to full height; mips rebuilt with a **box filter** | User's custom 0 / 1 / 4 / 7 stay clean at a distance (the default "majority" mips made them look worse) |
| NB7 | Taller numbers (v squeezed 1.18 about 0.5) and taller names (v 1.4, anchored at the text baseline v 1) | Too far: numbers clipped at the panel edge, names ran off the jersey |
| NB8 | Height back to 1.0 for both (kept the widths); **PS3 weave** swapped in | Current number / name look |
| NB9 | Shoulders / upper torso pulled toward the centre line 15 % | Visible in game — proves position edits work. A bit too thin |
| NB10 | Slim 8 %; back + collar lowered 5 cm (more neck, less hunched) | |
| NB11 | Shoulder caps lowered 4.5 cm so they slope down from the neck | In game: flat, boxy caps; the lowered collar opened a see-through gap at the neck |
| NB12 | Back / collar drop removed (DROP 0); whole cap lowered 3 cm evenly (convex shape kept), slim 8 % | Current build (GS80) |

### Current settings (`jersey_number_uv.py`)

```
WIDEN = 1.45           # number panel u squeeze about 0.5  -> numbers 45 % wider
NAME_WIDEN = 1.4         # name plate u squeeze about 0.5    -> name text 40 % wider (NB21; was 1.2)
TALL, TALL_C = 1.0, 0.5
NAME_TALL, NAME_ANCHOR = 1.0, 1.0
SLIM = 0.08            # shoulder slimming
DROP = 0.0             # back / collar drop -- 0: no neck geometry under the collar (lowering it opens a gap)
SHOULDER_DROP = 3.0    # whole shoulder cap, flat from |x| 15 to 30 so the rounded shape is kept
```

`uniform_numbers.py`: `SQUASH = 1.0`, `WIDEN = 1.0` (digits untouched), `MIP_MODE = 'box'` — the package now
only rebuilds the mip chain.

## How the body reshaping works

`slim_shoulders()` moves POSITION0 x / y only, with one smooth function applied to **every vertex of every
draw** — coincident vertices on different pieces move identically, so no seams open.

- **Slim (x):** full at y ≥ 45, none below y 30 (smoothstep); proportional to |x| inside |x| ≤ 34, then a
  constant shift fading to zero by |x| 60, so the arms move in with the shoulders.
- **Back drop (y):** ramps from 0 at y 46 to full at y 59 (top of jersey / collar), then fades back to 0 by
  y 67 so the neck stub stays attached to the head and stretches down. Back-weighted: full for z ≤ −4,
  half at the sides, none on the chest (z ≥ 4).
- **Shoulder caps (y):** bump in |x| peaking 16–26 (fading by |x| 8 and 34), over a long ramp y 36 → 58 so
  the layers under the jersey (sleeve tops) drop almost as much — a short ramp let them poke through as grey
  streaks.

Check renders: `/tmp/gs/prender.py` (draws coloured: collar green, neck yellow, front V red, name plate orange).

## Weave texture (`jersey_weave.py`)

`weave_jersey0` (row 659) is 64×64 **8_8_8_8**, tiled, 8in32 endian, packed mips. The base level is written
with `apf_field_art_patch.encode_8888_base` (lossless, round-trip checked) from
`2k8Textures/edits/657_weave_jersey0.png`. The packed mip tail is kept stock (layout not decoded yet), so
distant players still use the original weave's mips.

## Known limits / ideas

- **The neck can't be revealed by moving the collar down.** The neck stub (draw 3) only covers the back of
  the neck; the head mesh's neck ends inside the collar, so lowering the collar shows background. Showing more
  neck would need new neck geometry (or extending the stub all the way round).

- Numbers can't get taller than ~1.0× with the mapping alone — the panel's spare v room is small (clips at
  1.18). Taller numbers would need the panel's positions extended.
- Name letters come from the game's own font; a heavier block font would mean decoding the font format.
- `global.iff` changes affect every team, not only the Patriots.
- `BoneScaleMap` files exist in the archive (2) and may control per-player body proportions — not explored.

## NB16 (GS84): measured column remap for the pads (`shoulder_reshape.py`)

Replaces the stacked drops of NB10–NB15. Per model:

1. Pieces found **by shape** (hi: torso 0, collar 2, neck stub 3; lo: head 0, torso 3, collar 4, stub 5).
2. Stock top-of-shoulder profile T0(|x|) sampled from the torso triangles, back (z < −1) and front (z > 1)
   separately. Stock back: 59 at the collar (|x| < 8), 57.5 plateau to |x| ≈ 24, falling to 45 by |x| 34.
3. Target Tt = flat H (back 55, front 55.5) out to the shoulder edge (≈ 27.5), rounded corner, stock fall-off
   beyond; Tt = min(Tt, T0) so nothing is raised (front V-neck untouched).
4. Every vertex with y > 38: y' = 38 + (y − 38)·(Tt − 38)/(T0 − 38) using the z-blended T0/Tt of its column —
   all layers of a column share one monotone map (no poke-through). Vertices above the surface ride with
   the shift; the collar ring moves rigidly by the shift (no fold); neck stub / lo head neck shift with a fade to
   0 at y 65.5 (attachment fixed).
5. x slim 8 % as before; lo head excluded.

Preview with the hi head placed at (0, +60, −7) in body space (fits the stock seal): `/tmp/gs/prender2.py`.

## NB17–NB20 (GS85–GS88): lower pads, lower head

- **Head bone (NB19, GS87):** the hi head and helmet follow `def_head` in the `player_lo` skeleton (bone 29;
  record vector_b at file offset 0x1dfa0). `lower_head_bone()` lowers vector_b.y (39.04 → 34.04 in NB19). This
  lowers every head and helmet in game, so the collar can come down without the "giraffe" neck.
- **NB20 (GS88):** the user saw shoulder ends higher than the collar, and the back-of-neck skin looked like a
  floating panel.
  - Head drop 4 (vector_b.y 35.04).
  - `COLLAR_LIFT` 1.5: back target is +1.5 inside |x| 9, fading by |x| 14.
  - `FRONT_RAISE` 2: front beside the collar, outside the V, may rise up to 2 toward the shoulder line.
  - `STUB_TUCK` 3: the neck stub moves 3 forward (+z), inside the head's own neck, so only the real neck shows.
- Settings: `reshape(h_back=54, h_front=54.5, slim=0.13)`. The NB19 version is kept as `shoulder_reshape_nb19.py`.
- **NB21 (GS89):** name plate text widened 1.2 → 1.4 (user: like the numbers).
- **NB22 (GS90):**
  - Name widen 1.3.
  - Digit counters shrunk 12 px per side (`uniform_numbers.bolden`, chessboard-offset of the edge bands; 4's
    triangle skipped; outer growth tried and dropped — it notched inside corners).
  - `CAP_TILT` 2.5 (bind-pose pad line slopes down to the edge, to cancel the in-game lift at the ends).
  - `COLLAR_TIGHTEN` 3 at 32–72° from the chest (front-side neck gap measured +3–5 cm with the reference head).
  - `HEAD_DROP` 5.
- **NB23 (GS91):** `untaper()`: number panel u scaled per vertex about the centre line (u 0.5) by
  f = 1 − slim·sy(y), cancelling the slim's taper; v shifted by dv/dy × (pad-remap Δy) so the digits keep their
  stock height and position. Front and back fitted separately. Check render: `/tmp/gs/numrender.py`.
- **NB24 (GS92):** neck stub → inner sleeve: each row's angles scaled to ±125° from the back around
  (0, z −2.3).
  - Bottom row: just inside the collar's inner edge (−0.4), 6.5 below the collar top.
  - Top row: inside both the neck (reference radius −1.2) and the collar, 4 above the collar top.
  - `STUB_TUCK` is unused.
  - `CAP_TILT` 4.
  - Preview with head yaw/pitch: `YAW=45 PITCH=25 python3 /tmp/gs/prender3.py out 55 -7 files`.
- **NB25 (GS93):**
  - **Rig finding:** in the hi model the torso draw and the arm draws share no bones. The jersey sleeve/cap is
    torso-skinned and the arm moves inside it.
  - `ARM_GATE`: vertices skinned to arm-only bones are never moved (moving them in bind pose slides the skin
    along the arm once it hangs).
  - `ARM_CLEAR` 0.6: per vertex, the jersey's move is scaled back until it stays outside the arm (normal test,
    kd-tree), then smoothed over 3 cm.
  - Numbers `TALL` 0.9 anchored at the top (v 0).
- **Tools now live in `player_tools/`** (`/tmp` gets wiped): `extract.py` (re-extract SCNEs to /tmp/gs),
  `prender.py` (`VIEWS=wide`, `YAW`/`PITCH`), `posed.py` (arms rotated down about the shoulder by skin weight),
  `numrender.py`, `pkgread.py`.
- **NB26 (GS94):** pad seesaw compensation.
  - The game tips the pad bones (torso palette 81/141/132/168, off-centre) up about |x| ≈ 20. This raises the
    outer part and drops the part next to the neck, which explains both the "shrug" and the dip by the neck.
  - Bind change: dy = −0.5 · w_pad · (|x| − 20.5), clamped to −5…+2.5.
  - `CAP_TILT` 0; `LEVEL` off.
  - Simulating the tip on GS93's model reproduces the reported dip; with NB26 the line comes out level to within ~0.5.
- **Stadium build after a /tmp wipe:** run `python3 tools/extract.py 445 1001 1430` first (make_kit reads `/tmp/gs/scan`).
- **NB27 (GS95):** GS94's front bulge was the near-neck raise applied on the chest too (front bind profile 57.9,
  above stock 57.2).
  - The raise is now back only, with wback = clip((−1 − z)/3).
  - No vertex is ever raised above its stock y.
  - Front bind profile is a flat ~55.6 to |x| 18, then falls.
- **South video (GS95):** measured against the banners (pitch 3.2 m ↔ 63 px), marker −1.0 / (222,160) gave a
  video centred at −0.8 m and 51 m wide, so ≈0.23 m per width unit and 0.119 m per height unit.
  - Now marker −0.2 / (211,153).
- **NB28 (GS97):**
  - **Distance model fix.** player_lo shares its upper-arm bones (33/93) between the torso draw and the arm draws.
    In `arm_fraction`, a shared bone now counts as an arm bone for arm-draw vertices; it also counts when most of
    its vertices are in the arm draws.
  - **Shared-bone jersey vertices** (`SHARED_W`) keep only part of the x slim, scaled down by that weight. They are
    clearance-tested against the resting arm only, since they rotate with the arm in game.
  - **Clearance:** `ARM_CLEAR` 1.0, tested against the arm rotated down 30/55/75° about (±22, 45, −1) as well as
    the bind pose. `ARM_SMOOTH` 6 cm, with a linear falloff.
  - **Front of the pads:** `FRONT_RAISE` 0 and h_front 53.5.
  - **Preview:** `posed.py` now moves vertices by arm + shared weight, which matches the game better.
- **NB29 (GS98):**
  - **BUG FIX:** `Tf = max(Tf, T0f + rise)` kept the whole front at or above stock since NB20, which was the
    front bump. It now applies only where rise > 0.
  - **Front at the collar:** stays at stock height, easing to the flat line from |x| 10 to 16 (`FRONT_COLLAR_X`).
    Dropping it right at the collar folded the collar at the V.
  - **Back:** h_back 53.
  - **Neck sleeve:** top row at collar +2.5 and rneck −1.5; span ±132° (150° showed in the V).
- **Field wall (GS98):** `WALL_FONT` Lato Black Italic, stretched 1.3× wide; background navy (16, 24, 50).
- **NB30 (GS99):** `HELMET_SCALE` 1.07 — the global.iff `helmet_00` SCNE (shell, cages, visor, helmet_lo) is
  scaled uniformly about the head centre via `helmet_warp.apply`, with boxes and bounding spheres refitted.
  The change is built into the same global.iff package as the body.
- **NB31 (GS102):**
  - **`GAME_LEVEL`:** `reshape_level` now runs 6 passes. Each pass measures the shoulder line after the
    simulated in-game pad tip (`_game_profile`) and lowers the target where that line sits above `GAME_H`
    (b 54.3, f 54.0) across |x| 8–26, smoothing over 13 samples.
  - **Arm check:** cap tops (y ≥ `CAP_Y` 47) are tested only against the hanging poses (12/40/60/75°). Lower
    parts are also tested against the bind pose.
  - **Neck sleeve:** top raised to collar +3.5.
- **`arm_tape.py`:** the elbow-tape draws are stretched 2× along the arm. Each vertex keeps its angle round the
  arm and sits 0.7–1.2 cm above the skin's 85th-percentile radius; skin weights are copied from the nearest arm
  vertex.
- **Weave mips:** `xenos_8888_mips.py` loads the 4_4_4_4 layout module with 4 bytes per texel. All 6 mip levels
  are box-filtered from the new weave and read back for verification.
- **NB32 (GS103):** the user found GS102's shoulders worse, so `GAME_LEVEL` is off and the arm check is back to
  GS101 (bind + 30/55/75°). Pad tops (y ≥ 47) use `CAP_CLEAR` 0.3 instead of 1.0.
  - Neck sleeve top at collar +7: an in-game shot showed the field between the head's neck edge and the collar,
    which my preview head placement never shows.
  - Turf tape stretch is off: in game it flapped away from the arm.
- **Afternoon light (GS103):** `SUN_TIME` afternoon 16.5 (sun 16° up, bearing 243°).
