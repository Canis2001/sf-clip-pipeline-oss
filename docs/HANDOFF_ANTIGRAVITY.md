# Antigravity への引き継ぎ (2026-12-20 時点)

この文書は、SF クリップ制作(艦隊戦の完コピ・ベンチ)の作業をいったん Antigravity に渡すためのまとめです。
状況はすべて 2026-12-20 18:00 JST ごろのファイルから読み取ったものです。ファイルから確認できなかった点は「未確認」と書いています。

## 1. リポジトリ構成

| 場所 | 中身 |
|---|---|
| `harness/` | ハーネス本体。plan → decompose → run → merge の4段、MCP サーバー、ローカルアプリ(`app_server.py` / `app_ui.html`)、GPU 確認(`gpucheck.py`)、Colab ランタイム台帳(`runtimes.py`) |
| `stage1_motion/` `step0_ref/` `step1_models/` `step3_merge/` `step4_fx/` `step5_upscale/` `step6_finish/` `stage4_hero/` | Blender 用スクリプト(軌道、参考解析、艦モデル、合成、エフェクト、拡大、仕上げ) |
| `examples/fleet_bench/` | 艦隊戦ベンチ。**`scene_table.json` が唯一の元データ**(場面表)。`reference/storyboard.json` は参考のカット書き起こし |
| `assets/ships/` `assets/turret/` | 艦と砲塔のアセット仕様(SPEC)と .blend |
| `plugin/` | エージェント用プラグイン(下の 4 を参照) |
| `docs/` | `HARNESS.md`(使い方)、`DESIGN.ja.md`(設計)、`PRODUCTION_PLAN.ja.md`(制作計画とゲート)、`APP.ja.md`(ローカルアプリ)、`WASTE_LOG.md`(無駄の記録)、`progress/`(途中経過の絵) |
| `wip/` | 各担当の作業スナップショット(スクリプト・仕様・.blend)。まだ本体に統合していないもの |
| `tests/` | pytest。2026-12-20 時点で 132 件通過 |

## 2. 起動手順

```powershell
pip install -e .                      # sfcp-harness コマンドが入る
python -m pytest -q                   # 約3分
python -m harness app                 # 1画面のローカルアプリ(キー入力、許可、Colab、実行)
python -m harness plan runs/demo --prompt @examples/harness_demo/prompt.txt
python -m harness decompose runs/demo
python -m harness run runs/demo --dry-run
python -m harness run runs/demo
python -m harness merge runs/demo
```

- Blender 5.3 を使用(`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`)。
- 設定は `sfcp.config.example.json` を `sfcp.config.json` にコピーして使う(`sfcp.config.json` は git に入れない)。
- 詳細は `docs/HARNESS.md`。

## 3. PC の作業フォルダと役割

