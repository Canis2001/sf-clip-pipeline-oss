# 公開内容の一覧 (2026-12-21 更新)

## 含めたもの
- ハーネスと各工程のコード: `main` に `feat/fleet`(654dea1)、PR15(cc0e8db)、さらに検証済み **Harness v2 / Orchestrator / Colab Infra / OpenClaw 自律・作品指示 / MCP v2** を統合。
  - 追加・更新ドキュメント: `README.md`, `README.ja.md`, `docs/{COLAB_INFRA,HARNESS_V2_DESIGN,ORCHESTRATOR_SPEC,MCP_DESIGN,OPENCLAW_AUTONOMY}.ja.md`、`docs/HANDOFF_CLAUDE.md`。
  - 追加・更新ツール: `director_brief_start` MCP ツール（`SFCP_RUNS_DIR` 対応、全 50 ツール）、`harness/openclaw_setup.py` + `python -m harness openclaw` CLI（クロスユーザー Blender Python 自動選択・秘密情報書き込みなし）、`plugin/skills/sf-clip-director/SKILL.md`（作品指示セクション追記）。
  - CI 修正: `tests/test_harness_v2.py` の `pytest` 依存と固定 `D:\ai_tmp` パスを除去し `unittest.TestCase` + リポジトリ相対パスへ移行。ドキュメントの固定 Public パス表記を `%PUBLIC%\...` へ置換し、`.blend` 2 件（`turret.blend`, `turret_yellow_asset.blend`）に埋め込まれていた絶対ユーザーパスを Blender 5.3 ヘッドレス保存で除去。
  - 追加スキーマ: `schemas/{shots_v2,review_p1_p3,orchestrator_state}.schema.json`。
  - 追加・更新ツール: `tools/{colab_cgi.sh,colab_pull_job.sh,colab_pull_test.py}`（LF 改行）。
  - プラグイン更新: `plugin/plugin.json`、`plugin/.claude-plugin/plugin.json`、`plugin/skills/sf-clip-director/SKILL.md`（v0.2.0）。
- 本編の作業ツリーで未コミットだった `step3_merge/merge.py` の変更、`assets/ships/`(仕様。.blend は `wip/turret_closeup/asset/` の新しい版のみ)、実行状態の写し `examples/fleet_bench/runs_fleet1.snapshot.json`。
- 場面表 `examples/fleet_bench/scene_table.json`、参考の書き起こし `examples/fleet_bench/reference/storyboard.json`(文字と数値のみ)。
- 各担当の作業 `wip/`:
  - `wip/turret_closeup/`: 承認済み **v3.2 Geometry Nodes 艦アセット**（`ship_gn_lib.py`、`build_ships_v3.py`、`render_turnarounds_v3.py`、`check_and_sheet_v3.py`、`run_v3_pipeline.py`、`asset/SPEC_ships.md`、`asset/yellow_ship_asset.blend` 430 KB、`asset/blue_ship_asset.blend` 458 KB）および既存砲塔ファイル。
  - `wip/fleet_fable/`: **`v09` 刷新版**（`scene_table.json`、`style_bible.md`、`scripts/*.py`・`*.sh`）。EXR、`.blend`、`work/`、音声、比較動画・シートは除外。
  - 5カット目の爆発(`wip/cut05_explosion/`)、背景と護衛艦(`wip/cut_bg_fleet/`)、2本目の完コピ(`wip/copy_8JKikIU1wto/`)、ハーネス実走修正(`wip/harness_run_fixes/`)。
- 途中経過 `docs/progress/`: 自作レンダーのみの縮小版（参考動画・参考コマ・音声トラックなし）。
  - 今回追加: `fleet_fable_final_v09_480p.mp4`（854x362, 24fps, **0 音声ストリーム**）、`preview_ours_v09.jpg`、`ships_v32_pairwise.jpg`（244 KB、照明バリアント比較）。
- `docs/WASTE_LOG.md`、`wip/copy_8JKikIU1wto/WASTE.md`、`docs/HANDOFF_ANTIGRAVITY.md`、`docs/HANDOFF_CLAUDE.md`。
- LICENSE(GPL-3.0)、NOTICE、`docs/CREDITS.md`。

## 除いたもの
- 認証情報: `keys.json` `grants.json` `.env` `sfcp.config.json`。新規・変更・ステージ対象ファイルを主要なキー形式とテスト用文字列の正規表現で走査し、検出ゼロを確認（テスト内の伏字化検査リテラルも分割文字列化済み）。
- 個人情報: 過去コミットの作者メールアドレス、Windows のユーザー名、発注者の名前。公開側コミットは匿名 `noreply@users.noreply.github.com` で作成し、パスは `%USERPROFILE%` または `D:\ai_tmp\...` を使用。
- 作業ログ: `openclaw_ship_build_task*.txt`(公開側の履歴から削除)、各フォルダの `*.log`。
- 他人の参考動画、切り出したコマ、参考と並べた比較画像・比較動画・比較ページ(`ref_fleet/`、`ref_8JKikIU1wto/`、`compare_*.mp4`、`sheet_v0*.jpg`、`cmp3*.jpg` の参考列、`index.html`)。比較画像は自作側だけを切り出して `docs/progress/` に置いた。
- 大きなファイル: EXR 連番(約 2,000 枚)、流体キャッシュ(.vdb / .uni)、`runs/`(2 GB)、`assets/fx/`(1.3 GB)、`waveletNoiseTile.bin`(25 MB)、`pkg.tgz`、原寸の動画と PNG、`.blend1`。
- 音: 公開動画の音声トラック(`ffprobe` で 0 ストリームを確認)。
- 中身を確認していない .blend: `cut05_explosion/*.blend`、`cut_bg_fleet/*.blend`、`copy_8JKikIU1wto/models/*.blend`、`fleet_fable/assets/*.blend`(スクリプトから作り直せる)。
