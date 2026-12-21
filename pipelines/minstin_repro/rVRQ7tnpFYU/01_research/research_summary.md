# リサーチ要約: 生成AIで作る 3Dモデル制作のコツ (`rVRQ7tnpFYU`)

- **URL**: https://www.youtube.com/shorts/rVRQ7tnpFYU
- **カテゴリ**: `AIx3D | technique`
- **Technique Slug**: `rough_to_refined_ai_workflow`
- **解析モデル**: `gemini-3-flash-preview`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
Blenderで作成したラフな形状をAI画像生成のガイドにし、その画像を元に再度3D化するハイブリッドワークフロー。意図したシルエットを維持しつつ、AIで複雑なディテールを補完する。最終的にリメッシュで構造を最適化する手法。

## 抽出技術
- Image-to-3D
- Rough Sketching
- AI Guided Modeling
- Remeshing

## Blender 構成要素
- **Modifiers**: Remesh (Voxel/Sharp), Decimate, Weighted Normal
- **Shaders/Nodes**: Principled BSDF, Texture Coordinate (Generated), Bump Node
- **Sim/Rig**: None (Static Mesh focus)
- **Lighting/World**: Three-point lighting with high-contrast HDRI for detail emphasis.
- **Camera**: Turntable rotation (360 degrees)
- **Animation**: Constant interpolation rotation on Z-axis

## 著作権回避・オリジナル被写体計画
架空の産業用ドローンパーツ、またはスチームパンク風の機械心臓。既存の版権メカを避け、独自のパイプ配置とボルト穴を持つ抽象的なハードサーフェスモデル。

> 特定の作品（ガンダム、スターウォーズ等）のパーツ形状を模倣せず、汎用的な工業部品の集合体として設計。AI生成プロセスをBlender内のコンポジターとプロシージャルテクスチャで代替再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Nanobana (AI Image Gen), Varco 3D (Image-to-3D)
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev

## 再現手順
1. Blenderでプリミティブ結合によるラフなメカ形状を作成
2. local_compositor_lookdevでエッジ抽出と陰影を強調し画像出力
3. local_procedural_meshを用いて出力画像を深度マップとしてディテール投影
4. Remeshモディファイアでメッシュを統合し、ベイクして完成
