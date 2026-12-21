# リサーチ要約: AI生成3Dモデルを活用したBlender3Dワークフロー (`YDQCNDt8JKs`)

- **URL**: https://www.youtube.com/shorts/YDQCNDt8JKs
- **カテゴリ**: `AIx3D | breakdown`
- **Technique Slug**: `ai_kitbash_procedural_behemoth`
- **解析モデル**: `gemini-3-flash-preview`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
AI生成された複数の3Dパーツをレゴのように組み合わせ、巨大なメカニカルクリーチャーを構築するワークフロー。背景アセットの制作をAIで効率化し、その分をケーブルの物理シミュレーションや群集アニメーション、布の質感といった高度な演出に注力する手法を解説している。最終的に映像からステム分けされたサウンドを生成し、音響と視覚を同期させる仕上げが特徴。

## 抽出技術
- AI Kitbashing
- Cable Simulation
- Boids Particle System
- Procedural Texturing
- Audio-Visual Sync

## Blender 構成要素
- **Modifiers**: Displace, Wireframe, Cloth (for flags/cables), Array
- **Shaders/Nodes**: Principled BSDF, Mix Shader (Dust/Rust overlay), Attribute Node (for vertex color variation)
- **Sim/Rig**: Rigid Body for cables, Boids for bird swarms, Armature with IK for giant robot
- **Lighting/World**: Volumetric fog with a low-angle sun to emphasize scale and atmospheric perspective.
- **Camera**: Slow low-angle tracking shot to enhance the sense of 'gigantism'.
- **Animation**: Keyframed slow-motion gait for the behemoth to convey massive weight.

## 著作権回避・オリジナル被写体計画
古代の廃棄物と植物が融合した『バイオ・ジャンク・ゴーレム』の制作。AI生成パーツの代わりに、local_procedural_meshで生成した抽象的なメカニカル形状を複数配置し、それらを親和性のあるツタ（Curve/Geometry Nodes）で連結。カラスの代わりに幾何学的なドローン群を配置し、旗の代わりにボロボロの遮光ネットを物理演算でシミュレートする。

> 既存の特定のロボットデザインや動物キャラクターを避け、独自の『廃材と植物の融合体』というコンセプトに置換。AIツール部分はローカルのプロシージャル生成スクリプトで代替し、ワークフローの『統合と演出』の技術面のみを再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Tripo3D (implied), Varco Sound, Video Editing Software
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_blender_cloth, local_silent_meta

## 再現手順
1. local_procedural_meshを用いて、ランダムなメカニカルパーツ（ボルト、プレート、パイプ）を30種生成する。
2. 生成したパーツを『巨大な人型』のシルエットに沿って配置（キットバッシュ）し、Geometry Nodesでパーツ間にケーブルを自動生成する。
3. メインの巨体にIKリグを設定し、巨大物特有の『遅れ』を意識した歩行アニメーションを作成する。
4. Boidsパーティクルを使用して巨体の周囲を舞う破片やドローンを追加し、Volumetric Fogと被写界深度を設定してレンダリングする。
