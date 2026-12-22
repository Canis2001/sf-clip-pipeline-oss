# 再現検証レポート: 昔のゲームが昼でも怖かった理由 (`mRgLfTJDco8`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `liminal_pool_uncanny_architecture`
- **解析モデル**: `gemini-4-hydrogen` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/mRgLfTJDco8

## 技術要点
「不気味の谷」とリミナルスペース（人のいない昼間の公共施設・プール・廊下など）の不気味さを、レトロゲーム風のローポリ・タイル張り建築と青空・硬質な昼光ライティングで表現した3DCG解説ショート動画。タイル壁の反復や経年劣化（汚れ・水垢）、階段や扉の不自然な配置による「構造のずれ」を、プロシージャルな配列と汚れシェーダーで再現している。さらに、水面反射や蛍光灯の整列配置によって、明るいのにどこか不穏な空間演出を実現している。

- **抽出技術**: リミナルスペース空間設計, プロシージャルタイル・汚れシェーダー, 配列(Array)による反復構造, 硬質な昼光(Sun)と青空ワールド, レトロゲーム風ローポリ建築
- **著作権回避・オリジナル設計**: 特定のゲームや実在施設を模倣せず、完全オリジナルの「昼間の無人プールと歪んだ階段・扉がある中庭」をBlenderで構築する。クリーム色と青緑色のタイル張り壁、水垢のついたコンクリート、意味もなく高い位置にある扉と不自然な階段、そして青空を映す静かなプール水面を配置し、動画の核心である『明るいのに不気味な空間の谷』を再現する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\mRgLfTJDco8\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/mRgLfTJDco8/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/mRgLfTJDco8/02_reproduction/verify_report.json`
- **所要時間**: `10.71s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (2.08s)
- Attempt 2: PASS (10.71s, 1080x1920, dur=2.0s)
