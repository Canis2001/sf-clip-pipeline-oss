# リサーチ要約: Blender3dでイタリアのアマルフィ海岸を作って見ました。🇮🇹 (`_I8wnqqmNLE`)

- **URL**: https://www.youtube.com/shorts/_I8wnqqmNLE
- **カテゴリ**: `technique`
- **Technique Slug**: `procedural_coastal_cliff_reconstruction`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `False`

## 要約
本動画は、実世界の地理・位置情報をベースにした海岸・崖地形の3Dモデル構築と、大気感あふれるロマンチックなルックデベロップメントのワークフローを解説している。Blenderのプロシージャルな地形生成とフォトグラメトリー風メッシュ配置を組み合わせ、海面への美しい反射表現をレンダリングする。外部のGIS（地理情報システム）データを模したプロシージャルアダプタを使い、完全に著作権をクリアしたオリジナルの架空海岸線を生成する。

## 抽出技術
- GIS Terrain Mesh Generation
- Procedural Cliff Modifiers
- Water Reflection Shader
- Atmospheric World Lighting
- Cinematic Camera Orbit

## Blender 構成要素
- **Modifiers**: Displace, Subdivision Surface, Decimate
- **Shaders/Nodes**: Principled BSDF, Water Displacement Bump, Layer Weight Fresnel, Sky Texture
- **Sim/Rig**: None
- **Lighting/World**: Pre-configured Hosek-Wilkie Sky Texture with high altitude angle and subtle volumetric scattering.
- **Camera**: Smooth orbital tracking shot circling the coastal cliffs with a 45mm focal length.
- **Animation**: Linear rotation of camera empty parent over 48 frames for looping preview.

## 著作権回避・オリジナル被写体計画
実在するイタリア・アマルフィ海岸の固有名詞や地形データは一切使用せず、数学的ノイズ（Musgrave/Noise Texture）によって自動生成された架空の「孤島と断崖絶壁の海岸線（Original Island Coastline）」を構築する。建物群の代わりに単純化されたプリミティブなプロシージャル・キューブ群をクリフサイドにランダム配置し、構造的な美しさとライティング・反射の技術のみを再現する。

> 実在の地名、衛星写真テクスチャ、および既存の観光地名称を完全に排し、コード生成による純粋な架空地形オブジェクトと手続き型シェーダーのみでビジュアルを構築している。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: BlenderGIS Add-on
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev

## 再現手順
1. bpyを用いてグリッドメッシュを生成し、Displaceモディファイアとプロシージャルノイズで断崖絶壁の地形を構築する。
2. クリフの斜面に沿ってインスタンス化された小型の直方体群を配置し、地中海風の建築物が密集している雰囲気を模倣する。
3. 水面用の平面メッシュを配置し、バンプマップとフレネル反射を組み合わせた透明感のある海面シェーダーを適用する。
4. Sky Textureを用いた大気ライティングを設定し、カメラの軌道アニメーションを構築してヘッドレス環境でレンダリングを実行する。
