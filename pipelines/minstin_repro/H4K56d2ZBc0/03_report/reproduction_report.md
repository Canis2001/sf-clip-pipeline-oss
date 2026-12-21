# 再現検証レポート: Blender3Dで実際の街のタイルを再現する方法 -1 (`H4K56d2ZBc0`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `ortho_tiling_texture_extraction`
- **解析モデル**: `gemini-3-flash-preview` / **生成モデル**: `gemini-3-flash-preview`
- **元動画URL**: https://www.youtube.com/shorts/H4K56d2ZBc0

## 技術要点
実世界の写真や衛星画像からシームレスなタイルテクスチャを抽出するワークフロー。パースのついた画像をBlenderのUVエディタで補正し、正投影カメラでレンダリングすることで再利用可能なテクスチャ素材を作成します。AIによるアップスケールとノーマルマップ生成を組み合わせることで、低解像度なソースから高品質なPBR素材を構築する手法です。

- **抽出技術**: Orthographic Projection Rendering, UV Perspective Correction, Texture Tiling Workflow, AI-Assisted PBR Map Generation
- **著作権回避・オリジナル設計**: 著作権に抵触しない架空の『サイバーパンク風幾何学舗装』を設計。Google Earthの代わりに、Blenderのノイズテクスチャをベイクした自作の『汚れたコンクリート板』をソースとし、それをUV補正・再レンダリングして、独自のタイルパターン（六角形と長方形の組み合わせ）を生成する。
- **ローカル代替アダプタ**: local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\H4K56d2ZBc0\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/H4K56d2ZBc0/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/H4K56d2ZBc0/02_reproduction/verify_report.json`
- **所要時間**: `10.34s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.8s)
- Attempt 2: PASS (10.34s, 1080x1920, dur=2.0s)
