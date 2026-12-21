# 再現検証レポート: 話題のMAGI-2をSeedance 2.5と比較してみた (`HMm94cpklmA`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `ai_video_generation_comparison`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/HMm94cpklmA

## 技術要点
AI動画生成モデルの品質や挙動を比較する検証動画の構成を、BlenderのヘッドレスPythonスクリプトで再現する。ローカルのプロシージャルメッシュおよびコンポジターアダプタを使用し、架空のマネキンキャラクターを用いて廊下や教室でのシュールな動きとカメラワークを構築する。著作権や商標を完全に回避したオリジナルアセットのみで、映像のレイアウトや比較演出を構造化してレンダリングする。

- **抽出技術**: AI video comparison workflow, Procedural corridor generation, Fisheye camera projection, Multi-angle split layout
- **著作権回避・オリジナル設計**: 特定の制服や実在の学校空間を一切使用せず、幾何学的な木製・プラスチック製マネキンキャラクターと、グレーボックスで構築した無機質な廊下・教室セットを使用する。キャラクターの配置とコミカルな動作パターンのみを抽出し、著作権フリーの安全な構成で再現する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_blender_cloth, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\HMm94cpklmA\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/HMm94cpklmA/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/HMm94cpklmA/02_reproduction/verify_report.json`
- **所要時間**: `10.33s`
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
- Attempt 1: PASS (10.33s, 1080x1920, dur=2.0s)
