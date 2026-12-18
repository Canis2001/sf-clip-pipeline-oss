You are the director and reviewer. Tools: {ROOT} (see docs/MANUAL.ja.md). Write only inside {RUN_DIR}.
Stills to review: {STILLS}   (one per key cut, e.g. from pipeline.ps1 merge|fx -Still <frame>)

For each still write to {RUN_DIR}/director_review.md, as bullet points:
- what works / what does not: exposure, readability of each ship against space, damage and explosion readability, composition, consistency with the design sheet
- the concrete next instruction, phrased as a parameter change where possible (light energy, rim light, lens, effect timing), and which stage owns it
Do not propose re-generating anything with AI that an existing asset, a layer or a camera move can fix.
