# 再現検証レポート: FPSで頭しか見えない敵に撃たれる本当の理由 (`oq7_Dc-bEeY`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `fps_headshot_mechanics_breakdown`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-4-hydrogen`
- **元動画URL**: https://www.youtube.com/shorts/oq7_Dc-bEeY

## 技術要点
FPSゲームにおける「カメラ位置起点の弾道計算（目線発射）」と、物理的な銃口位置のギャップに関する解説アニメーションをBlenderのノードとジオメトリで再現する。キャラクターの半透明化（Xray X-Rayシェーダー）、弾道のビーム描画、そして壁の向こうから目線を起点に弾が飛ぶ様子を視覚化する。プロシージャルなコンクリート壁や標的ターゲットを配置し、技術的な仕組みを分かりやすく分解表現する。

- **抽出技術**: Xray Wireframe Lookdev, Procedural Laser Beam, Camera-based Raycasting Visualization, Concrete Wall Modifiers, Annotation Callouts
- **著作権回避・オリジナル設計**: 特定の版権キャラクターや実在の軍事部隊衣装を一切使わず、シンプルな幾何学マネキン（シリンダー・キューブベースのローカライズド・タクティカルフィギュア）とコンクリートブロック風のプロシージャル壁面モデルを使用して、メカニクス解説シーンを完全にクリーンに構築する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\oq7_Dc-bEeY\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/oq7_Dc-bEeY/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/oq7_Dc-bEeY/02_reproduction/verify_report.json`
- **所要時間**: `12.76s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.71s)
- Attempt 2: PASS (12.76s, 1080x1920, dur=2.0s)
