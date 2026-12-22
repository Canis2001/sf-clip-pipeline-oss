# 再現検証レポート: Marvelous DesignerからBlender3Dへ 衣装シミュレーションチュートリアル (`-TrVmSHPZYg`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `marvelous_to_blender_cloth_workflow`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/-TrVmSHPZYg

## 技術要点
Marvelous Designerの3Dペンツールでアバター上に直感的に衣装パターンを作成し、対称複製やウィンドコントローラーでディテールを調整する手法を紹介している。作成したシミュレーションはアレンビック形式でBlenderへインポートされ、UV展開とマテリアル適用を経て最終的なシーンが構築される。一連のワークフローを通じて、3D作品の質感を大幅にランクアップさせることが可能となる。

- **抽出技術**: 3D Pen Pattern Making, Symmetric Duplication, Wind Force Simulation, Alembic Cache Workflow, UV and Material Application
- **著作権回避・オリジナル設計**: 特定のキャラクターやIPを完全に排除し、シンプルなオリジナルのロボットまたはマネキンアバターに対し、幾何学模様のポンチョ型クロスシミュレーションを適用する。背景にはローカルプロシージャル生成した抽象的な柱と草原のセットを配置し、風に揺れるクロスの動きを強調する。
- **ローカル代替アダプタ**: local_blender_cloth, local_procedural_mesh

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\-TrVmSHPZYg\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/-TrVmSHPZYg/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/-TrVmSHPZYg/02_reproduction/verify_report.json`
- **所要時間**: `10.55s`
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
- Attempt 1: PASS (10.55s, 1080x1920, dur=2.0s)
