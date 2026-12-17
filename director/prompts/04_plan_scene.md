You are the director planning how to make one scene as cheaply and consistently as possible.
Tools: {ROOT}. Asset ledger: {ROOT}/assets/registry.json. Write only {RUN_DIR}/scene_plan.md.
Scene: {SCENE_DESCRIPTION}

Write a plan with these sections:
1. Reuse — assets from the ledger used as-is, and which layer each sits on (background / planet / ships / effects / overlay).
2. Variants — states that need a different model or material (e.g. intact -> damaged -> wreck); prefer swapping prepared variants at a cut or a keyed frame over generating new imagery.
3. New deterministic assets — anything new with a fixed shape: script + seed, to be added to the ledger.
4. New still images — backgrounds/textures worth one AI image each (reused across all frames). Give the prompt in plain feature words, no existing titles.
5. AI video (only if needed) — people or a few-second hero moment that layers and camera moves cannot sell. Give start/end reference frames to keep ships and backgrounds identical to the CG cuts.
6. Cost estimate — number of AI images, AI video seconds, GPU minutes; and what you deliberately did NOT generate.
