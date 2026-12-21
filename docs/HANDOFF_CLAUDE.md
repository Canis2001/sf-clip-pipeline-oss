# Claude への引き継ぎ (Antigravity → Claude, 2026-12-21)

SF クリップ制作（艦隊戦完コピ・ベンチ & ハーネス v2）の Antigravity 側作業をまとめ、Claude へ引き継ぐドキュメントです。
すべてのローカルパスは Windows ユーザー名を含まず、`%USERPROFILE%` または `D:\ai_tmp\...` で記載しています。

## 1. このリリースで入ったもの

### (A) `fleet_fable` `v09` モーション・ルックデブ全面刷新 (`wip/fleet_fable/`, `docs/progress/`)
- `v08` が「動きがぎこちない」「色がダサい」「効果音が安っぽい」と差し戻されたため、`build_cut.py` / `post.py` / `audio.py` / `scene_table.json` / `style_bible.md` を抜本改修し、**独立監査（`@verifier`）で PASS** を取得。
- **実 Blender キーフレーム + 180° シャッター Motion Blur**:
  - 以前はフレーム 0 で `matrix_world` を直接書き換えていたため Motion Blur がゼロだった。
  - `build_cut.py` でカメラ・惑星・全艦・`hide_render`・`fx_lights` を `-1..N` フレームへ実 `keyframe_insert` し、`sc.frame_set(f)` と `sc.render.use_motion_blur = True`（`shutter=0.5` / `CENTER`）を有効化。
- **重厚な 3D カメラ運動 & 慣性モーション**:
  - カメラ位置の 3D ドリー／パララックス＋低周波インパルスの被弾キック（`c45` / `c7`）。
  - `c12`: 青旗艦の頭上フライバイに遠近感・バンク角を追加。
  - `c7`: 被弾時の実リコイル＋緩やかな傾き（listing roll）。
  - `c8`: `yL` / `yR` のロボット的な左右対称性を崩し、奥行き・タイミング・バンク角をずらした連続滑空。
- **ミリタリー金属調ルックデブ (`apply_weathering_pass()`)**:
  - リンク済みマテリアルへ非破壊のプロシージャル風化パス（HSV 彩度低下・汚れ・ノイズラフネス・金属光沢・マイクロバンプ）を適用。LEGO 黄／玩具青を脱し、風化したオーカーチタン＆ダークネイバルスレートへ刷新。
  - `c8` 背景: 明るい青の壁紙感を排し、深い漆黒宇宙＋控えめな遠景インディゴ／シアン星雲ミストに変更。
- **テーパー付きエネルギーボルト & 仕上げ (`post.py`)**:
  - `draw_tapered_bolt()`、方向性マズル／着弾フラッシュ、アナモルフィックストリーク、`chromatic_aberration`、フィルムグレイン。
- **低周波シネマティック音響（ローカルのみ。公開 mp4 は無音）**:
  - `audio.py` を刷新し、80s 風 *pew-pew* レーザー音を撤廃。`mix_v09.wav` の FFT 実測値: `0-80 Hz: 73.12%`、`80-250 Hz: 22.00%`（**<250 Hz が 95.12%**）、`250-1000 Hz: 4.77%`、`1-4 kHz: 0.11%`、`4-24 kHz: 0.00%`（`peak=0.891` / `-1.0 dBTP`）。※FFT とコード検査で確認済み、人間の耳での試聴は未実施。
- **プリチェック & 公開プレビュー**:
  - `precheck_v09_final.json`: `ok=true, error_count=0, warning_count=0`。
  - 公開用プレビュー（参考フレームなし・自作側のみ・無音）:
    - `docs/progress/fleet_fable_final_v09_480p.mp4`（`h264 854x362 24/1`, `20.583s`, `1,954,222 B`, **音声ストリーム 0 本**）
    - `docs/progress/preview_ours_v09.jpg`（`553,512 B`）
  - フル解像度音声付き版 `D:\ai_tmp\fleet_fable\out\final_v09.mp4`（`1280x544`, `20.6s`, `36.7 MB`）および参考比較用 `sheet_v09.jpg` / `compare_v09.mp4` はローカル専用で非公開。

### (B) 承認済み v3.2 Geometry Nodes 艦アセット (`wip/turret_closeup/`)
- 純 Blender 5.3 Procedural Geometry Nodes 版の黄B（戦艦）・青C（槍型巡洋艦）スクリプトと `.blend`、仕様書を更新。
  - `ship_gn_lib.py`, `build_ships_v3.py`, `render_turnarounds_v3.py`, `check_and_sheet_v3.py`, `run_v3_pipeline.py`
  - `asset/SPEC_ships.md`, `asset/yellow_ship_asset.blend`（430 KB）, `asset/blue_ship_asset.blend`（458 KB）
  - `docs/progress/ships_v32_pairwise.jpg`（244 KB、参考フレームなし・`varA/varB/varC` 照明比較シート）
- `out_v3/metrics_v3.json` にて `varB`（CinemaFill）採用: 黄B/青C とも全視点 `speckle <= 8.0` PASS、`clipped=False`。

