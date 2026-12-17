# Prototype: copy motion from a reference clip / 参考動画から動きを写す試作

Tag moving objects in a reference clip (ship1, ship2, planet1 …), track them, estimate camera rotation from the star field,
lift everything to absolute 3D (camera at frame 1 = origin), rebuild it in Blender with proxies (ship = cone, planet = sphere),
and check that the re-projection matches the source. Use only footage you have the rights to.

| Step | Script |
|---|---|
| 1 track each tag (CSRT + colour snapping), camera rotation from stars | `track.py` |
| 2 depth from apparent size → 3D absolute coordinates | `lift3d.py` |
| 3 keyframe proxies + camera in Blender, preview, `proxy_scene.blend` | `build_blender.py` |
| 4 compare source tracks with the re-projection → `check/report.json`, `check/compare.mp4` | `compare.py` |
| synthetic clip with ground truth | `make_synth.py` |

Run (from the repo root):

    .\pipeline.ps1 selftest                                   # synthetic test, must print all_match=True
    .\pipeline.ps1 track -Src clips\clip.mp4 -Tags clips\tags.json -Out runs\clip1

`tags.json` — box around each object in frame 1 (x, y, w, h in pixels); `size` is a rough real size (relative is fine):

    [{"name": "ship1",   "shape": "ship",   "size": 4,  "box": [100, 190, 40, 25]},
     {"name": "planet1", "shape": "planet", "size": 60, "box": [360, 110, 100, 100]}]

Match criteria: mean centre error < 2% of frame width and mean size error < 20%. With ground truth (`gt.json`) also
centre error vs truth < 2% and relative 3D position error < 15%.

Limits: camera rotation only (no translation from a monocular star field); depth from apparent size degrades when the
object turns a lot; assumes dark space backgrounds and objects of distinct colours.
