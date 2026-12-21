# 再現検証レポート: AI生成3Dモデルを活用したBlender3Dワークフロー (`YDQCNDt8JKs`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `ai_kitbash_procedural_behemoth`
- **解析モデル**: `gemini-3-flash-preview` / **生成モデル**: `gemini-3-flash-preview`
- **元動画URL**: https://www.youtube.com/shorts/YDQCNDt8JKs

## 技術要点
AI生成された複数の3Dパーツをレゴのように組み合わせ、巨大なメカニカルクリーチャーを構築するワークフロー。背景アセットの制作をAIで効率化し、その分をケーブルの物理シミュレーションや群集アニメーション、布の質感といった高度な演出に注力する手法を解説している。最終的に映像からステム分けされたサウンドを生成し、音響と視覚を同期させる仕上げが特徴。

- **抽出技術**: AI Kitbashing, Cable Simulation, Boids Particle System, Procedural Texturing, Audio-Visual Sync
- **著作権回避・オリジナル設計**: 古代の廃棄物と植物が融合した『バイオ・ジャンク・ゴーレム』の制作。AI生成パーツの代わりに、local_procedural_meshで生成した抽象的なメカニカル形状を複数配置し、それらを親和性のあるツタ（Curve/Geometry Nodes）で連結。カラスの代わりに幾何学的なドローン群を配置し、旗の代わりにボロボロの遮光ネットを物理演算でシミュレートする。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_blender_cloth, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\YDQCNDt8JKs\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/YDQCNDt8JKs/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/YDQCNDt8JKs/02_reproduction/verify_report.json`
- **所要時間**: `10.84s`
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
- Attempt 1: PASS (10.84s, 1080x1920, dur=2.0s)