| フォルダ | 役割 | ブランチ |
|---|---|---|
| `D:\ai_tmp\sfcp-fleet` | 本編(艦隊戦完コピ)。実行結果は `runs\fb1\`、完成動画は `runs\fb1\edit\final_audio.mp4` | `feat/fleet` |
| `D:\ai_tmp\sfcp_pr15` | ハーネスのアプリ化と実走修正 | `claude/harness-gpu-colab-fix`(PR15 と同じコミット) |
| `D:\ai_tmp\sf-clip-pipeline` | 以前のハーネス実走 | `fix/harness-e2e-run` |
| `D:\ai_tmp\sfcp-cam` | カメラ比較 | `feat/compare-pace` |
| `C:\Users\Public\cgi_recon` | git の本体(上の4つはこの worktree)。OpenClaw が読めるのはここだけ | `merge/cgi-recon` |
| `D:\ai_tmp\fleet_fable` | 一気に完成させる別ルート。`scene_table.json` と `scripts\run.py` | git 管理外 → `wip/fleet_fable/` |
| `D:\ai_tmp\turret_closeup` | 砲塔アップと艦アセット | git 管理外 → `wip/turret_closeup/` |
| `D:\ai_tmp\cut05_explosion` | 5カット目の爆発レイヤー | git 管理外 → `wip/cut05_explosion/` |
| `D:\ai_tmp\cut_bg_fleet` | 背景と護衛艦レイヤー | git 管理外 → `wip/cut_bg_fleet/` |
| `D:\ai_tmp\copy_8JKikIU1wto` | 2本目の完コピ | git 管理外 → `wip/copy_8JKikIU1wto/` |
| `D:\ai_tmp\ref_fleet` `D:\ai_tmp\ref_8JKikIU1wto` | 参考動画とそのコマ。**公開しない** | なし |
| `D:\ai_tmp\sfcp-public` | この公開用ブランチを作った作業場所 | `public/progress-2026-12-20` |

EXR 連番、流体キャッシュ(.vdb)、実行結果(`runs/`)は大きいので git には入れていません。PC の上記フォルダにあります。

## 4. plugin/ の使い方(Antigravity)

- `plugin/plugin.json` と `plugin/mcp_config.json` が Antigravity 用です。`mcp_config.json` は `sfcp-harness mcp` を MCP サーバーとして登録します(先に `pip install -e .`)。
- MCP サーバーの `open_sfcp_file` ツールが、Antigravity の `com.google.antigravity/ui` の **file エントリポイント**で拡張子 `.sfclip` / `.sfshot` を受け持ちます。`clip.json` を `名前.sfclip` として保存して開くと、絵コンテのビューアで表示されます(`harness/mcp_server.py` の `META`、`harness/viewer_app.html`)。
- 進め方は `plugin/skills/sf-clip-director/SKILL.md`。好みの確認 → 点と線のラフ → 軌道の固定(`lock_rough`) → 見た目の描画、の順です。

## 5. 途中のタスク

### (1) 本編 艦隊戦完コピ 21回目
- 場所: `D:\ai_tmp\sfcp-fleet`、ブランチ `feat/fleet`(最新コミット 654dea1)。
- 現状: 8カットの通し版 `runs\fb1\edit\final_audio.mp4`(20.6 秒、1920x1080、17:13 作成)。縮小版は `docs/progress/fleet_main_run_fb1_480p.mp4`。主役艦が画面内で小さい、爆発が簡易版のまま、という状態。未コミットだった `step3_merge/merge.py` の変更(193 行追加)はこのブランチに入れてあります。
- 次の一手: 8カットの構図を場面表に合わせる。艦モデルを (3) の新アセットに差し替える。5カット目に (4) の爆発 EXR を合成する。背景は (5) のレイヤーを下に敷く。
- 素材: `examples/fleet_bench/scene_table.json`、`runs\fb1\scenes\Sx\shotlist.json` と `poses.json`、`runs\fb1\work\Sx\render\anime.blend`。

### (2) 一気に完成(別ルート)
- 場所: `D:\ai_tmp\fleet_fable`。`scripts\run.py [カットID] [--force]` で、変わったカットだけ描き直して合成・連結。
- 現状: `out\final_v02.mp4` まで出ている(縮小版 `docs/progress/fleet_fable_final_v02_480p.mp4`)。カットは c12 / c3 / c45 / c6 / c7 / c8 の6グループ。
- 次の一手: 参考との比較(`out\compare_v02.mp4`、`out\sheet_v02.jpg`。参考のコマを含むので非公開)を見て、ずれの大きいカットから `scene_table.json` を直す。v02 以降の評価は未確認。
- 素材: `assets\BLUE.blend` `assets\YELLOW.blend`、`scene_table.json`。

### (3) 艦デザインをシルエットから作り直し
- 場所: `D:\ai_tmp\turret_closeup\asset`。仕様は `SPEC.md` と `SPEC_ships.md`。
- 現状: `yellow_ship_asset.blend` `blue_ship_asset.blend` `turret_yellow_asset.blend` あり。最新の確認画像は `ships_contact5.jpg`(17:34。`docs/progress/ships_from_silhouette_contact5.jpg`)。生成スクリプトは `build_ships.py`(17:27 更新)。
- 次の一手: 本編へ取り込む。全長 140 m で作ってあるので、ROOT の scale を 1/140 にする。材質は Cycles の写実材なのでトゥーン材は別途。砲塔は collection instance。
- 5回目の版で確定かどうかは未確認。

### (4) 爆発(5カット目)
- 場所: `D:\ai_tmp\cut05_explosion`。`README.md` に使う版が書いてあります。
- 現状: 火球 `exr_v2_alpha\`、手前の火花と破片 `exr_fg_v2_zip\` が完成。960x540、シーンリニア、プリマルチα、91 コマ。古い `exr_fg\` は使わない。
- 次の一手: 船体片と青い稲妻。試作は `src/render_hull_arcs.py`、確認画像 `try_hull1.jpg` `try_hull2.jpg`(`docs/progress/cut05_explosion_hull_debris_arcs.jpg`)。
- 素材: 流体キャッシュ `cache_v2\`、`cut05_explosion_v2.blend`、`cut05_fg_v2.blend`。

### (5) 背景・護衛艦
- 場所: `D:\ai_tmp\cut_bg_fleet`。`README.md` に取り込み仕様(置き場所、合成順、惑星の画面位置)。
- 現状: `out\<S1|S2|S4|S6|S7|S8>\bg\` と `fleet\` に全カット分。本編の新しいカメラに合わせて再生成中(確認画像 `preview\cmp_all_r20b.jpg` 17:47)。再生成が全カット終わったかは未確認。
- 次の一手: 本編のカメラが変わるたびに `scripts/build.py` → `scripts/render_all.sh` をやり直す。S1/S6/S8 を S2/S4/S7 と同じ方式(主役艦を描かない)にそろえる。
- 注意: 本編側で惑星・大気・ワールドを描かない(二重になる)。

### (6) 2本目の完コピ
- 場所: `D:\ai_tmp\copy_8JKikIU1wto`。台本は `SCRIPT.md`(257 秒、C01 から始まるカット表)、無駄の記録は `WASTE.md`。
- 現状: ラフ v5、Blender 版 v8(`blender_v8\`、`docs/progress/copy2_v8_rough_and_blender_part1..4.jpg`)。艦は独自デザインに置き換え済み。Colab での通し描画を速くしている途中(`colab_pkg\`、`scripts\colab_run.py`)。
- 次の一手: C13 / C19 / C25 の直し、Colab 通し描画の高速化。使った Colab ランタイムは終わったら必ず解放する。

### (7) ハーネス実走の修正
- 場所: `D:\ai_tmp\sfcp_pr15`(未コミットの変更あり)。
- 現状: upscale 待ちで止まる不具合と、Blender 描画が GPU を使わない不具合を修正中。未コミット分は `feat/fleet` 側の同じファイルと衝突するため、このブランチには**パッチのまま** `wip/harness_run_fixes/` に置いています(`uncommitted_on_cc0e8db.diff`、`gpucheck.py`、`test_run_fixes.py`)。
- 次の一手: `harness/executors.py` `harness/run.py` `harness/runtimes.py` `harness/video.py` `step4_fx/anime_look.py` を3方向マージで取り込む。`harness/gpucheck.py` は両方に別の版があるので `probe_job` の引数(`overrides`)をそろえる。

### (8) PR15 未マージ
- 元の作業用リポジトリ(非公開)の PR 15「ハーネスのアプリ化と、艦隊ベンチの失敗検査を main へ」(ブランチ `claude/project-thread-z4036m`)が開いたまま。この公開用ブランチには内容を統合済み。ほかに PR 10 / 12 / 13 / 14 も開いています。

## 6. 守るルール

1. 座標系は m、+Z が上、+Y が艦首。
2. 場面表 `scene_table.json` が唯一の元データ。画面位置や大きさを別の場所に書かない。
3. 描画は GPU 必須。CPU に落ちたら止めて原因を直す(`harness/gpucheck.py`)。
4. Colab は使い終わったら解放する。開始と解放を台帳(`tools/colab_ledger.py`)に残す。
5. キーをファイルに書かない。`keys.json` `grants.json` `.env` `sfcp.config.json` は git に入れない。
6. 合成した効果音(SE)は使わない。
7. 試行ごとに比較画像を作る。参考のコマが入った比較画像は公開しない(自作側だけ切り出す)。
8. 艦の形は参考を写さず、独自デザインにする。写すのは動き・カメラ・構図・タイミング。
9. 参考動画そのものと切り出したコマは、リポジトリにも公開の場にも置かない。
