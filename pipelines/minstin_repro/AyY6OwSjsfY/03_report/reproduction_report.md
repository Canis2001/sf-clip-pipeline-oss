# 再現検証レポート: 昔のトンネルがオレンジ色だった理由 (`AyY6OwSjsfY`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `sodium_lamp_tunnel_physics`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/AyY6OwSjsfY

## 技術要点
低圧ナトリウムランプの単色光特性と、それが人間の色覚およびデジタルレンダリングにおける色彩計算に与える影響を解説する技術アニメーション。Blenderの単色光源とコンポジターでのRGBマスク処理を組み合わせ、物理的な光の波長欠如による色彩消失現象を再現している。アーチ状のトンネル構造とローポリゴン車両モデルを用い、視覚的な分かりやすさを重視した演出構成となっている。

- **抽出技術**: Monochromatic Lighting, RGB Channel Masking, Tunnel Array Procedural Modeling, Split Screen Comparison, Volumetric Dust Simulation
- **著作権回避・オリジナル設計**: 実在の特定の高速道路トンネルや車種の形状は一切使用せず、完全に架空のローポリゴン製「アーチ型地下通路（グリッドタイル壁面）」と、形状を抽象化した「オリジナルブロック車両」を採用する。ナトリウムランプの物理特性による色の消失と、白色光による復元の科学的解説にフォーカスした技術デモシーンとして構築する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\AyY6OwSjsfY\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/AyY6OwSjsfY/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/AyY6OwSjsfY/02_reproduction/verify_report.json`
- **所要時間**: `16.86s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.91s)
- Attempt 2: PASS (16.86s, 1080x1920, dur=2.0s)
