# wip/ — 各担当の作業スナップショット (2026-12-20)

本体にまだ統合していない作業を、そのままの形で置いています。動かす前に次を確認してください。

- スクリプト内のパス(`D:/ai_tmp/...`、`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`)は作業 PC のものです。自分の環境に合わせて書き換えてください。
- EXR 連番、流体キャッシュ(.vdb)、描画結果は大きいので入っていません。スクリプトから作り直せます。
- 参考動画とそのコマは入っていません。

| フォルダ | 中身 |
|---|---|
| `turret_closeup/` | 砲塔アップと艦アセット。`asset/SPEC.md` `asset/SPEC_ships.md`、.blend、生成スクリプト |
| `cut05_explosion/` | 5カット目の爆発レイヤー。`README.md` と `src/` |
| `cut_bg_fleet/` | 背景と護衛艦レイヤー。`README.md` と `scripts/` |
| `copy_8JKikIU1wto/` | 2本目の完コピ。台本 `SCRIPT.md`、無駄の記録 `WASTE.md`、`scripts/`、`colab_pkg/` |
| `fleet_fable/` | 一気に完成させる別ルート。`scene_table.json` と `scripts/` |
| `harness_run_fixes/` | ハーネス実走の修正(未統合のパッチ)。`feat/fleet` 側と衝突するためパッチのまま |

全体の状況は `docs/HANDOFF_ANTIGRAVITY.md`。
