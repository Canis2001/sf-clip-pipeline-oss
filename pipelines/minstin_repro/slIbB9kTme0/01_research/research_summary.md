# リサーチ要約: どうぶつの森の地面は、なぜ丸いのか (`slIbB9kTme0`)

- **URL**: https://www.youtube.com/shorts/slIbB9kTme0
- **カテゴリ**: `technique`
- **Technique Slug**: `curved_horizon_procedural_world`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
俯瞰しやすい平らなグリッド状の地形を維持しつつ、画面上部に空を確保するために、遠くの地面を下方へ湾曲させる視覚トリックをBlenderのモディファイアとシェーダーで再現する。カメラアングルを維持しながら水平線を沈めることで、限られた画面内でも広大な空と地上の両方を違和感なく共存させる技術を構築する。

## 抽出技術
- Curve Modifier
- Vertex Weight Proximity
- Procedural Horizon Shading
- Orthographic to Perspective Blend
- Node-based Geometry Bend

## Blender 構成要素
- **Modifiers**: Simple Deform (Bend), Geometry Nodes (Grid Curvature), Array, Subdivision Surface
- **Shaders/Nodes**: Gradient Texture, Vector Math (Distance), Color Ramp, Mapping
- **Sim/Rig**: None
- **Lighting/World**: サンライトによる均一なフラットライティングと、青空を表現するワールド背景カラーの組み合わせ。
- **Camera**: 見下ろしアングルから水平方向へパンし、地平線が丸まって沈む様子を捉えるアニメーション。
- **Animation**: Simple Deformモディファイアの曲げ角度（Angle）とカメラの回転角を連動させたプロパティアニメーション。

## 著作権回避・オリジナル被写体計画
著作権を完全に回避するため、「どうぶつの森」の意匠（家やキャラクター、家具等）を一切排除する。代わりに、完全にオリジナルの幾何学的な四角いグリッドタイルの上に、シンプルな低ポリゴンのキューブの家と円錐の木を配置したプロシージャルな村のジオメトリを使用する。

> 任天堂および「どうぶつの森」のキャラクター、ロゴ、テクスチャ、固有の建造物デザイン、名称は一切使用しない。完全に抽象化された低ポリゴン・ミニチュア風のオリジナルジオメトリとシェーダーのみで、地面が丸まる視覚的トリックの技術的仕組み（シェーダー/モディファイアによる湾曲）のみを再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: None
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. 1. 平らな四角形のグリッドメッシュ（村の地形）を生成し、道路・家・木に見立てたプロシージャルオブジェクトを配置する。
2. 2. 地形メッシュに対して 'Simple Deform' モディファイア（Bendモード）またはカスタムGeometry Nodesを追加し、Y軸方向に沿って地面の端が下方に丸まるように変形を設定する。
3. 3. カメラを上空からの見下ろしアングルから、地平線の湾曲と空の広がりが確認できるアングルへ滑らかに移動させるアニメーションを構築する。
4. 4. ワールズ背景とコンポジターを設定し、レトロゲーム風のトーンマップと鮮やかな青空を適用してレンダリングを行う。
