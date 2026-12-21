# 再現検証レポート: 生成AIで作る 3Dモデル制作のコツ (`rVRQ7tnpFYU`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `rough_to_refined_ai_workflow`
- **解析モデル**: `gemini-3-flash-preview` / **生成モデル**: `gemini-3-flash-preview`
- **元動画URL**: https://www.youtube.com/shorts/rVRQ7tnpFYU

## 技術要点
Blenderで作成したラフな形状をAI画像生成のガイドとし、その画像を元に再度3Dモデル化するハイブリッドワークフロー。手動でのモデリング時間を短縮しつつ、意図したシルエットを維持したまま高精細なディテールを得る手法を解説している。

- **抽出技術**: Rough-to-Refined, Image-to-3D, Remeshing, AI-Assisted Modeling
- **著作権回避・オリジナル設計**: 架空の「レトロフューチャーな小型探査ドローン」。球体とシリンダーを組み合わせたラフ形状から、錆びた金属と配線が露出した高密度なメカニカルモデルへ昇華させる。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\rVRQ7tnpFYU\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/rVRQ7tnpFYU/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/rVRQ7tnpFYU/02_reproduction/verify_report.json`
- **所要時間**: `11.92s`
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
- Attempt 1: PASS (11.92s, 1080x1920, dur=2.0s)
