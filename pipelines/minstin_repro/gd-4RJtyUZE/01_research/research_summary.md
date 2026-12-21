# リサーチ要約: Blender3Dでトリムシートを使ってディテールを高めるコツ (`gd-4RJtyUZE`)

- **URL**: https://www.youtube.com/shorts/gd-4RJtyUZE
- **カテゴリ**: `technique`
- **Technique Slug**: `trim_sheet_hard_surface_workflow`
- **解析モデル**: `gemini-3-flash-preview`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
シンプルなローポリゴンメッシュに対して、あらかじめ作成した高精細な「トリムシート（テクスチャ）」をUV展開で割り当てることで、複雑なハードサーフェス表現を軽量に実現する手法。産業構造物のパターンを模したノーマルマップ、AO、アルファテクスチャを自作し、ボルトや溝などのディテールを効率的に配置します。ベイクの手間を省きつつ、一貫したウェザリング表現を可能にするプロフェッショナルなワークフローです。

## 抽出技術
- Trim Sheet
- Hard Surface Modeling
- UV Mapping Optimization
- Normal Map Baking
- Decal Workflow

## Blender 構成要素
- **Modifiers**: Bevel (Weighted Normal), Array (for pattern creation), Mirror
- **Shaders/Nodes**: Principled BSDF, Normal Map Node, Ambient Occlusion Node, Mix RGB (for weathering)
- **Sim/Rig**: None
- **Lighting/World**: High-contrast HDRI for metallic reflections
- **Camera**: Slow orbital rotation to showcase surface detail and specular response
- **Animation**: None (Static mesh showcase)

## 著作権回避・オリジナル被写体計画
架空の「深海探査ドローン」のオリジナルパーツ。既存の版権メカを避け、円筒形と立方体を組み合わせた抽象的な産業用機械をベースとする。トリムシートには、オリジナルの六角ボルト、放熱フィン、ケーブルダクト、ハッチの境界線などのパターンを配置し、これをベースメッシュの各エッジや面にマッピングする。

> 特定の映画やゲームのメカデザインを模倣せず、汎用的な『産業用重機』の意匠（ボルト、溝、プレート）のみを技術的に再現する。ロゴや特定の配色を避け、機能美に特化したオリジナル形状を使用する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: None (Pure Blender workflow)
- 使用アダプタ: local_procedural_mesh

## 再現手順
1. 平面メッシュ上にボルトや溝などのハイポリ詳細パーツをモデリングし、正投影カメラでノーマル・AO・アルファをベイクしてトリムシートを作成する。
2. オリジナルの被写体（探査ドローン等）をシンプルなローポリゴンで作成する。
3. 作成したトリムシートをマテリアルに割り当て、UVエディタ上でローポリの面をシート内の特定のディテール（溝やパネルライン）に重ねるように配置する。
4. Weighted Normalモディファイアを適用し、シェーディングの整合性を整え、AOマップを用いてエッジ部分にプロシージャルな汚れ（ウェザリング）を加える。
