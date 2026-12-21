# 再現検証レポート: 壁際で倒れた兵士が、空まで飛んでいく理由 (`VFP_luQsYSk`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `ragdoll_penetration_glitch_physics`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/VFP_luQsYSk

## 技術要点
ゲームエンジンにおける物理演算とカプセル判定の仕様により、壁にめり込んだ腕や部位が高速で押し出される現象を解説・再現した技術動画。歩行中のカプセル衝突判定から、倒れた瞬間のラグドールへの移行、そしてめり込み解消時の高速度ベクトル発生メカニズムを3DCGで視覚化している。Blenderの物理シミュレーションとアニメーション遷移を組み合わせることで、このエンジンの挙動を完全にローカルで再現する。

- **抽出技術**: Rigid Body Physics, Collision Penetration Resolution, Ragdoll Transition, Geometry Nodes Diagramming, Cloth Simulation
- **著作権回避・オリジナル設計**: 実在の軍服やキャラクターを完全に排除し、シンプルな幾何学的カプセル構造を持つオリジナル・メカニカルダミー（オレンジとグレーのツートンカラーのロボット人形）を使用する。背景には雪の積もった抽象的な石造りの壁とモルタル建築物を配置し、技術解説用の2Dオーバーレイ図解はBlenderのビューポートギズモとGeometry Nodesで完全に自作・内製化する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_blender_cloth, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\VFP_luQsYSk\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/VFP_luQsYSk/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/VFP_luQsYSk/02_reproduction/verify_report.json`
- **所要時間**: `10.93s`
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
- Attempt 1: PASS (10.93s, 1080x1920, dur=2.0s)
