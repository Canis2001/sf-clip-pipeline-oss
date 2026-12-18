Director, one cut needs fixing. Tools: {ROOT}. Write only inside {RUN_DIR}.
Reference frames: {CONTACT_SHEET}
Problem: {PROBLEM}
(Example: "In C5 (9.5–14 s) the blue ship is under 10% of the frame and is hidden behind the yellow ship around 11 s.")

1. Copy {RUN_DIR}/shotlist_v{N}.json to shotlist_v{N+1}.json and change only {CUT}.
   Target: {TARGET}  (example: blue size_avg >= 0.25 and on_screen >= 0.95; yellow small in the back, never overlapping blue)
   Tools you may use: lens, offset, look_at, splitting the cut in two. Do not change other cuts.
2. pipeline.ps1 validate -Shotlist ... then pipeline.ps1 blocking -Shotlist ... -Out {RUN_DIR}/v{N+1}
3. Repeat until the target is met (max 4 rounds). Write the changes and numbers to {RUN_DIR}/v{N+1}/director_notes.md and reply with the FRAMING line.
