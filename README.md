# SF Clip Pipeline (cgi_recon) — 初期版

## 原則（いちばん大事）
**アセットを使い回し、レイヤー処理・座標移動・回転・カメラ位置の変更で映像を作る。**
毎コマをAIで生成する従来のAI動画とは逆に、AI生成は「一度作れば全コマで使える素材」だけに使う。
- 艦・惑星・背景・爆発素材は一度だけ作る（Blenderの自動生成、Nano Bananaの静止画）。
- 動きはすべて座標・回転・カメラのキーフレーム（shotlist.json）で作る。カット追加や撮り直しはAI生成ゼロ。
- 背景・艦・エフェクトは独立レイヤーで、重ね方と配置だけを変える。
- 毎コマAIを使うのは「AIアップスケール」だけ（ローカル/Colab GPU、トークン不要）。
- Google Flow の動画生成は「人物」と「特に見せたい数秒」だけ。艦の立ち絵・背景・最初と最後のコマ（差分）を参照として添えて生成し、CGカットと同じ艦・背景につなげる。
- 綺麗な背景・細部は Nano Banana の画像、艦や部品など形のある物は決定論的生成（スクリプト＋シード固定）で作り、`assets/registry.json`（アセット台帳）に登録。シーンごとに必要な物だけ呼んで Blender でマージする。
これで生成トークンとコストを抑え、同じ艦・同じ世界観を全カットで一貫させる。

## 全体の流れ（一本化、2026-12-17）
**prompt → Gemini 4 で緻密に設計 → OpenClaw 監督が場面ごとに設計・最適化 → アセット用意 → Colab 複数台でカットごとにレンダ → AIアップスケール → 結合**

1. **prompt**: 人が「何が起きる映像か」を書く。
2. **艦の設計（Gemini 4, AI Studio Web）**: 寸法・全部位・三面図が成り立つレベルの仕様書を JSON で出させる（`design/specs/<ship>.json`、形式は `step1_models/SHIP_SPEC.md`）。デザインは独自のもの。
3. **組み立て**: `step1_models/build_from_spec.py` が仕様書から Blender で艦を作る（決定論的。同じ仕様書なら同じ艦）。
4. **監督（OpenClaw）**: ショットリストを書き、**場面ごとに最適化計画（scene_plan）を自分で考える**。
   - どのアセットを使い回すか、どの状態に差し替えるか（例: 無傷→破損→残骸を被弾の閃光で切り替え）、毎回の物理計算を避けられる所はどこか。
   - 足りないアセットは、作る（決定論的生成 / Nano Banana / Flow）と台帳に書き、用意してからレンダへ回す。
5. **状態別アセット**: 艦は `intact / damaged / wreck` の3状態をモデルとして持ち、`effects.py` が被弾フレームで差し替える。他のシーンでもそのまま使い回す。
6. **並列レンダ**: カットごとに別の Colab セッションでレンダ（`tools/colab_parallel.sh`）。アニメ調（EEVEE）はPCの方が速いので、PCで描いてColabは拡大だけにする選択もある。
7. **AIアップスケール**: Real-ESRGAN（Colab GPU）。
8. **結合・仕上げ**: カットをつなぎ、FilmCraft で色・音・Flow 差し込み・書き出し。

## 工程
| # | 工程 | スクリプト | 実行場所 |
|---|---|---|---|
| 1 | 素材: 艦モデル＋立ち絵、Nano Banana で背景パノラマ・惑星・爆発素材 | step1_models/build_models.py | PC（数秒） / AI Studio Web |
| 2 | 動き: OpenClaw 監督がショットリストを書き、灰色表示で構図確認 | stage1_motion/scene_from_shotlist.py | PC |
| 3 | マージ: モデルを動きに載せ、惑星・宇宙・ライトを本番化 | step3_merge/merge.py | Colab GPU |
| 4 | エフェクト: 損傷・煙・火花・ビーム・火球・手ぶれ・Glare | step4_fx/effects.py | Colab GPU |
| 5 | AIアップスケール（Real-ESRGAN, spandrel） | step5_upscale/upscale.py | Colab GPU |
| 6 | 編集・仕上げ: FilmCraft（無料・OSS）で並べ替え、色、Flow 差し込み、書き出し | — | PC |

入口: `pipeline.ps1 models|blocking|merge|fx|colab|open|track|selftest`、Colab 操作は `tools/colab_cgi.sh new|send|start|status|get|stop`。
詳細は MANUAL.md。艦のデザインは独自のもので、特定作品の艦は使わない。

---

## 付録: 参考動画から動きを取る試作（track）

参考動画の動いている物体にタグ（宇宙船1, 宇宙船2, 惑星1…）を付けて追跡し、カメラも含めて
絶対座標（1フレーム目のカメラ位置が原点）に転写、Blenderに仮形状（宇宙船＝円錐、惑星＝球）で再現して
元動画と動きが一致するかを判定する。一致したら本番レンダリング（Colab）とAI仕上げへ進む。

## 手順（OpenClaw もこのまま実行できる）
1. `track.py` … タグごとに追跡（CSRT＋色で輪郭に吸着）、背景の星からカメラ回転を推定
2. `lift3d.py` … 見かけの大きさから奥行きを出し、3D絶対座標に変換
3. `build_blender.py` … 仮形状とカメラをキーフレーム化、プレビュー描画、`proxy_scene.blend` 保存
4. `compare.py` … 元動画の追跡結果と再現シーンの投影を比較、`check/report.json` と並べた動画 `check/compare.mp4`

## 実行
合成テスト（正解付き）:
    powershell -ExecutionPolicy Bypass -File run_all.ps1 -Synth -Out runs\synth
自分のクリップ:
    powershell -ExecutionPolicy Bypass -File run_all.ps1 -Src C:\Users\Public\cgi_recon\clips\clip.mp4 -Tags C:\Users\Public\cgi_recon\clips\tags.json -Out runs\clip1

`tags.json`（1フレーム目で物体を囲う箱 = x, y, 幅, 高さ ピクセル。size は実寸の目安。分からなければ相対値でよい）:
    [{"name": "宇宙船1", "shape": "ship",   "size": 4,  "box": [100, 190, 40, 25]},
     {"name": "惑星1",   "shape": "planet", "size": 60, "box": [360, 110, 100, 100]}]

## 一致の基準
中心のずれ平均 < 画面幅の2%、大きさのずれ平均 < 20%。正解（gt.json）がある合成テストでは、
さらに正解との中心ずれ < 画面幅の2% と 3D位置の相対誤差 < 15% を要求。

## 制約（試作段階）
- カメラは「回転のみ」を推定（平行移動は単眼の星空からは出ない）。
- 奥行きは見かけの大きさから出すので、物体の向きが大きく変わると誤差が増える。
- 暗い宇宙背景・物体ごとに色が違う映像を想定。実写や複雑な背景では追跡を強化する必要がある。
- OpenClaw は別ユーザー(z4-u9)で動くため、Python は Blender 同梱版＋`pylib` を使う。
