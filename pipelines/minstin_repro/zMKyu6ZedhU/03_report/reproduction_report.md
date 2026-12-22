# 再現検証レポート: 昔のゲームの木が「板」だった理由 (`zMKyu6ZedhU`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `retro_game_billboard_tree`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/zMKyu6ZedhU

## 技術要点
レトロゲームにおけるポリゴン数削減の工夫である「ビルボード（常にカメラを向く板ポリゴン）」の構造と原理をBlenderで解説・再現するアニメーション。クロスした板構造やカメラ追従型のスプライト挙動、多数の小さな板による葉の表現をプロシージャルに構築します。ローカル環境で安全に動作する軽量なセットアップにより、技術的な仕組みを視覚化します。

- **抽出技術**: ビルボード, スプライトシート, カメラコンストレイント, ローポリ最適化, プロシージャル配置
- **著作権回避・オリジナル設計**: 特定のゲーム作品やキャラクターの資産を一切使用せず、幾何学的な「オリジナル低ポリゴン樹木モデル」および「円柱・板ポリゴン構造体」をゼロからプロシージャルに生成する。木目のテクスチャはBlender内蔵のNoise/Musgraveテクスチャで代用し、舞台の書き割りを模した木製パネル風のオブジェクトを配置する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\zMKyu6ZedhU\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/zMKyu6ZedhU/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/zMKyu6ZedhU/02_reproduction/verify_report.json`
- **所要時間**: `9.83s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.87s)
- Attempt 2: PASS (9.83s, 1080x1920, dur=2.0s)
