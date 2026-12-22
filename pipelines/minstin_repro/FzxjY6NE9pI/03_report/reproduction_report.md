# 再現検証レポート: 昔の日本映画が緑に見える理由 (`FzxjY6NE9pI`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `fluorescent_green_film_look`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/FzxjY6NE9pI

## 技術要点
蛍光灯特有のスペクトル（水銀の緑色のピーク）が古いフィルムや感光に与える影響を、Blenderのコンポジターと色温度調整ノードで再現する技術解説動画です。室内の暖色系照明から冷たい蛍光灯の緑がかる環境へのスイッチングや、フィルムグレインを組み合わせたルックデヴ手法が特徴です。多様なライティング環境による色味の変化を比較するマルチアングル演出を含みます。

- **抽出技術**: 蛍光灯の緑色スペクトル再現, カラーコンポジットと色温度シフト, レトロインテリアのモデリングと配置, フィルムグレイン・露出エフェクト, マルチアングル・比較グリッド演出
- **著作権回避・オリジナル設計**: 著作権フリーのオリジナルデザインによる「和風テイストのローポリ室内セット（丸形ローテーブル、座布団、天井照明、チェスト）」を構築し、照明の色温度切替による「緑かぶり現象」の技術的検証を行います。既存のキャラクターやIPは一切使用せず、純粋な物理・光学表現の解説シーンとして構成します。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\FzxjY6NE9pI\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/FzxjY6NE9pI/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/FzxjY6NE9pI/02_reproduction/verify_report.json`
- **所要時間**: `13.78s`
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
- Attempt 1: PASS (13.78s, 1080x1920, dur=2.0s)
