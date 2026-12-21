# リサーチ要約: Blender3dで札幌の「狸小路商店街」を作って見ました。 (`p33yTzRjKU4`)

- **URL**: https://www.youtube.com/shorts/p33yTzRjKU4
- **カテゴリ**: `scene`
- **Technique Slug**: `procedural_arcade_street`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
実在のアーケード街をモチーフに、画像投影マッピングやプロシージャルな床タイル、店舗アセットの配置を組み合わせて空間を構築したシーン制作手法。Google Maps等のキャプチャ素材を下敷きやテクスチャとして活用し効率的にローカライズモデリングを行っている。スタンド看板や街路灯などの細かな小物を並べることで、生活感と奥行きのあるロマンチックな景観を演出している。

## 抽出技術
- Image Projection Mapping
- Procedural Tile Shader
- Asset Scattering
- Architectural Modeling
- Arcade Roof Construction

## Blender 構成要素
- **Modifiers**: Array, Mirror, Solidify, Bevel
- **Shaders/Nodes**: Principled BSDF, Image Texture, Bump Node, Voronoi Texture, Mapping
- **Sim/Rig**: None
- **Lighting/World**: Sun light + Ambient occlusion for soft shadowing under the arcade roof, complemented by emissive signboards.
- **Camera**: Smooth dolly-in or tracking shot along the center axis of the arcade street using a path constraint.
- **Animation**: Static architectural layout with camera movement animation.

## 著作権回避・オリジナル被写体計画
実在の地名や店舗看板、実際のストリートビュー画像を一切使用せず、架空の「ネオ・シティー・アーケード（Neo City Arcade）」として完全にスクラッチで再構築する。店舗の看板やポスターはすべてオリジナルの抽象グラフィックや架空のロゴに差し替え、床のタイルパターンやアーケードの骨組み構造のみを技術的参照元として同等のクオリティでプロシージャルに再現する。

> 実在の店舗ロゴ、看板デザイン、固有名詞の完全排除。形状のトポロジー、プロシージャルタイルの組み方、アーケード照明のレイアウトなどの3DCG構築手法のみを抽出してオリジナルアセットで再実装する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Google Maps / Street View (Reference capture)
- 使用アダプタ: local_procedural_mesh

## 再現手順
1. アーケードの基本断面プロファイルをBベジェ曲線またはメッシュでモデリングし、Arrayモディファイアで直線上に複製してトンネル状の屋根構造を構築する。
2. 店舗の外壁ベースを配置し、UV展開または平面投影を使ってオリジナルテクスチャを貼り付けてファサードを作る。
3. VoronoiやMusgraveテクスチャを組み合わせたノードネットワークにより、凹凸感のあるリアルな路面タイルシェーダーを作成して床面に適用する。
4. 街路灯やスタンド看板などの小物をパスに沿って散布（インスタンス配置）し、カメラを中央通路に沿ってアニメーションさせてレンダリングを行う。
