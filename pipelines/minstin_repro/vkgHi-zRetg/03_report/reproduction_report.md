# 再現検証レポート: 壁の中でも、なぜ銃は消えない？ (`vkgHi-zRetg`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `fps_weapon_layering_trick`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/vkgHi-zRetg

## 技術要点
FPSゲーム等で壁に密着した際に銃が貫通して隠れてしまう問題を解決するため、背景レイヤーと手元の銃・腕レイヤーを別々に描画してコンポジットで重ね合わせる技術を解説・再現している。Blenderのレンダーレイヤー機能とビューレイヤーを駆使することで、物理的な衝突判定と視覚的な描画を独立させて自然な見せ方を構築するワークフローである。オリジナルモデルを用いたプロシージャルなステージとカメラアニメーションでこの演出手法を完全に再現する。

- **抽出技術**: View Layers, Compositor Overlapping, Toon Shading, Depth Separation, Procedural Mesh Generation
- **著作権回避・オリジナル設計**: 特定のゲームタイトルやキャラクターを完全に排除し、完全にローカルプロシージャル生成されたサイバネティックな幾何学ブロック（青いグリッド壁）と、ローポリゴンの匿名マネキン腕および幾何学ツール（未来風ガジェット）を使用する。シーンは独立した2つのビューレイヤー（WorldLayer, WeaponLayer）に分離し、コンポジットノードでアルファ合成を行うことで著作権を完全に回避する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\vkgHi-zRetg\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/vkgHi-zRetg/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/vkgHi-zRetg/02_reproduction/verify_report.json`
- **所要時間**: `9.87s`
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
- Attempt 1: PASS (9.87s, 1080x1920, dur=2.0s)
