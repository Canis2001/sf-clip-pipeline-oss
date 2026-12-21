# 再現検証レポート: Blender3dでスライム質感の表現〜ショトリアル-1 (`PTb6kZVbrCs`)

- **ステータス**: `done`
- **試行回数**: 3 / 3
- **Technique Slug**: `slime_soft_body_simulation`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/PTb6kZVbrCs

## 技術要点
Blenderのソフトボディシミュレーションを活用し、ぷにぷとしたスライムの質感を表現するチュートリアル動画です。UVスフィアをベースに表情のテクスチャを貼り付け、エッジのプル・プッシュパラメータを調整することで柔らかい動きを再現しています。床面や追加オブジェクトにコリジョンを設定し、落下時のリアルな変形とインタラクションを実現しています。

- **抽出技術**: Soft Body Simulation, Collision Physics, UV Mapping Texture, Shader Nodes Lookdev
- **著作権回避・オリジナル設計**: 特定のキャラクターやIPを完全に排除し、完全にオリジナルの幾何学的なカプセル形状（またはシンプルマスコット）を被写体に採用します。表面には手続き型で生成した抽象的な表情と水玉模様を配置し、ソフトボディの変形とコリジョン判定の挙動のみを純粋に再現します。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\PTb6kZVbrCs\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/PTb6kZVbrCs/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/PTb6kZVbrCs/02_reproduction/verify_report.json`
- **所要時間**: `18.86s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.81s)
- Attempt 2: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.76s)
- Attempt 3: PASS (18.86s, 1080x1920, dur=2.0s)
