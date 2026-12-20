# OpenClaw production brief: fleet gun battle, built to a realistic Blender VFX level

You are the director and lead artist. Claude runs the harness (measure, compare, schedule, Colab), and you make
the shots. This brief replaces "make the ship spec JSON": build things properly from the start.

## Target level

The quality bar is the person's example: a personal, photoreal Blender VFX battle short ("Battleship Yamato
Anti-Aircraft Battle | Blender VFX" on YouTube). Use it for the level of craft, not for content. Our clip is an
original space fleet battle near a planet: no existing ship designs, names or logos, and no WWII ships.

What makes that level, and what we need from you:

1. **Ships modelled properly**, not boxes:
   - a strong silhouette from the side and from 3/4;
   - three scales of form: main hull, then armour belts, decks and sponsons, then fittings (turrets with barrels,
     vents, antennas, sensor masts, hatches, lights);
   - bevelled edges, so every edge catches a highlight;
   - panel lines from geometry or a normal/bump map, regular and following the hull, never random speckle;
   - real scale: 180 to 300 m ships, with small parts (railings, light dots) to give scale.
2. **Materials**: PBR in Cycles.
   - Painted metal with wear on edges: roughness variation, a little dirt in crevices, and emission for windows and
     engines.
   - The planet is already a photoreal still (`look/planet_views.json`). Keep it.
3. **Light**:
   - one hard sun as the key light (direction as in `step3_merge/merge.py` "key");
   - a weak cool fill from the planet;
   - engine and weapon light that lights the hull nearby;
   - no flat ambient.
4. **Smoke, fire and explosions as simulation**:
   - Mantaflow (or an OpenVDB asset you make yourself) for hits, burning wounds trailing smoke, and the ship's death
     explosion with debris.
   - Set them up on the PC at low resolution. Claude bakes them and renders the frames on Colab L4: give a `.blend`
     with the domain at the final resolution and the cache path relative.
5. **Camera**:
   - a physical lens: 35 to 85 mm for close shots, plus depth of field on close-ups;
   - a little handheld shake, and impact shake on hits;
   - motion blur on;
   - no camera inside the planet or inside a ship.
6. **Finish (the edit layer)**: filmic or AgX tone, slight bloom on bright lights, light grain, a vignette, and a little
   chromatic aberration at the frame edges.

## What to deliver, and where

Work in `%PUBLIC%\sfcp_director\` (normally the Public user folder) (you can read and write there). For each item, give a `.blend` plus the Python
script that builds it, so the result can be rebuilt:

| Item | File | Notes |
|---|---|---|
| Yellow battleship v5 | `ships/yellow_battleship_v5.blend` (object `yellow_hero`, plus `yellow_hero_damaged` and `yellow_hero_wreck`) | warm yellow plus dark trim, 280 m |
| Blue cruiser v5 | `ships/blue_cruiser_v5.blend` (object `blue_hero`, plus damaged and wreck) | blue plus white, cyan glow, 180 m |
| Turnaround stills | `ships/<ship>_turn.png` | side, top, front, 3/4 front, 3/4 rear, and a close-up of a turret area, in the scene's own lighting |
| Explosion / smoke setups | `fx/hit_small.blend`, `fx/burning_wound.blend`, `fx/death_explosion.blend` | domain, emitter, shader; low-res preview frames as PNG |
| Shot designs | `shots/S1..S8.json` | camera rig as in `harness/director.py` (target, with, fit, angle or offset, swing_deg, shake), plus lens_mm, dof, and which fx go where |

Keep the object names, so the harness can swap models into all 8 scenes (`step1_models/swap_ship.py`).

## Acceptance (you must check by eye before you say a step is done)

Look at your own renders at full size, not only the numbers. A step is not done while any of these shows:

- dark specks or random dots on a hull. The harness measures this: `speckle` above 8 per 1000 bright pixels fails;
- a ship that reads as stacked boxes at 3/4 view;
- flat, unlit surfaces with no edge highlights;
- smoke or fire that looks like a flat sprite in a close-up;
- the camera inside geometry, or a ship clipping through another;
- anything that resembles an existing franchise ship or logo.

For each delivery, write `REPORT.md` next to it: what you made, the stills you looked at, anything you are unsure
about, and the time it took.

## How we work together

- Claude measures every round against the reference (Star Wreck CC clip) and sends you the gaps: `compare.json`
  shortfalls and side-by-side images.
- You decide the fix and make it. Claude does not change your designs without telling you.
- Heavy work, meaning baking simulations and final Cycles frames, goes to Colab L4 through Claude. Light previews
  render on the PC.
- If something blocks you, write it in `BLOCKERS.md` in the folder. Do not stop the other items.
