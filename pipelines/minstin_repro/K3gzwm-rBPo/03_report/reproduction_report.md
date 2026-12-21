# 再現検証レポート: 昔のゲームの学校、明るい廊下がなぜか不安になる理由 (`K3gzwm-rBPo`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `liminal_space_corridor_lookdev`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/K3gzwm-rBPo

## 技術要点
ノスタルジックかつ不気味なリミナルスペース特有の雰囲気を、Blenderのプロシージャルテクスチャとカスタムシェーダーで再現する手法。窓からの強い日光が床に作る規則的な影と、くすんだ壁面のマテリアルが心理的な不安感を煽る演出を生み出す。カメラの低速な直線移動と狭めの画角により、閉塞感と奥行きを強調している。

- **抽出技術**: procedural_stains_shader, sun_shadow_geometry, liminal_space_composition, retro_game_color_grading
- **著作権回避・オリジナル設計**: 特定の学校や既存ゲームのIPを一切排除し、完全に架空のコンクリート造りの閉鎖空間（オリジナル・リミナルスペース）を構築する。並んだ扉、単色の壁、等間隔の窓と床の木目／リノリウム風テクスチャはすべてBlenderのノードでプロシージャル生成し、著作権リスクを完全に回避する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\K3gzwm-rBPo\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/K3gzwm-rBPo/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/K3gzwm-rBPo/02_reproduction/verify_report.json`
- **所要時間**: `12.72s`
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
- Attempt 1: PASS (12.72s, 1080x1920, dur=2.0s)
