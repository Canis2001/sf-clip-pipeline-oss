# リサーチ要約: Blender 3D クロスシミュレーション活用テクニック (`8MpU5kq0wKY`)

- **URL**: https://www.youtube.com/shorts/8MpU5kq0wKY
- **カテゴリ**: `technique`
- **Technique Slug**: `rigged_cloth_simulation_cables`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
本動画では、機械アニメーションに追従するリアルなワイヤー・ケーブル表現の手法を解説しています。ペイントソフトでのラフ線画を起点とし、生成AIアシストを経由してクロスシミュレーション用モデルを構築します。さらに頂点ウェイトによるピン留めとマシーンボーンへの接続を行うことで、ダイナミックかつ自然な揺れを実現しています。

## 抽出技術
- Cloth Simulation
- Vertex Weight Pinning
- Bone Parenting
- Procedural Mesh Generation
- Rigged Physics Integration

## Blender 構成要素
- **Modifiers**: Cloth, Armature, Subdivision Surface
- **Shaders/Nodes**: Principled BSDF, Noise Texture, Bump
- **Sim/Rig**: Cloth Physics Simulation, Armature Object Parenting, Vertex Groups for Pinning
- **Lighting/World**: 3-point studio lighting with high contrast rim lights to accentuate metallic reflections and wire tension.
- **Camera**: Static close-up framing with subtle focal length adjustments to emphasize mechanical detail and dynamic cable sway.
- **Animation**: Cyclic mechanical arm rotation driving the armature hierarchy and triggering secondary cloth physics on attached cables.

## 著作権回避・オリジナル被写体計画
完全オリジナルの機械式アーム（サイバーパンク風メカニカルジョイント）と、それに接続された複数の多芯ケーブル・ワイヤー群をプロシージャルに生成する。実在のキャラクターや機械の形状は一切使用せず、純粋にメカの動きに追従するクロスシミュレーションの挙動のみを再現する。

> 既存の特定の機械デザイン、版権キャラクター、商用ロゴは一切排除し、完全にスクラッチされたオリジナルメカアームとワイヤーの物理挙動・セットアップ手順のみを技術的対象として再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: External Paint Software, AI Mesh Generation Tool
- 使用アダプタ: local_procedural_mesh, local_blender_cloth, local_silent_meta

## 再現手順
1. ペイントソフトやBlenderのカーブ機能を用いて、ワイヤーの基本形状となるベースラインを作成する
2. クロスシミュレーション用モディファイアを適用し、揺れの許容範囲とコリジョンを設定する
3. ウェイトペイントを活用して固定（ピン留め）する頂点グループを指定する
4. メカニカルアームのボーン構造にワイヤーを接続（ペアレント）し、アニメーションに合わせてクロスをベイクする
