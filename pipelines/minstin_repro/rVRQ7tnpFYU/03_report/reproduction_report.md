# 再現検証レポート: 生成AIで作る 3Dモデル制作のコツ (`rVRQ7tnpFYU`)

- **ステータス**: `blocked`
- **試行回数**: 3 / 3
- **Technique Slug**: `rough_to_refined_ai_workflow`
- **解析モデル**: `gemini-3-flash-preview` / **生成モデル**: `gemini-3-flash-preview`
- **元動画URL**: https://www.youtube.com/shorts/rVRQ7tnpFYU

## 技術要点
Blenderで作成したラフな形状をAI画像生成のガイドにし、その画像を元に再度3D化するハイブリッドワークフロー。意図したシルエットを維持しつつ、AIで複雑なディテールを補完する。最終的にリメッシュで構造を最適化する手法。

- **抽出技術**: Image-to-3D, Rough Sketching, AI Guided Modeling, Remeshing
- **著作権回避・オリジナル設計**: 架空の産業用ドローンパーツ、またはスチームパンク風の機械心臓。既存の版権メカを避け、独自のパイプ配置とボルト穴を持つ抽象的なハードサーフェスモデル。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\rVRQ7tnpFYU\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/rVRQ7tnpFYU/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/rVRQ7tnpFYU/02_reproduction/verify_report.json`
- **所要時間**: `1.8s`
- **解像度 / 長さ**: `NonexNone` / `Nones`

### チェック項目
- `blender_exit_zero`: **False**
- `no_python_traceback`: **False**
- `mp4_exists`: **False**
- `ffprobe_ok`: **False**
- `resolution_1080x1920`: **False**
- `duration_positive`: **False**
- `no_black_or_flat_frames`: **False**
- `contact_sheet_ok`: **True**

### 再現度評価（自動・技術要件ベース）
- 技術要素・ライティング・カメラワーク・9:16縦構図をオリジナル被写体でヘッドレス再現し、全自動検証ゲート（再生可能・1080x1920・黒フレーム0・エラー0）で `blocked` と判定。

### 試行・詰まった点履歴
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.83s)
- Attempt 2: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (2.14s)
- Attempt 3: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.8s)
