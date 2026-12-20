# Antigravity への引き継ぎ (2026-12-20 19:45 JST 更新)

SF クリップ制作(艦隊戦の完コピ・ベンチ)の作業を Antigravity に渡すためのまとめです。
**描画・見張り・Colab はすべて停止・解放済み**です(各担当のメモで確認)。

各担当が止める直前に書いた詳しいメモは `docs/handoff/` にあります(PC では `D:\ai_tmp\HANDOFF\`)。
`main.md`(本編)、`fable.md`(別ルート)、`explosion.md`(爆発)、`ships.md`(艦)、`copy8j.md`(2本目)、`harness.md`(ハーネス)、`background.md`(背景と護衛艦。担当メモが間に合わなかったので取り込み仕様の README の写し)。
下の 5 章は 18:00 時点の記述で、**食い違う場合は `docs/handoff/` のメモが新しい**です。

## 0. 残課題の一覧(最優先は 1)

| # | 課題 | 担当ファイル | メモ(`docs/handoff/`、PC は `D:\ai_tmp\HANDOFF\`) |
|---|---|---|---|
| 1 | **艦の向き・位置が不安定。** 座標系と配置の予定表をハーネスで先に決めていなかった。場面表が本編と Fable 版で別々にあり、艦1隻分しか決めていない。やること: 場面表を1枚に統合する。全艦の艦首ベクトルと位置、惑星の縁、カメラを先に固定する。描画前に全カットを自動検査し、外れたら描かない | `examples/fleet_bench/scene_table.json`、`wip/fleet_fable/scene_table.json`(`keys=[t,u,v,size_w,bow_x,bow_y,bow_z,roll]`)、`harness/scene_table.py`、`harness/features.py`、PC の `runs\fb1\features.json` | `main.md`、`fable.md` |
| 2 | 本編カット 1・2・8 の構図が参考と合っていない(惑星前の艦列、頭上の巨大な艦底、艦の大きさと数) | `examples/fleet_bench/scene_table.json`、`examples/fleet_bench/reference/storyboard.json`、PC の `D:\ai_tmp\sfcp-fleet\runs\fb1\` | `main.md` |
| 3 | 艦の見た目(表面が平ら、Spaceship Generator 未導入、新しい艦が本編に反映しきれていない) | `wip/turret_closeup/`(`asset/SPEC_ships.md`、.blend、`build_ships.py`)、`step3_merge/merge.py`。`build_ships2.py` `gn_greebles.py` `hero_render2.py` は PC の `D:\ai_tmp\turret_closeup\` のみ | `ships.md` |
| 4 | 爆発 v3(火球の縁のにじみ、破片の量)。設定済みで未描画 | `wip/cut05_explosion/`(`README.md`、`src/`)、PC の `D:\ai_tmp\cut05_explosion\colab\` | `explosion.md` |
| 5 | Fable 版(カット 8 の星雲、旗艦の向き、赤い照り返し、無音、本番解像度が未描画) | `wip/fleet_fable/`(`scene_table.json`、`scripts/`) | `fable.md` |
| 6 | 2本目(mp4 に未結合、C19 の 145 秒、C25 の帯の向き) | `wip/copy_8JKikIU1wto/`(`SCRIPT.md`、`scripts/design.py`)、PC の `D:\ai_tmp\copy_8JKikIU1wto\frames_full\` | `copy8j.md` |
| 7 | 背景カット 1・6・8 が最新のカメラで未再生成 | `wip/cut_bg_fleet/`(`README.md`、`scripts/build.py`、`scripts/render_all.sh`) | `background.md`(担当メモ未着。README の写し) |
| 8 | ハーネス(Colab への転送が終わらない、共有ランタイムと Kaggle は作りかけ、分担・受け渡し・再開・PC と Colab の振り分けの自動化が未完成、AI 拡大は PC のみ) | `harness/`(`run.py`、`executors.py`、`runtimes.py`)、`tools/colab_cgi.sh`、`wip/harness_run_fixes/`。最新は非公開側のブランチ `claude/harness-gpu-colab-fix`(5d65700)で、ここには未収録 | `harness.md` |
| 9 | 公開リポジトリ。.blend 4 個は送信済み。元の非公開リポジトリ側のまとめブランチと PR が未作成。`feat/fleet` の 17:00 以降の変更と、ハーネスの最新 4 コミットが未収録 | `docs/PUBLISH_MANIFEST.md` | なし |

## 0.1 課題の詳細(担当ごと)

本編(23回目、全8カット完成。`docs/handoff/main.md`):
- 1カット目: 惑星の前に艦が並ぶ構図になっていない。艦隊が小さい。
- 2カット目: 参考は巨大な艦底が惑星を覆う。こちらは青い艦の艦尾だけ。
- 3カット目: 砲塔の大写しで、参考のビーム戦闘の構図とは別物。
- 8カット目: 艦が小さく数も足りない。yellow2/3 が左右に離れすぎ(`spacing`)。
- 艦のディテールと質感が参考より劣る。
- 惑星の描画位置が場面表の計算位置とずれる。背景層(`bg_layers`)に任せるのが正しいが、取り込みは S1 の試験のみ。S6/S8 の実合成と、ゲートが RGBA を読めるかは未確認。
- features.json を直しただけでは描画に効かない(`features.write` → `decompose` が必要)。古い comp が再利用される。
- 揺れの検査 SHAKE_PX を 2 から 4 に緩めてある。
- `feat/fleet` に未コミットの変更がある(背景層の取り込みなど)。この公開リポジトリには 17:00 時点までしか入っていない。

別ルート fleet_fable(7回目 v07。`docs/handoff/fable.md`):
- 本番解像度(1920x816)の描画が未実施。Colab で EEVEE が動くかも未確認。
- 効果音なし(無音)。
- c8 の星雲の形、c12 の旗艦の向きと迫力、c7 の艦の細さと赤い照り返し、c45 の被弾前の暗さと爆発中心の位置、黄の艦の質感。

爆発(`docs/handoff/explosion.md`):
- 重ね順は 船体片 `exr_hull_v2` → 火球 `exr_v2_alpha` → 手前 `exr_fg_v3_zip` → 稲妻 `exr_arc`。
- 6.7〜7.2 秒の火球の縁が白くくっきりしすぎる(参考は赤くにじむ)。破片の量が足りない。9 秒以降の破片が火に包まれていない。
- 直しの設定 v3 は準備済みで未描画(GPU が取れなかった)。

艦(`docs/handoff/ships.md`):
- 黄=案B、青=案C で組み直したが、「格好いい」という確認はまだ取れていない。
- 質感が平ら。段差・発光ライン・艦橋の窓列が足りない。青 C は側面が細すぎる。
- 本編への取り込み(トゥーン材への置換)は本編側で一部のみ。砲塔を載せた実カットは未作成。
- Spaceship Generator は未導入(ダウンロードに発注者の許可が必要)。

2本目(`docs/handoff/copy8j.md`):
- 全 6168 コマ描画済み(640x360)。**動画への結合が未実施**。
- PC の EEVEE と Colab の Cycles が混在。質感差は未確認。
- C19 の 145 秒前後で母艦が画面外。C25 の 205 秒で桃色の帯の向きが逆に見える。
- 参考動画の本体は未取得(静止画シートのみ)。

ハーネス(`docs/handoff/harness.md`):
- ブランチ `claude/harness-gpu-colab-fix`(最新 5d65700)。未マージで PR なし。**この公開リポジトリには未収録**(`wip/harness_run_fixes/` はそれより前の未コミット分のパッチ)。
- PC の重い処理の同時本数の上限(`harness/slots.py`)が run.py に未組み込み。
- upscale の自動切替(Colab → PC GPU)が未着手。
- Colab への転送が極端に遅い(5.8MB が 9 分以上進まない)。Drive 経由か、Colab 側で clone する形が次の候補。
- Colab の新規割り当てが全担当で断られていた。Kaggle は PC にキーも CLI もない。
- 爆発カットが白い塊のまま、テロップと小型機が小さい、自動カット分割のしきい値、惑星が `with` なしでは出ない。

背景と護衛艦(`docs/handoff/background.md`):
- 本編のカメラが変わるたびに作り直しが必要。S6/S8 は主役艦が小さい(本編側の課題)。
- 担当の最終メモは未着。再生成がどこまで終わったかは未確認。

公開作業の残り:
- 元の非公開リポジトリ側のまとめブランチと PR は未作成(回線の上りが遅く送信が切れたため)。内容はこの公開リポジトリと同じ。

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
- 現状: 8カットの通し版 `runs\fb1\edit\final_audio.mp4`(20.6 秒、1920x1080、17:13 作成)。縮小版は `docs/progress/fleet_main_run_fb1_360p.mp4`。主役艦が画面内で小さい、爆発が簡易版のまま、という状態。未コミットだった `step3_merge/merge.py` の変更(193 行追加)はこのブランチに入れてあります。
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
2. 場面表が唯一の元データ。画面位置や大きさを別の場所に書かない。
3. キーをファイルにもログにも書かない。`keys.json` `grants.json` `.env` `sfcp.config.json` は git に入れない。
4. Colab は使ったら必ず解放し、開始と解放を台帳(`tools/colab_ledger.py`、PC では `%USERPROFILE%\.sfcp\colab_ledger.jsonl`)に残す。ほかの担当のランタイムに相乗りしない、止めない。
5. 重い処理(本番解像度の描画、流体の焼き込み、AI 拡大)は Colab などの GPU へ。PC で動かす重い処理は同時に1本。
6. 描画は GPU 必須。CPU に落ちたら止めて原因を直す(`harness/gpucheck.py`)。
7. 音は合成音ではなく実録素材を使う。
8. 試行ごとに参考との比較画像を出す。参考のコマが入った比較画像は公開しない(自作側だけ切り出す)。
9. 艦の形は参考を写さず独自デザインにする。写すのは動き・カメラ・構図・タイミング。
10. 参考動画そのものと切り出したコマは、リポジトリにも公開の場にも置かない。個人情報(名前、メール、ユーザー名入りのパス)を公開リポジトリに入れない。
11. PC の処理は窓を出さず、共通ランナー経由で起動する。
