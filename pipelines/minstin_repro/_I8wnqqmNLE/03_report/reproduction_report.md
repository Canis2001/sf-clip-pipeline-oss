# 再現検証レポート: Blender3dでイタリアのアマルフィ海岸を作って見ました。🇮🇹 (`_I8wnqqmNLE`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `procedural_coastal_cliff_reconstruction`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/_I8wnqqmNLE

## 技術要点
本動画は、実世界の地理・位置情報をベースにした海岸・崖地形の3Dモデル構築と、大気感あふれるロマンチックなルックデベロップメントのワークフローを解説している。Blenderのプロシージャルな地形生成とフォトグラメトリー風メッシュ配置を組み合わせ、海面への美しい反射表現をレンダリングする。外部のGIS（地理情報システム）データを模したプロシージャルアダプタを使い、完全に著作権をクリアしたオリジナルの架空海岸線を生成する。

- **抽出技術**: GIS Terrain Mesh Generation, Procedural Cliff Modifiers, Water Reflection Shader, Atmospheric World Lighting, Cinematic Camera Orbit
- **著作権回避・オリジナル設計**: 実在するイタリア・アマルフィ海岸の固有名詞や地形データは一切使用せず、数学的ノイズ（Musgrave/Noise Texture）によって自動生成された架空の「孤島と断崖絶壁の海岸線（Original Island Coastline）」を構築する。建物群の代わりに単純化されたプリミティブなプロシージャル・キューブ群をクリフサイドにランダム配置し、構造的な美しさとライティング・反射の技術のみを再現する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\_I8wnqqmNLE\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/_I8wnqqmNLE/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/_I8wnqqmNLE/02_reproduction/verify_report.json`
- **所要時間**: `11.84s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.98s)
- Attempt 2: PASS (11.84s, 1080x1920, dur=2.0s)
