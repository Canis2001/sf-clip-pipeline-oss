# 本編（艦隊戦の完コピ）引き継ぎ  2026-12-20 19:35 時点

担当: 本編スレッド（Claude）→ Antigravity。参考: Star Wreck 1:09:09–1:09:30（`D:\ai_tmp\ref_fleet\fleet_ref_hq.mp4`、8カット、約20.6秒）。

## 状態
- 描画・見張り・タスクスケジューラは**すべて停止済み**（`sfcp_watchdog_ensure` は削除）。Colab は本編では使っていない（解放不要）。
- 最新の回は **23回目**（全8カット完成）。
  - 動画（音つき）: `D:\ai_tmp\sfcp-fleet\runs\fb1\edit\final_audio.mp4`
  - 各カットの合成: `D:\ai_tmp\sfcp-fleet\runs\fb1\work\S1..S8\comp\comp.mp4`
  - 参考との比較画像の例: `(作業PCの一時フォルダ)\r23_sheet.jpg`（上が参考、下が私たち）
- コード: https://github.com/Canis2001/sf-clip-pipeline （private）、worktree `D:\ai_tmp\sfcp-fleet`、branch `feat/fleet`、最終コミット e9364fa 以降の未コミット変更あり（背景層の取り込み、`tools/bg_layers_to_png.py` など。下記）。

## 場面表とカメラの元データ（これだけが正）
1. `D:\ai_tmp\sfcp-fleet\examples\fleet_bench\scene_table.json` … 参考が画面に何を映すか（カットごとの主役艦・惑星の位置 x,y と長さ。画面幅比）。
2. `D:\ai_tmp\sfcp-fleet\runs\fb1\features.json` … 各カットのカメラ（`offset`, `lens`（固定）, `look_shift`（向き補正）, `with`, `smooth_s`, `planet_screen`, `no_planet`, `bg_layers`）。
3. 流れ: features.json → `harness.features.write()` が clip.json を作る → `python -m harness decompose runs\fb1` → `--phase rough` → render → comp → `runs\fb1\edit_only.py`。
4. 自動補正（描画なし、数十秒）: `python -m harness.scene_table fit runs\fb1 --apply`（レンズ、aim、複数点）→ `decompose` → `python -m harness run runs\fb1 --phase rough` を3〜4回。結果は `runs\fb1\scene_table_fit.json`、所要時間は `runs\fb1\timings.jsonl`。
- 重要: features.json を直しただけでは描画に効かない。必ず `features.write` → `decompose` を通す（今日これで何時間も無駄にした）。
- 描画のやり直しは、`runs\fb1\work\S#\render\frames` と `comp\comp.mp4` を消してから。古い comp が再利用される。

## 描画の回し方
- `runs\fb1\supervise.ps1`（rough→render→comp→edit を最大4回）。見張りは `python -m harness.watchdog runs\fb1 --stall 1200`（毎秒、窓なし、停止判定は20分）。
- PC は他スレッドの Blender と GPU を取り合って遅い（1カット数分）。Colab は現在新規割り当てを断られている状態。

## 取り込み済みの他担当の成果
- 5カット目の爆発（`D:\ai_tmp\cut05_explosion\`）: exr_hull_v2 / exr_v2_alpha / exr_fg_v3_zip / exr_arc を `%TEMP%\s5stack3.py`（Blender）で `assets\fx\scene_layers\S5`（RGB）と `S5a`（alpha）に変換、`harness/merge.py` が「bg×(1−a)+rgb」で合成。
- 艦モデル（`D:\ai_tmp\turret_closeup\asset\yellow_ship_asset.blend` / `blue_ship_asset.blend`）: `step3_merge/merge.py` に組み込み済み（`assets/ships/`）。`--no-ship-asset` で旧艦。
- 砲塔: 3カット目で旋回・反動（`assets/turret`）。
- 背景・護衛艦（`D:\ai_tmp\cut_bg_fleet\out\S1,S6,S8`）: **取り込みは試験段階**。サブエージェントが `bg_layers` オプトインを実装（`step4_fx/anime_look.py`, `config/render_presets.json`, `harness/features.py`, `harness/decompose.py`, `harness/merge.py`, `tools/bg_layers_to_png.py`）。S1 のスクラッチでのみ確認。有効化は features.json の cut 1/6/8 に `"bg_layers": true` → decompose。S6/S8 の実合成、ゲートが RGBA を読めるか、は未確認。

## 残りの課題（劣る点）
1. 1カット目: 惑星の前に艦が並ぶ構図になっていない（艦隊が小さい）。
2. 2カット目: 参考は巨大な艦底が惑星の上を覆う。こちらは青い艦の艦尾だけ。
3. 8カット目: 艦が小さく数も足りない（参考は手前に大型艦2隻＋楔形1隻）。場面表で yellow2/3 が左右に離れすぎ（編隊の間隔 `spacing` を詰める必要）。
4. 3カット目: 砲塔の大写し（ユーザー要望の最低ライン）。参考のビーム戦闘の構図とは別。
5. 艦のディテール・質感が参考より劣る。
6. 惑星は描画側の位置が、場面表の計算位置とずれる（`world: planet1 same size on screen, 12x less parallax` の補正のため）。背景層に任せるのが正しい（上記 bg_layers）。
7. 描画ゲート: `qa.py` の SHAKE_PX を 2→4 に緩めた（記録は docs/WASTE_LOG.md）。

## 次の一手
1. features.json の cut 1/6/8 に `bg_layers: true` を入れ、背景担当の最新素材（17:05〜17:09 版のカメラ基準）で decompose→描画。カメラを変えたら背景担当に再生成を依頼。
2. 場面表を複数点（惑星の縁と艦2〜3隻）で 1、2、8 カットを合わせる。
3. 8カットの編隊間隔と艦の数を増やす。
4. 描画はColab/Kaggleへ（区間ごとに描いて回収）。

## 注意
- 他AI（codex/antigravity）のフォルダは読むのみ。キーはファイルに書かない。公開リポジトリ（Canis2001/sf-clip-pipeline-oss）に個人情報を入れない。

## 追記 2026-12-20: ユーザーが参考に指定した動画
https://www.youtube.com/watch?v=TRaN4lIrpqk （サコッシュ伊藤3D「ジオメトリノードで日本の山道ジェネレータ」、10:39）
章立て: 導入0:00 / 制作前にやること0:24 / リファレンスの分解1:01 / ガードレール1:41 / 道路3:09 / 地形4:29 / 電柱6:34 / マテリアルと照明8:14 / 仕上げ9:53
使いどころ: 「参照を部品に分解 → 部品ごとにパラメータ化したジオメトリノード生成器 → 配置は座標/カーブで制御 → 最後に材質と照明」の手順を、艦(船体・砲塔・エンジン・窓)の生成に当てる。1つずつ手で置かず、サイズ・本数・間隔をパラメータにして場面表の値で配置する。
