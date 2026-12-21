# 再現検証レポート: Blender3dで90年代レトロフューチャーなシーンの作成 (`5jr4a3aeHYM`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `retro_futuristic_interior`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/5jr4a3aeHYM

## 技術要点
90年代レトロフューチャーな世界観を持つ架空の地下シェルター・コントロールルームの内部構造をBlenderでモデリングしました。円柱状のデバイス、レバーやメーター、点滅する黄色いライト、そして幾何学的なスリット窓を持つ壁面をプロシージャルに構築しています。レトロな金属質感とソフトな間接照明を組み合わせ、独特のノスタルジックな雰囲気を演出しています。

- **抽出技術**: Hard Surface Modeling, Procedural Patterning, Emission Shading, Node-based LookDev, Cinematic Lighting
- **著作権回避・オリジナル設計**: 特定のキャラクターやIPを完全に排除し、完全にオリジナルの90年代レトロフューチャーな円柱型コントロール機器、スリット状の窓を持つ幾何学的な金属壁、およびメカニカルなレバー装置をプロシージャルにモデリングする。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\5jr4a3aeHYM\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/5jr4a3aeHYM/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/5jr4a3aeHYM/02_reproduction/verify_report.json`
- **所要時間**: `9.95s`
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
- Attempt 1: PASS (9.95s, 1080x1920, dur=2.0s)
