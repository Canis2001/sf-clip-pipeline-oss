# リサーチ要約: 生成AI 3Dモデリング最適化ワークフロー (`3jpUuXzVb1s`)

- **URL**: https://www.youtube.com/shorts/3jpUuXzVb1s
- **カテゴリ**: `AIx3D`
- **Technique Slug**: `ai_to_lowpoly_bake_workflow`
- **解析モデル**: `gemini-3-flash-preview`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
AI生成されたハイポリゴンモデルをBlenderで最適化し、実用的なアセットへ変換するワークフロー。リメッシュによるローポリ化と、ハイポリからのテクスチャ・ノーマルマップのベイクが核心。これにより軽量なアニメーション可能なモデルを構築する。

## 抽出技術
- AI-to-3D
- Retopology
- Texture Baking
- Normal Map Extraction

## Blender 構成要素
- **Modifiers**: Decimate, Multiresolution, Displace
- **Shaders/Nodes**: Attribute Node, Image Texture (Bake Target), Normal Map Node
- **Sim/Rig**: Basic Armature for keyframe animation
- **Lighting/World**: High-contrast studio lighting with dark background to emphasize model silhouette.
- **Camera**: Slow 360-degree orbit to showcase model detail and optimization.
- **Animation**: Simple idle sway using keyframes on a basic rig.

## 著作権回避・オリジナル被写体計画
ボヘミアンスタイルを避け、架空の『スチームパンク風の探検家』をオリジナルで設計。歯車や革の質感を強調した独自メッシュを生成し、水辺の桟橋（タイヤや木材）のシーンに配置する。

> 特定のAIサービス画面や既存のボヘミアン衣装デザインを模倣せず、リメッシュとベイクという『最適化工程』の技術再現に集中する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Hitem3D (AI Model Gen)
- 使用アダプタ: local_procedural_mesh

## 再現手順
1. local_procedural_meshでベースとなるハイポリゴン探検家モデルを生成
2. モデルを複製し、Voxel RemeshまたはDecimateでローポリゴン版を作成
3. UV展開後、ハイポリからローポリへSelected to Activeでベイク（Diffuse/Normal）
4. ベイク済みモデルに簡易リグを設定し、水辺のプロップシーンでレンダリング
