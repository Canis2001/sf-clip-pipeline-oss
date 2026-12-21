# 再現検証レポート: 低い縁石に触れた車が、空まで跳ねる理由 (`nfqz2lseckk`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `raycast_suspension_glitch_physics`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/nfqz2lseckk

## 技術要点
オープンワールドゲーム等で一般的な「レークキャスト・サスペンション（簡易車高計測）」の仕組みと、縁石の角に接触した際のレイが急短縮することで発生する急激な跳ね上がり現象をBlenderのノードとジオメトリカルな図解で解説する技術ショートの再現。車体中央から下方に伸ばしたレイ（計測線）が縁石のエッジを跨ぐ瞬間のバネの挙動を、ワイヤーフレームとエミッシブなラインで視覚化する。ローカルプロシージャル表現により著作権リスクを完全に回避して構築。

- **抽出技術**: raycast_suspension_simulation, wireframe_blueprint_overlay, emissive_laser_line_gizmo, procedural_curb_collision
- **著作権回避・オリジナル設計**: 実在のゲームや車種の形状を一切使用せず、完全にオリジナルのローポリゴンなキュービックカー（青緑色の直方体ベースのボディ）と無機質なコンクリート製縁石ブロックを配置。内部のサスペンション構造はオリジナルデザインの幾何学的ワイヤーフレームと発光する黄色いバネ・レイのインジケーターで表現する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\nfqz2lseckk\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/nfqz2lseckk/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/nfqz2lseckk/02_reproduction/verify_report.json`
- **所要時間**: `11.25s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.67s)
- Attempt 2: PASS (11.25s, 1080x1920, dur=2.0s)
