# 引き継ぎ: 艦隊戦 5カット目(S5)駆逐艦の爆発レイヤー

- 作成: Claude(爆発スレッド)、2026-12-20 19:30 JST。ユーザーの指示で作業を停止し、Antigravityへ引き継ぎ。
- 作業フォルダ: `D:\ai_tmp\cut05_explosion\`(詳細仕様は同フォルダの `README.md`)
- 本体: `D:\ai_tmp\sfcp-fleet`(feat/fleet)。**読むだけで、一度も変更していない。**
- 参考動画: `D:\ai_tmp\ref_fleet\fleet_ref_hq.mp4` の 6.625–10.417 秒 = S5 の 91 コマ(24fps)

## 1. 最新レイヤーと重ね順(これを使う)
すべて共通: 91コマ `cut05_expl_0001.exr`〜`0091.exr`、960×540、OpenEXR half、ZIP(可逆)、RGBA プリマルチ、シーンリニア(Rec.709)。ビュー変換(AgX等)は焼き込んでいない。Glareは焼き込み済み。S5のコマN = ファイル番号N。

下から上へ、すべてプリマルチ over:
1. 奥の艦・背景(本体)
2. `exr_hull_v2/`: 割れた駆逐艦の船体片。22片で、断面は赤く発光
3. `exr_v2_alpha/`: 火球(Mantaflow)。アルファは明るさから上げてある
4. `exr_fg_v3_zip/`: 手前に飛ぶ火の粉と破片
5. `exr_arc/`: 青い稲妻(7.8秒以降に明滅)
6. 手前の青い艦首(本体)

確認画像は `all_stack_v3_small.jpg`(左が参考、右が上の重ね)。

使わない旧版: `exr/`(v1)、`exr_v2/`(アルファ≈0。ストレートα扱いだと火球が消える)、`exr_fg/`(火球の光が混ざっている)、`exr_fg_v2_zip`、`exr_hull`。

## 2. 作り方(再現手順)
- カメラ: `sfcp-fleet/runs/fb1/scenes/S5/shotlist.json` の shots[0].camera.frames(pos/look_at/lens、センサー36mm)
- 爆発の中心: `poses.json` の `yellow` の位置を毎コマ追従
- 焼き込み: `src/bake_sim.py -- cache_v2 --res 192 --frames 96 --burn 0.28 --core_end 26 --fuel 3.2`。PCで約17分、キャッシュは710MB
- 火球: `src/render_cut05.py -- --cache <cache_v2> --layers --frames all --samples 64 --out exr_v3`
- 手前: 上と同じコマンドに `--fg` を付ける
- 船体片: `src/render_hull_arcs.py -- --hull --frames all --out exr_hull_v3`
- 稲妻: `src/render_hull_arcs.py -- --arcs ...`
- アルファ上げ・ZIP化: `src/alpha_boost.py -- <in> <out> [lo span]`(`0 1e9` を渡すとアルファは変えずZIP化だけ)
- 比較画像: `src/preview_stack.py -- out.png 2,30,60,90 <下のレイヤー> ... <上のレイヤー>`(左に参考の同じ秒を並べる)
- パスは環境変数 `CUT05_ROOT`、`CUT05_RUN`、`CUT05_SHIP` で差し替えられる(Colab用)

## 3. 準備済みで未描画の設定(v3、スクリプトの既定値に入れ済み)
目的は残っている差を詰めること。6.7〜7.2秒の火球の縁が白くくっきりしすぎる点(参考は赤くにじむ)と、破片の量。
- 火球内部の点光源を3%に(`--lk 0.03`)。縁が白かった主因は、この光が煙を照らしすぎていたことだった。
- 縁ほど赤く: 熱×clamp(密度×1.2) で色と発光を決める(`--edgek 1.2`)
- Glare: 閾値1、強さ1.0、サイズ0.8、赤のTint。ただし、効きは期待より弱い。赤いにじみが足りなければ本体の合成側で足す。
- 量: 火の粉2400・破片200、手前は火の粉1600・破片160、船体片55片
- 2コマ×8サンプルの確認画像: `try_edge6.jpg`(6.7/7.2秒)、`try_edge7.jpg`(+8.6/9.7秒)
- Colab用の荷物: `colab/payload.tgz`(スクリプト、S5カメラ、船のblend)と `colab/job.sh`。Blender 5.3.1を入れ、焼き込み→火球→手前→船体片→アルファ上げ→`out.tgz` まで実行する。駆動は `colab/drive.py`(sfcp-fleet の `tools/colab_cgi.sh` をセッション名 `cut05` で使い、台帳に記録、最後に stop)。

## 4. 止めた時点の状態
- ColabのGPUは、19:07〜19:28 に L4/T4 を計12回試し、すべて「Allocation refused」だった(台帳 `%USERPROFILE%\.sfcp\colab_ledger.jsonl` に cut05 として記録)。ランタイムは一度も取れていないので、解放の必要はない。再試行のジョブは停止済み。
- 共有ランタイム "cgi"(T4)は別担当の窓口。相乗りも停止もしないこと(コーディネーターの指示)。
- PCで動いている自分のBlenderは無い。

## 5. 次の一手
1. GPU(Colab共有窓口かKaggle)で `colab/job.sh` 相当を回し、`exr_v3_alpha`・`exr_fg_v4_zip`・`exr_hull_v3` を作る。PCで描かない。
2. `preview_stack.py` で参考と並べ、6.7〜7.2秒の縁の赤みと破片の量を確認する。
3. 良ければ README の「USE THESE」と重ね順を v3 に更新し、本体へ場所を連絡する。
4. 残りの課題: 赤いにじみ(halo)が弱い(合成で足すのも可)。参考では9秒以降の破片がもっと火に包まれている。
