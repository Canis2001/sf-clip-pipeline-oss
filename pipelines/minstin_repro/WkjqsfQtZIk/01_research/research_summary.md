# リサーチ要約: AIで子どもの頃の家を完成させました。-２ (`WkjqsfQtZIk`)

- **URL**: https://www.youtube.com/shorts/WkjqsfQtZIk
- **カテゴリ**: `AIx3D`
- **Technique Slug**: `procedural_interior_asset_workflow`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
LLMと3D生成ツールを組み合わせた大規模な室内空間自動構築ワークフローの検証動画である。多数のプロップ（小物）を効率的に配置し、レトロで生活感のあるインテリア空間を短期間で完成させる手法を示している。Blenderのヘッドレス環境においても、プロシージャルなアセット配置とルックデヴによって同様の空間構築が可能である。

## 抽出技術
- AI Asset Generation Workflow
- Procedural Interior Layout
- Retro Interior Lookdev
- Asset Optimization

## Blender 構成要素
- **Modifiers**: Geometry Nodes (for scattering props), Array, Solidify
- **Shaders/Nodes**: Principled BSDF, Noise Texture, Color Ramp, Bump Map
- **Sim/Rig**: Rigid Body (for simple prop dropping if needed)
- **Lighting/World**: Sun light through windows combined with Area lights for interior warmth, using Cycles for soft shadows.
- **Camera**: Smooth orbital and interior walkthrough camera animation with slight hand-held noise.
- **Animation**: Subtle fan rotation and environmental lighting transitions.

## 著作権回避・オリジナル被写体計画
著作権フリーの架空の「1990年代風レトロフューチャーな研究室兼リビングルーム」を舞台とする。机、本棚、古いパソコン、扇風機などの汎用的な家具プロップをGeometry Nodesを用いて自動配置し、郷愁を誘う色調とライティングで空間を構築する。

> 実在の私邸や特定の商用キャラクター・ブランドロゴ等の模倣を一切排除し、一般的なレトロインテリアのテイストと構造配置のワークフローのみを技術再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Claude, Tripo Agentic Canvas, H3.5
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. 1. local_procedural_meshアダプタを使用して、部屋の基本構造（床、壁、窓）および複数の家具プロップをスクリプトベースで生成する。
2. 2. Geometry Nodesを活用し、生成した家具や小物を部屋内の指定エリアにランダムかつ整然と配置する。
3. 3. local_compositor_lookdevアダプタを適用し、セピア調がかったレトロな雰囲気のライティングとシェーダーを設定する。
4. 4. カメラをパスに沿って移動させ、インテリア全体を巡るウォークスルーアニメーションをレンダリングする。
