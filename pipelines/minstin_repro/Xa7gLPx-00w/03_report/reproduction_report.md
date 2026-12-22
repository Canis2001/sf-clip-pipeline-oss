# 再現検証レポート: Blender3Dのヘアパーティクルで植生を配置するコツ (`Xa7gLPx-00w`)

- **ステータス**: `done`
- **試行回数**: 3 / 3
- **Technique Slug**: `hair_particle_vegetation_scatter`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/Xa7gLPx-00w

## 技術要点
Blenderのヘアパーティクルとコレクションインスタンス機能を用いて、軽量かつ自然な植生を効率よく配置するテクニックを解説しています。円形のプレーンをエミッターとし、ウェイトペイントを活用して中心から周辺にかけてインスタンスのスケールを変化させることで、自然なグラデーションとリアリティを生み出します。さらに、ランダムな回転やサイズ調整を組み合わせることで、単調さを防ぎ有機的な群落を構築します。

- **抽出技術**: Hair Particles, Collection Instance Scattering, Vertex Groups & Weight Painting, Random Scale and Rotation
- **著作権回避・オリジナル設計**: 特定の植物や実在の景観の模倣を避け、抽象的な円形ベース上に低彩度のオリジナル幾何学突起物（ローポリゴンの円柱や葉状プレート）をコレクションとして配置し、パーティクルによる散布アルゴリズムとウェイトペイントの減衰制御を技術検証する。
- **ローカル代替アダプタ**: local_procedural_mesh

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\Xa7gLPx-00w\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/Xa7gLPx-00w/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/Xa7gLPx-00w/02_reproduction/verify_report.json`
- **所要時間**: `9.19s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.99s)
- Attempt 2: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.94s)
- Attempt 3: PASS (9.19s, 1080x1920, dur=2.0s)
