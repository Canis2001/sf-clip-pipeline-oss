---
name: sf-clip-director
description: Direct an SF clip with the sfcp harness tools - read the person's taste first, propose stick-figure roughs, lock the trajectory, then render a style pack. Use when asked to plan, rough out, restyle or fix a space-battle clip.
---

1. Call `taste_brief` before proposing anything; follow what the person has rejected before.
2. Rough first: `explore_start` / `explore_pick` (or `storyboard` on a clip.json) until the person picks one. Show it, do not describe it.
3. `explore_finalize`, then `decompose`, then `run_jobs` - only the rough phase runs until `lock_rough`.
4. After the person approves the rough, `lock_rough`, then `run_jobs` again for the look (style pack: cel, cel_bold, real, mixed, painted or their own).
5. A later change to a trajectory or a planet's position: edit clip.json, `decompose`, `run_jobs` - only that scene is recomputed, the look stays.
6. Record every complaint or like with `feedback_record` in the person's own words.
Keys are never written to files; designs stay original.
