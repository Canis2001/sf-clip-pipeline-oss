# 再現検証レポート: GTAで振り返ると、前の車が消える理由 (`D4HXCtVoO18`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `procedural_lod_occlusion_culling`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/D4HXCtVoO18

## 技術要点
初期3Dゲームにおけるメモリ制限とLOD（Level of Detail）構造をBlenderのGeometry Nodesで完全再現した解説アニメーション。カメラの視錐台外および一定距離外にあるインスタンス化された車両を動的にカリングし、リソース節約のためのオクルージョン演出を視覚化しています。ローカルプロシージャルメッシュを用いて低ポリゴンなレトロゲーム調都市環境を構築し、ドライビング視点からの動的なオブジェクト生成・消去ロジックをPythonスクリプトで制御します。

- **抽出技術**: Geometry Nodes Instance Culling, Procedural City Generation, Retro Low-Poly Shading, Camera Frustum Occlusion Logic, Dynamic Object Pooling via Scripting
- **著作権回避・オリジナル設計**: 実在のゲームタイトルや商標車両を一切使用せず、黄色のシンプルなオリジナル低ポリゴンボックスカーと、ブロック状のオリジナルビル群・赤茶色のトラス橋を配置した「レトロフューチャー都市の交通シミュレーション空間」を構築する。カメラ位置からの距離と向き（内積計算）に応じて、前方および後方のインスタンス車両が動的にポップイン・ポップアウトする挙動をPythonとGeometry Nodesで再現する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\D4HXCtVoO18\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/D4HXCtVoO18/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/D4HXCtVoO18/02_reproduction/verify_report.json`
- **所要時間**: `9.53s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.6s)
- Attempt 2: PASS (9.53s, 1080x1920, dur=2.0s)