### (C) ハーネス v2 / Orchestrator / Colab Infra / OpenClaw 自律 / MCP v2
- `D:\ai_tmp\sfcp_pr15\` の検証済み成果物を、`sfcp-clean` の既存 `feat/fleet` モジュール（`board`, `compare`, `gpucheck`, `anime_look --ink hull`, `video.py` Windows fontfile 等）を保ったまま 3 方向マージして統合。
  - `docs/{COLAB_INFRA,HARNESS_V2_DESIGN,ORCHESTRATOR_SPEC,MCP_DESIGN,OPENCLAW_AUTONOMY}.ja.md`
  - `schemas/{shots_v2,review_p1_p3,orchestrator_state}.schema.json`
  - `harness/{camera_moves,checks,orchestrator,slots,runtimes,executors,run,mcp_server,nullclaw,core}.py`
  - `tools/{colab_cgi.sh,colab_pull_job.sh,colab_pull_test.py}`（LF 改行保持）
  - `plugin/{plugin.json,.claude-plugin/plugin.json,skills/sf-clip-director/SKILL.md}`
  - `tests/{test_harness_v2,test_run_fixes,test_mcp_v2}.py`
- **テスト結果**: `python -m pytest -q` → **204 passed in 391.58s (0:06:31)**（既存テスト + v2 テスト 72 件すべて通過）。

## 2. 最重要の教訓（再発防止）

> **レビューでは静止画サムネイルだけで判定せず、必ず実際の `.mp4` 動画を再生・確認すること。**
> `v08` 以前は静止画シート中心のチェックだったため、「実写では Motion Blur ゼロでカクつく」「左右対称のロボット的スライド」「安っぽい高周波 *pew-pew* 効果音」を見逃した。
> `v09` 以降は (1) 実 `.mp4` 視聴、(2) `ffprobe` での音声ストリーム・解像度・fps 確認、(3) `keyframe_insert` / `frame_set` / `use_motion_blur` のコード確認、(4) 音声 FFT スペクトル確認を必須ゲートとする。

## 3. 正直な残課題・軽微ノート

### `v09` に対する `@verifier` の軽微ノート（非ブロッカー）
- **P2**: `c7` の `00:13` 付近、火球ピーク中心に一瞬（約 1〜2 コマ）わずかな暗赤の輪郭リングが出る（HDR knee アーチファクト）。
- **P3**: `c12` の `00:03` 付近で旗艦が一瞬フレーム端に接近する（`00:03.62` で抜ける）。`c8` の `00:18` 付近、`yR` 側舷の太陽ハイライトがややホットな銀クリーム寄り（玩具黄ではないが要確認）。
- **未実施**: `mix_v09.wav` の人間の耳での最終試聴（FFT 上は 95.12% が `<250 Hz`）。

### 未完了・次の工程（Claude 向け）
1. **Colab 実機テスト**: `tools/colab_pull_job.sh` 上での EEVEE 動作検証と Google Drive マウント導線の実測（CLI からの `drivemount` はブラウザ同意が必要で失敗するため、代替導線または事前マウント手順の確認）。
2. **実録 Foley 効果音への差し替え**: 現在の `audio.py` は合成低周波ミックス。制作規約どおり実録の爆発・金属軋み・エンジン音素材へ置き換える。
3. **本番解像度 `1920x816` レンダー**: 現状は `1280x544` プレビュー。Colab GPU 確保後に `1920x816` で最終書き出しを行う。
4. **非公開リポジトリ側の PR 統合**: 元リポジトリ側の未マージ PR（PR15 等）の整理・マージ。
5. **個別カットの微調整（必要時）**: 上記 `c7` 暗赤リング（P2）、`c12` 寄りすぎ / `c8` ハイライト（P3）、および `cut05_explosion` v3 描画など既存バックログ（`docs/HANDOFF_ANTIGRAVITY.md` 参照）。`copy_8JKikIU1wto` のローカル `copy_full.mp4` 結合は 2026-12-21 に実施済み（参考関連のため非公開・ローカル専用）。

## 4. 2026-12-21 Antigravity 追補（OpenClaw 作品指示・CI 修正・個人情報監査）
- **OpenClaw 作品指示対応**: `harness/mcp_server.py` に `director_brief_start` ツール（全 50 ツール）と `SFCP_RUNS_DIR` 解決を追加。`harness/openclaw_setup.py` + `python -m harness openclaw` CLI を新設し、Windows では別 OS アカウントから起動できる Blender 同梱 Python を自動選択。`plugin/skills/sf-clip-director/SKILL.md`・`README.md`・`README.ja.md`・`docs/OPENCLAW_AUTONOMY.ja.md`・`docs/MCP_DESIGN.ja.md` を更新。
- **CI 修正**: `tests/test_harness_v2.py` の `pytest` 依存・個人名ダミー文字列・固定 `D:\ai_tmp` パスを除去し `unittest.TestCase` + リポジトリ相対パスへ移行。
- **パス・個人情報除去**: ドキュメント 4 件の固定 Public パス表記を `%PUBLIC%\cgi_recon` へ置換し、`wip/turret_closeup/turret.blend` と `wip/turret_closeup/asset/turret_yellow_asset.blend` の埋め込み絶対ユーザーパスを Blender 5.3 ヘッドレス保存で除去（`git grep` 0 件）。
- **ローカル設定・版**: `pyproject.toml` を `0.2.0` に更新。
