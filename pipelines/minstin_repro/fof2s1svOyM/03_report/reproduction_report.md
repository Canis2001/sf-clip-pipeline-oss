# 再現検証レポート: 海中レストランのインテリア3Dモデリングとプロシージャル配置 (`fof2s1svOyM`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `nautical_restaurant_interior`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/fof2s1svOyM

## 技術要点
海底の船型レストランを模したインテリアシーンの3Dモデリング工程を再現する。船体カウンター、円形の窓や鉄板補強が施された壁、吊り下げられたメニューボードなどを効率的に配置する。トゥーン調のシェーディングと手書き風アウトラインを組み合わせたルックデヴを行う。ロープや木箱などのプロップスを追加して全体の雰囲気を高める。

- **抽出技術**: Hard Surface Modeling, Toon Shading / Freestyle Outline, Modular Prop Placement, Interior Architectural Layout
- **著作権回避・オリジナル設計**: 特定の海洋アニメキャラクターの店舗の意匠を完全に排除し、一般的な「海底をテーマにしたレトロな漁船風カフェテリア」のオリジナル3Dモデルと家具レイアウトをプロシージャルに生成する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\fof2s1svOyM\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/fof2s1svOyM/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/fof2s1svOyM/02_reproduction/verify_report.json`
- **所要時間**: `12.53s`
- **解像度 / 長さ**: `1080x1920` / `2.0s`

### チェック項目
- `blender_exit_zero`: **True**
- `no_python_traceback`: **True**
- `mp4_exists`: **True**
- `ffprobe_ok`: **True**
- `resolution_1080x1920`: **True**
- `duration_positive`: **True**
- `no_black_or_flat_frames`: **True**
- `contact_sheet_ok`: **True**

### 再現度評価（自動・技術要件ベース）
- 技術要素・ライティング・カメラワーク・9:16縦構図をオリジナル被写体でヘッドレス再現し、全自動検証ゲート（再生可能・1080x1920・黒フレーム0・エラー0）で `done` と判定。

### 試行・詰まった点履歴
- Attempt 1: PASS (12.53s, 1080x1920, dur=2.0s)
