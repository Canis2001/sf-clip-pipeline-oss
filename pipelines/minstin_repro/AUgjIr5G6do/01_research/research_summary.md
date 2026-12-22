# リサーチ要約: 昔のゲームの遠くが「霧」だった理由 (`AUgjIr5G6do`)

- **URL**: https://www.youtube.com/shorts/AUgjIr5G6do
- **カテゴリ**: `technique`
- **Technique Slug**: `retro_fog_distance_culling`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
レトロゲームにおける描画負荷軽減のための「距離フォグ（大気遠近法）」の原理を、Blenderのノードとコンポジターで解説・再現する構成。カメラからの距離に応じて色を背景色に漸近させる数式を、プリンシプルBSDFとミックスシェーダーで視覚的に構築。オリジナル被写体としてローポリゴンの丘とフェンスを配置し、当時のハードウェア制限と表現手法をエレガントに再現する。

## 抽出技術
- Distance Fog / Atmospheric Perspective
- Geometry Node Scatter
- Compositor Depth Pass
- Low-Poly Retro Styling

## Blender 構成要素
- **Modifiers**: Geometry Nodes (Terrain and Object Scattering), Decimate (Retro low-poly look)
- **Shaders/Nodes**: Layer Weight (Facing), Vector Math (Distance), Color Ramp (Exponential fog falloff), Mix Shader
- **Sim/Rig**: None
- **Lighting/World**: World background color linked to fog base color to seamlessly blend distant geometry.
- **Camera**: Smooth forward tracking shot along a procedural path, simulating retro game movement.
- **Animation**: Camera depth of field and fog density keyframing to contrast clear vs foggy states.

## 著作権回避・オリジナル被写体計画
特定のIPや実在ゲームの資産を一切使用せず、独自生成したローポリゴンの起伏のある丘陵地帯、均一な四角形の木製フェンス、およびシンプルな円錐状の樹木を被写体とする。古いゲームエンジンの制限を模したフラットシェーディングと低解像度感を演出し、数学的な大気フォグの仕組みをクリーンな3DCGアニメーションで解説する。

> 既存のゲームタイトル、キャラクター、マップデザインの完全な模倣を避け、一般的なレトロ3Dゲームの技術的特徴（ローポリ、頂点カラー風表現、距離フォグ）のみを抽出して抽象的なチュートリアルシーンとして構築する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: なし
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev

## 再現手順
1. DisplaceモディファイアとDecimateを用いたローポリゴンの地面およびフェンスモデルの自動生成
2. Cameraからの距離（Distance）をVector Mathノードで取得し、Color Rampで指数関数的なフォグの減衰カーブを構築
3. Mix Shaderを用いて、オブジェクトのマテリアルカラーと背景/霧のカラーを距離に応じてブレンド
4. コンポジターまたはビューポートレンダーにて、被写界深度と大気フォグを組み合わせたアニメーションの書き出し
