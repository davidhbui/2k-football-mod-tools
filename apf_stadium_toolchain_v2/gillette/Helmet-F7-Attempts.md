# Schutt F7 helmet attempts (GS121–GS143), parked for the Riddell SpeedFlex

We worked on the F7 from GS121 to GS143. On 2026-10-24 we switched to the SpeedFlex, because it's more common
in the league and fits the game's helmet model better. This note lists what we tried, what worked and why
the F7 stalled, so we can pick it up again later.

## How the game's helmet works

- **One shell for every player.** It's `helmet_00` in `global.iff`.
  - It contains the close-up shell (`helmet_hi`), a low-detail version for distance shots (`helmet_lo`), a
    visor and 30 facemasks (`cage_01..30`).
  - `helmet_hi` draw 0 is the lower jaw section, draw 1 is the shell, and the rest is hardware.
  - Draw 1 has only about 1,400 points, roughly 1.5–2 cm apart.
  - The game only loads `helmet_00`, so we can't add a second shell.
- **24 stripe styles.** `uniform_helmet_00..23` each have a stripe mask (`helmet_color`) and a detail texture
  (`helmet_normal`, the lighting-direction texture that fakes bumps).
  - Detail can differ per style.
- **One shared shading texture.** `helmet_00_occlusion` holds the darkening for every helmet: slot blacks, inside
  pads and baked shadows.

## What controls what

| Detail | Where it lives | Notes |
|---|---|---|
| Outline / side profile | Geometry: an angle-based reshape around (z 1.5, y 5) | `helmet_fit.py` |
| Real step changes | Geometry: moving part of the shell in or out | Only the back ledge was done this way |
| Seams, panel bevels, slot dips | Detail texture (`helmet_normal`, all 24 styles) | `f7_paint.py` → `f7_build.py` |
| Slot blacks, seam darkening, black inside pads | Shared shading texture | `jersey_number_uv.py` (`HELMET_F7_OCC`, `HELMET_PADS_BLACK`) |

## What we tried, in order

1. **GS121–124: hand-built shape warp** (`helmet_f7.py`, using guessed settings). The rough look was fine,
   but the silhouette was wrong.
2. **GS125–127: fit to traced photos.** First the F7 Pro ad photo, then a side photo of Maye. The ad photo
   counted the visor and bumper as shell, which made the helmet too tall with a vertical front.
3. **GS128: fit to the flat side-view illustration** (traced automatically). The helmet came out too small on
   the head.
4. **GS129–131: sized by the facemask.** We lined the illustration's facemask up with the game's, tilted the
   shell forward 7°, kept the chin cup at its stock position and lifted the baked facemask shadows. Then:
   - moved the shell 1.5 cm forward
   - widened the temples 12% so the front and back views were round
   - stopped reshaping the facemask
   - flattened the stock raised centre stripe
   - GS131 was 4% bigger, which you then asked to undo
5. **GS132: sleeve fix** (`arm_tuck.py`, `card_follow.py`). Unrelated to the helmet, and kept.
6. **GS133: first proper details.**
   - the back ledge as a real 0.9 cm step in the shape
   - forehead and crown slots
   - softer slot edges, because steep painted edges had lit up as white streaks
   - black inside pads
7. **GS134–136: side panels traced from the product render.** We refitted the top and back to the clean side
   render, so the back curves in below the ledge. Then:
   - one-sided painted steps
   - a front trapezoid shelf
   - slits moved into the creases
   - a narrower, tapered lower shell (the Guardian Cap complaint)
   - several rounds of fixing creases that crossed or doubled up
8. **GS137:** halved the depth and darkness, rounded the cheek, made the helmet 3% bigger and made the
   trapezoid a soft raised shape.
9. **GS138–142: wireframe-led.**
   - one continuous upper line (trapezoid → side → crown)
   - rounded forehead arc (GS139)
   - crown plate and back slots, 8% bigger (GS140)
   - slit positions checked against the wireframes (GS141)
   - seams as grooves between smooth panels (GS142)
10. **GS143: cleaned up.**
    - round profile again (the squared-off arc made GS142 look rectangular)
    - 5% bigger
    - only slots that sit in a seam: forehead, two crown slots, long side slot
    - a soft rim on the real ear hole

## What we learned

- **Silhouette sources:**
  - Product photos with a visor or bumper give the wrong outline.
  - The flat illustration and the clean side render are good references, but hardware hides the forehead, so
    the front arc has to be set by hand as a round curve.
- **Size:** judge it by scaling the in-game face and a real photo to the same facemask width. Every visible
  difference so far had a size cause.
- **Painted detail can fake grooves and slots but not large flat planes.** The F7's look comes from many
  stepped panels and parallel seams, and the shell has too few points for crisp steps.
  - Moving the shape (like the ledge) works, but each step ramps over about 1.5–2 cm.
- **Black marks have to sit exactly in a seam.** Ones traced from photos (the L ear cutout, back slots) floated,
  because our ear hole and band positions don't match the real helmet.
- **The shared shading texture applies to every team.** Slot blacks and black pads can't be per team.

## If we go back to the F7

- Start from GS143.
- Raise the trapezoid and crown plate, and step in the side panel, by moving the shape (as with the ledge),
  sacrificing the back if needed.
- Keep painted detail to soft seams.
- Settings: `helmet_fit.py` (`SCALE_ALL`, `ARC_POWER`, `CHEEK_BOTTOM`, `LEDGE_*`) and `f7_paint.py`
  (`features_v9`, `W_B`/`W_C`, `SHELF_PTS`, `CROWN_G`).
  - Each round keeps a backup copy (`*_nbNN.py`).
- Reference files are in uploads:
  - illustration `1dd0c31e…`
  - side render `353a6a41…`
  - wireframes `2a0a1280…`, `d0aacf4d…`, `dabe055a…`, `337a815a…`, `dc86f4ea…`
