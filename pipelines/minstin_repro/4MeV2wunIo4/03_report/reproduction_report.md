# 再現検証レポート: Like Jennieのダンスを3Dで作って見ました。 (`4MeV2wunIo4`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `ai_mocap_dance_pipeline`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/4MeV2wunIo4

## 技術要点
外部ツールによる顔の3Dスキャン（FaceBuilder）と動画からのモーションキャプチャを組み合わせ、キャラクターアニメーションを構築するワークフローです。CC4や外部シミュレーションソフトを活用し、ダンスモーションと衣装のクロスシミュレーションを統合しています。Blender 5.3のヘッドレス環境では、ローカルアダプタを用いて一連のパイプラインおよびクロス・メッシュ処理を完走させます。

- **抽出技術**: FaceBuilder Workflow, Video Mocap Integration, Character Rigging, Cloth Simulation, Procedural Lookdev
- **著作権回避・オリジナル設計**: 実在のアーティストやキャラクターの意匠を一切排除し、完全にオリジナルのサイバーパンク風アバター（幾何学模様のヘルメット着用、汎用ユニフォーム）とモジュール式ロボットベースメッシュを使用してダンスとクロスシミュレーションのワークフローを再現する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_blender_cloth, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\4MeV2wunIo4\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/4MeV2wunIo4/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/4MeV2wunIo4/02_reproduction/verify_report.json`
- **所要時間**: `10.41s`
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
- Attempt 1: PASS (10.41s, 1080x1920, dur=2.0s)
