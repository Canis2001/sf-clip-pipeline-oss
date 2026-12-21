# 再現検証レポート: 一人で東京・台東区を丸ごと3D化してみた -１ (`kbzof7tIRfU`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `procedural_city_atlas_mapping`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/kbzof7tIRfU

## 技術要点
オープンデータを利用した大量の建物ブロック生成に対し、テクスチャアトラスとPythonスクリプトによる自動割り当てシステムを組み合わせることで、リソースを節約しつつリアリティのある街並みを構築する手法です。各建物や店舗の入り口に至るまで、同一のテクスチャが重複しないように最適化されたテクスチャ選択の仕組みを実装しています。Blenderのヘッドレス環境を活用し、数千棟規模のメッシュ生成とマテリアル割り当てを効率的に自動化します。

- **抽出技術**: Procedural City Generation, Texture Atlas Mapping, Python Automation (bpy), Instance Management, Smart Material Assignment
- **著作権回避・オリジナル設計**: 実在の地名や商標、実在の建物を完全に排除し、架空の「ネオ・シトラスシティ」を舞台にした手続き型都市生成を行う。オープンデータの代わりに、グリッド状のプロシージャル配置アルゴリズムと、独自に生成した汎用店舗・アパート用のテクスチャアトラスを使用する。
- **ローカル代替アダプタ**: local_procedural_mesh

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\kbzof7tIRfU\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/kbzof7tIRfU/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/kbzof7tIRfU/02_reproduction/verify_report.json`
- **所要時間**: `12.1s`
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
- Attempt 1: FAIL checks=['no_black_or_flat_frames'] (10.74s)
- Attempt 2: PASS (12.1s, 1080x1920, dur=2.0s)
