# リサーチ要約: 部屋を作らず、窓に奥行きを出すゲームの技 (`mTNrJbfkaug`)

- **URL**: https://www.youtube.com/shorts/mTNrJbfkaug
- **カテゴリ**: `technique`
- **Technique Slug**: `interior_mapping_procedural_windows`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
インテリアマッピング技術を用いて、実際の3D部屋を高密度に構築せずとも窓の向こうに立体的な奥行きを演出する手法を解説。視線ベクトルと仮想キューブの交差計算により、ポリゴン数を抑えながら高層ビルなどの大量の窓表現を軽量に行う仕組みを再現する。BlenderのシェーダーノードとGeometry Nodesを組み合わせ、擬似的な奥行きとランダムなバリエーションを生み出す。

## 抽出技術
- Interior Mapping
- Geometry Nodes Window Array
- Ray-Box Intersection Shader
- Procedural Texture Variation

## Blender 構成要素
- **Modifiers**: Geometry Nodes (Grid Window Distribution)
- **Shaders/Nodes**: Texture Coordinate, Vector Math (Dot, Cross, Multiply), Mapping, Principled BSDF, Emission Shader
- **Sim/Rig**: None
- **Lighting/World**: サンライトによるシャープなハードシャドウと、均一な環境光によるフラットなアニメ調のルックデヴ。
- **Camera**: ローアングルから高層ビルの頂上へ向けたダイナミックな垂直パンアップ、および窓枠に近づくドリーショット。
- **Animation**: 窓ごとのテクスチャインデックスおよびライティングON/OFFのランダムループアニメーション。

## 著作権回避・オリジナル被写体計画
著作権のあるビルやキャラクターを一切排除し、完全にオリジナルのミニマルな幾何学模様のビルファサードと抽象的な家具（立方体や球体で構成されたモダンアート風の室内）を配置する。窓枠は鮮やかな朱色、外壁はマットなオフホワイトとし、色彩のコントラストでインテリアマッピングの効果を視覚的にわかりやすく示す。

> 実在のゲームタイトルやアニメ作品、市販の3Dモデル素材、既存のテクスチャは一切使用せず、純粋な数学的シェーダー演算とBlender標準プリミティブのみで演出を再構築する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: None
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. 1. Geometry Nodesを用いて単一の平らな壁面に大量の窓の開口部と窓枠を規則正しく配置する。
2. 2. シェーダーエディター内で視線ベクトルと仮想ルームキューブの交差計算を行うインテリアマッピングノードグループを構築する。
3. 3. 仮想ルーム内の壁・床・簡易家具（箱と球体）が描かれたアトラス画像またはプロシージャルテクスチャを視差に応じてマッピングする。
4. 4. インスタンスIDや位置情報を利用して、窓ごとに部屋のパターンや明かりの有無をランダムに変化させるドライバおよびノードを設定する。
