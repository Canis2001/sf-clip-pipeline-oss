# Cut 5 (S5) destroyer explosion layer

Replaceable FX layer for the fleet bench edit, cut 5 = scene **S5** (edit time 6.625–10.417 s, 91 frames @ 24 fps).

## USE THESE (2026-12-20 17:40 JST)
- `exr_v2_alpha/` fireball, alpha raised from brightness (a = max(a, clip((max(rgb)-0.02)/0.8,0,1)), RGB unchanged), ZIP. Works with premultiplied OVER and with straight-alpha readers.
- `exr_fg_v2_zip/` foreground sparks/debris (no fire inside), ZIP.
- `exr_v2_zip/` = exr_v2 bit-for-bit content in ZIP (alpha still ~0: additive light; only valid with premultiplied OVER / add).
- Do NOT use old `exr_fg/` (volume holdout failed, fireball emission leaked in).
- EXRs are scene-linear Rec.709, no view transform baked (apply AgX/Filmic downstream). HDR up to ~5000. Glare baked.
- Why the fireball looked missing: it is an emission-dominated volume, film alpha ~0. Reading it as straight alpha (rgb*a) leaves only sparks.

## Versions
- **v2 (recommended)**: `exr_v2/cut05_expl_0001-0091.exr`, scene `cut05_explosion_v2.blend`, bake `cache_v2` (res 192, core fuel to f26, burn 0.28, fuel 3.2). Red-orange ramp, white core holds to ~8.6 s, two extra time-shifted lobe copies of the same volume stacked in (edit-style layering), late 3D-noise breakup from f48 so the cloud splits into glowing chunks with dark gaps.
  Re-render: `blender -b --factory-startup -P src/render_cut05.py -- --cache D:/ai_tmp/cut05_explosion/cache_v2 --layers --frames all --samples 64 --save --blend D:/ai_tmp/cut05_explosion/cut05_explosion_v2.blend --out D:/ai_tmp/cut05_explosion/exr_v2`
  Check sheets: `try_v2a/b/d/f.jpg`, `final_sheet_v2_small.jpg`.
- **Foreground sparks/debris layer**: `exr_fg/cut05_expl_0001-0091.exr`, scene `cut05_fg.blend`. Same camera/spec (960×540 RGBA premultiplied, linear, Glare baked). Only pieces thrown at the lens (900 spark streaks, 75 dark irregular chunks lit by the blast); the fireball volumes are rendered as **holdout**, so pieces still inside the fire are already cut out. Stack order: background / ships behind → `exr_v2` → `exr_fg` → foreground blue bow (ships layer). Toggle with `--fg` in `src/render_cut05.py`.
- v1: `exr/` (kept, not overwritten). Same spec as below.

## Files (v1)
| path | what |
|---|---|
| `exr/cut05_expl_0001.exr … 0091.exr` | the layer. Frame N = S5 frame N (poses.json `f`), shotlist camera `f = N-1`. |
| `cut05_explosion.blend` | the scene that rendered it (camera, anchor, volume, GN sparks/debris, compositor) |
| `cache/data/fluid_data_*.vdb` | Mantaflow gas bake (96 frames, res 128, 12 m local box) |
| `src/bake_sim.py` | re-bake: `blender -b --factory-startup -P src/bake_sim.py -- cache --res 128 --frames 96` |
| `src/render_cut05.py` | re-render: `blender -b --factory-startup -P src/render_cut05.py -- --frames all --samples 64 --save --out D:/ai_tmp/cut05_explosion/exr` |
| `src/preview_sheet.py` | reference-vs-layer contact sheet at the same seconds |
| `progress_v1_sheet.png`, `test5/sheet.png` | visual checks (v1, v3) |

## Spec
- 960×540 (S5 `render_px`), OpenEXR half, DWAA, **RGBA, premultiplied alpha**, scene-linear (Rec.709 primaries). Film transparent: background alpha 0.
- Cycles (GPU OptiX), 64 spp + OIDN.
- Compositor **Glare (Fog Glow, threshold 8, strength 0.3) is already baked in**; glow outside the fireball has alpha≈0 (additive light). Comp with a premultiplied *over* (A over B), no unpremultiply.
- Camera: read verbatim from `runs/fb1/scenes/S5/shotlist.json` shots[0].camera.frames (pos / look_at / lens, sensor 36 mm horizontal, up +Z). World: metres, +Z up, right-handed.
- Blast anchor: `yellow` position from `runs/fb1/scenes/S5/poses.json` per frame (the fireball rides with the destroyer, FOLLOW=1.0). On screen it sits at ~(0.47, 0.45) of the frame at f1, like the reference.
- Content: Mantaflow fire+smoke volume (12 m box scaled ×92 → ~1.1 km domain; visible fireball ~45 % of frame width at start), white-hot flash held ~2 s then cooling to orange cloud; GN Simulation Zone sparks (1400 streaks oriented to velocity) and debris (90 spinning plates), biased toward the camera; an internal point light.
- **Not included**: the blue bow in the foreground and the yellow ship itself — they come from the main ships layer and should be comped over/under this layer. No holdout against ships was rendered (the main ships layer should sit over this one where the bow passes in front).
- The main run is read only; nothing in `D:\ai_tmp\sfcp-fleet` (feat/fleet) was changed.
