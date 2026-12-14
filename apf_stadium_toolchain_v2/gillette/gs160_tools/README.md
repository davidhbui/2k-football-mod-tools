# GS160 build helpers (SF14, 2026-10-25)

These were written after the old session's `/tmp/gs` was lost (including `/tmp/gs/h2/pads.py`).

- **Pad mask:** `pads.py` is gone. `pads_mask.py` recovers the inner-pad UV mask: the 8 draw-0 islands that read
  22 in GS159's `helmet_00_occlusion`, matching it pixel for pixel. Saved as `../data/helmet_pads_mask.npy`.
  `bake_run.py` = `sf_bake_model.py __main__` using that mask.
- **Bake on the WARPED shell, not stock:** GS156–159 baked `f7feat.npz` on the F7 Pro-warped `helmet_00`.
  - A stock-shell bake gives broad normal-map differences.
  - A warped-shell bake reproduces GS159's helmet_normal (max 24/255, 0.04 % of pixels) and occlusion
    (15 px over 24/255).
  - Order: build global → extract `helmet_00` (`extract.py` / `scne_from_pkg`) → bake on it → rebuild global
    (geometry is bake-independent) → `f7_build.py`.
- **Paths:** these scripts use the device-VM layout (`~/mnt/Downloads/...`, `~/w/tmpgs` instead of `/tmp/gs`).
- **f7_build.py speed:** about 160 s per helmet. Run 4 in parallel per call.

## SF15 / GS164 (SpeedFlex refined with the Madden models)
1. `sf_hybrid.py` writes `data/sf_hybrid/maps.npz`. Broad shape comes from `data/madden_speedflex` (Madden shell,
   same `fit.npy` frame as the F7 Pro). Local detail comes from `data/speedflex_model` (Sketchfab, GS15x).
2. Build global with `HELMET_MODEL=sfhybrid`, `sf_model.DETAIL_GAIN=1.0`, `FM_SWAPS=facemask_swap.BATCH_SF` and
   the scorebug off.
3. Extract `helmet_00` and bake on it with the SF13 settings (`SF13=1`, `bake_run.py`).
4. Rebuild global.
5. Run `f7_build` with `GAIN=1.0` (copy: `f7_build_sf15.py`).

The SpeedFlex pipeline was checked first: it reproduces GS155's global byte-identical except for the occlusion's
DXT noise, and its helmet_normal to max 27/255.
