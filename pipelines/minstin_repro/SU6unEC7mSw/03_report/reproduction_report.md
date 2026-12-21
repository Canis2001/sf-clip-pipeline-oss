# 再現検証レポート: BlenderとAIでアイデアを映像化する方法 #tripo3D #comfyui (`SU6unEC7mSw`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `ai_assisted_proxy_workflow`
- **解析モデル**: `gemini-3-flash-preview` / **生成モデル**: `gemini-3-flash-preview`
- **元動画URL**: https://www.youtube.com/shorts/SU6unEC7mSw

## 技術要点
3Dモデルをプロキシとして使用し、AIでディテールを補完するハイブリッドワークフロー。Blenderで低負荷なアニメーションとカラーマスクを作成し、AIで一貫性のある高品質な映像へ変換します。レンダリング時間を大幅に短縮しつつ、構図と動きを完全に制御する手法です。

- **抽出技術**: Proxy Animation, Color Masking, AI Video Synthesis, Workbench Rendering
- **著作権回避・オリジナル設計**: 砂漠を走るオリジナルのスチームパンク風ロボットと、その背に乗る探検家。特定の版権を避け、汎用的な歯車や革の質感を強調したデザイン。背景は3色のカラーマスク（空、地面、遠景）で構成。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\SU6unEC7mSw\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/SU6unEC7mSw/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/SU6unEC7mSw/02_reproduction/verify_report.json`
- **所要時間**: `10.01s`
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
- Attempt 1: PASS (10.01s, 1080x1920, dur=2.0s)
