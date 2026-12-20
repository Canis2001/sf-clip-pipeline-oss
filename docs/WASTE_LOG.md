# Waste log (2026-12-20, fleet bench copy of the reference)

Kept so the harness redesign after the first full copy is built from what actually cost time.
Format: what happened -> cause -> what would have avoided it.

| # | Waste | Cause | Avoid by |
|---|-------|-------|----------|
| 1 | Rounds 1-10 tuned numbers (cut length, brightness, pace) against a reference nobody had transcribed | No cut-by-cut script of what the reference shows | Transcribe the reference first: per cut, planet/ship positions and sizes in screen fractions, beam directions, explosion size (storyboard.json `measure`) |
| 2 | Beams and ships out of scale (user caught it) | Beam width and muzzle position were not derived from ship size; checks missing | Size every effect as a fraction of the ship; stop checks `beam_scale`, `muzzle_on_hull` (done) |
| 3 | Cheap 2D star/ring/puff sprites doubled the 3D effects | Effects added without looking at the frame | Look at frames before reporting; one effect per event |
| 4 | Stale scene composites reused after the explosion asset changed (explosion never appeared in r12) | Job inputs hash did not include the asset directory | Hash `assets/fx/*` into comp.scene inputs; or always delete comp on asset change |
| 5 | Planet recoloured to yellow (r14) | Channel mixer matrix guessed, not checked on a frame | Colour changes get a one-frame preview before a full re-render |
| 6 | Full re-render for a one-cut camera change | `decompose` invalidates every upstream job | Scope invalidation to the changed cut; cache per-cut |
| 7 | Hours blocked on OpenClaw sign-in | Credential lived in the Gateway profile the agent could not see | Preflight check of the director's auth at run start; fall back to a local path (AI Studio script / Claude) instead of waiting |
| 8 | Shake check stopped S6 after a close camera was chosen | Camera offset picked by eye | Probe screen size/edge distance numerically before rendering (done by hand in c3.py; should be a harness step) |
