# リサーチ要約: Blender3dで90年代レトロフューチャーなシーンの作成 (`5jr4a3aeHYM`)

- **URL**: https://www.youtube.com/shorts/5jr4a3aeHYM
- **カテゴリ**: `scene`
- **Technique Slug**: `retro_futuristic_interior`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
90年代レトロフューチャーな世界観を持つ架空の地下シェルター・コントロールルームの内部構造をBlenderでモデリングしました。円柱状のデバイス、レバーやメーター、点滅する黄色いライト、そして幾何学的なスリット窓を持つ壁面をプロシージャルに構築しています。レトロな金属質感とソフトな間接照明を組み合わせ、独特のノスタルジックな雰囲気を演出しています。

## 抽出技術
- Hard Surface Modeling
- Procedural Patterning
- Emission Shading
- Node-based LookDev
- Cinematic Lighting

## Blender 構成要素
- **Modifiers**: Solidify, Bevel, Array, Boolean
- **Shaders/Nodes**: Principled BSDF, Emission Node, Color Ramp, Voronoi Texture
- **Sim/Rig**: None
- **Lighting/World**: Point lights with custom emission intensity for blinking effects, soft area lights simulating natural window light, and world background color adjustment.
- **Camera**: Smooth orbital movement around the central mechanical pillar.
- **Animation**: Blinking lights via keyframed emission strength.

## 著作権回避・オリジナル被写体計画
特定のキャラクターやIPを完全に排除し、完全にオリジナルの90年代レトロフューチャーな円柱型コントロール機器、スリット状の窓を持つ幾何学的な金属壁、およびメカニカルなレバー装置をプロシージャルにモデリングする。

> テレタビーズ等の既存IPキャラクターやロゴ等の要素は一切使用せず、純粋なレトロフューチャーのハードサーフェスモデリング、ライティング、およびシェーダー構築の技術的ワークフローのみを再現します。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: None
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. ステップ1: 円柱ベースのオブジェクトを配置し、ArrayモディファイアとBooleanを用いてレトロフューチャーなコントロールデバイスの外観を構築する。
2. ステップ2: メディアの形状に沿ったスリット状の抜きパターンを持つ壁パネルとドアをモデリングし、Bevelモディファイアでエッジを整える。
3. ステップ3: 各種メーターや発光ダイオード、点滅する黄色いライトのEmissionシェーダーを設定し、アニメーションキーを付与する。
4. ステップ4: 窓の外から差し込む柔らかい環境光と室内のメタル質感を調整し、カメラのオービタルアニメーションを設定してレンダリングを行う。
