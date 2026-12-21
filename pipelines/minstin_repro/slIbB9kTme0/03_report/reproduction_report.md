# 再現検証レポート: どうぶつの森の地面は、なぜ丸いのか (`slIbB9kTme0`)

- **ステータス**: `done`
- **試行回数**: 3 / 3
- **Technique Slug**: `curved_horizon_procedural_world`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/slIbB9kTme0

## 技術要点
俯瞰しやすい平らなグリッド状の地形を維持しつつ、画面上部に空を確保するために、遠くの地面を下方へ湾曲させる視覚トリックをBlenderのモディファイアとシェーダーで再現する。カメラアングルを維持しながら水平線を沈めることで、限られた画面内でも広大な空と地上の両方を違和感なく共存させる技術を構築する。

- **抽出技術**: Curve Modifier, Vertex Weight Proximity, Procedural Horizon Shading, Orthographic to Perspective Blend, Node-based Geometry Bend
- **著作権回避・オリジナル設計**: 著作権を完全に回避するため、「どうぶつの森」の意匠（家やキャラクター、家具等）を一切排除する。代わりに、完全にオリジナルの幾何学的な四角いグリッドタイルの上に、シンプルな低ポリゴンのキューブの家と円錐の木を配置したプロシージャルな村のジオメトリを使用する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\slIbB9kTme0\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/slIbB9kTme0/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/slIbB9kTme0/02_reproduction/verify_report.json`
- **所要時間**: `11.54s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.83s)
- Attempt 2: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.52s)
- Attempt 3: PASS (11.54s, 1080x1920, dur=2.0s)
