# Contributing

Thanks for helping! Japanese or English are both fine in issues and PRs. / Issue・PR は日本語でも英語でも大丈夫です。

## Ground rules

1. **Keep the core principle.** Prefer reuse + layers + transforms + camera moves. A change that adds per-frame AI generation
   needs a clear reason in the PR (what reused assets could not do).
2. **Deterministic assets.** New shapes are scripts with a seed, registered in `assets/registry.json`. New images are files with their
   prompt saved next to them, also registered.
3. **No machine-specific values.** No absolute paths, user names, drive letters or accounts in code or docs. Add a setting to
   `sfcp.config.example.json` (with an env var) instead.
4. **No secrets.** Never commit API keys, tokens, cookies, `.env` or `sfcp.config.json`.
5. **Original designs only.** Do not add names, logos or designs from existing films, games or shows — in code, prompts, examples or images.
6. **Agent-safe scripts.** Blender scripts take `-- <out_dir> [options]`, write only inside `<out_dir>`, and print one marker line
   (`XXX_DONE` / `XXX_SAVED`) that `pipeline.ps1` greps.

## Before opening a PR

```bash
python -m py_compile $(git ls-files '*.py')
python tools/validate_shotlist.py stage1_motion/shotlist_example.json examples/chase_demo/*.json
bash -n tools/*.sh
```

If you touched a Blender stage, also run it once (e.g. `pipeline.ps1 blocking ... -NoRender` or a `-Still` frame) and attach
the contact sheet or still to the PR. CI runs the three checks above.

## Licence

By contributing you agree that your contribution is licensed under GPL-3.0-or-later.
