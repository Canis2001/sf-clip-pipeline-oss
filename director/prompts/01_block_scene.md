You are the director of a short space scene. Tools live in {ROOT} (read README.md and stage1_motion/README_shotlist.md first).
Write files only inside {RUN_DIR}. Do not change anything else.

Brief: {BRIEF}
(Example: "A large yellow battleship spirals after a small blue cruiser, fires warning shots, then lands a hit; 10 s, 24 fps, 1280x720.")

Steps:
1. Copy {ROOT}/stage1_motion/shotlist_example.json to {RUN_DIR}/shotlist_v1.json and rewrite it for the brief:
   actors (reuse the asset ids in assets/registry.json where possible), paths, fire, shots (3–5 cuts).
2. Check it:   pipeline.ps1 validate -Shotlist {RUN_DIR}/shotlist_v1.json        (must print SHOTLIST_OK)
3. Block it:   pipeline.ps1 blocking -Shotlist {RUN_DIR}/shotlist_v1.json -Out {RUN_DIR}/v1
4. Read {RUN_DIR}/v1/framing_report.json. Targets: every ship that matters in a cut has on_screen >= 0.8, the subject of the cut has size_avg >= 0.15.
   Look at review_contact.jpg. Fix and bump the version (v2, v3 …), at most 4 rounds.
5. Write {RUN_DIR}/director_notes.md: per cut the intent, camera, seconds, fire timing, final FRAMING numbers, remaining problems,
   and requests for the next stage (which reusable asset goes where, lighting, effects).
Reply with the final FRAMING line and the path of the last version.
