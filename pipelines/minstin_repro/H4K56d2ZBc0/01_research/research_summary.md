# リサーチ要約: Blender3Dで実際の街のタイルを再現する方法 -1 (`H4K56d2ZBc0`)

- **URL**: https://www.youtube.com/shorts/H4K56d2ZBc0
- **カテゴリ**: `technique`
- **Technique Slug**: `ortho_tiling_texture_extraction`
- **解析モデル**: `gemini-3-flash-preview`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
実世界の写真や衛星画像からシームレスなタイルテクスチャを抽出するワークフロー。パースのついた画像をBlenderのUVエディタで補正し、正投影カメラでレンダリングすることで再利用可能なテクスチャ素材を作成します。AIによるアップスケールとノーマルマップ生成を組み合わせることで、低解像度なソースから高品質なPBR素材を構築する手法です。

## 抽出技術
- Orthographic Projection Rendering
- UV Perspective Correction
- Texture Tiling Workflow
- AI-Assisted PBR Map Generation

## Blender 構成要素
- **Modifiers**: Array (for tiling verification), Displace (using generated normal/height)
- **Shaders/Nodes**: Image Texture, Normal Map Node, Principled BSDF
- **Sim/Rig**: None
- **Lighting/World**: Flat emission or high-intensity Sun light for shadowless texture capture.
- **Camera**: Static Orthographic Camera aligned to Z-axis.
- **Animation**: None (Static texture extraction)

## 著作権回避・オリジナル被写体計画
著作権に抵触しない架空の『サイバーパンク風幾何学舗装』を設計。Google Earthの代わりに、Blenderのノイズテクスチャをベイクした自作の『汚れたコンクリート板』をソースとし、それをUV補正・再レンダリングして、独自のタイルパターン（六角形と長方形の組み合わせ）を生成する。

> 実在の場所の特定が可能な航空写真や、Google EarthのUIロゴ、特定の企業のタイル製品デザインを一切使用せず、技術的な『パース補正→正投影レンダリング』の工程のみを再現する。AI生成部分はローカルのCompositor（Bumpノード等）で代替し、外部AIへの依存を回避する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Google Earth / Maps, ChatGPT (DALL-E/Vision for Normal map generation), AI Upscaler
- 使用アダプタ: local_compositor_lookdev

## 再現手順
1. ソース画像をPlaneにインポートし、Edit Modeでタイリングの最小単位が正方形になるようUVを調整する。
2. CameraをOrthographic（正投影）に設定し、解像度を2048x2048等の正方形に固定する。
3. Emissionシェーダーを使用してライティングの影響を排除し、テクスチャのみをレンダリング（Bakeの代用）する。
4. レンダリングした画像をlocal_compositor_lookdevに通し、RGB to Intensityから法線マップを擬似生成してマテリアルを完成させる。
