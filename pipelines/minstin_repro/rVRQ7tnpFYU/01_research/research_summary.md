# リサーチ要約: 生成AIで作る 3Dモデル制作のコツ (`rVRQ7tnpFYU`)

- **URL**: https://www.youtube.com/shorts/rVRQ7tnpFYU
- **カテゴリ**: `AIx3D | technique`
- **Technique Slug**: `rough_to_refined_ai_workflow`
- **解析モデル**: `gemini-3-flash-preview`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
Blenderで作成したラフな形状をAI画像生成のガイドとし、その画像を元に再度3Dモデル化するハイブリッドワークフロー。手動でのモデリング時間を短縮しつつ、意図したシルエットを維持したまま高精細なディテールを得る手法を解説している。

## 抽出技術
- Rough-to-Refined
- Image-to-3D
- Remeshing
- AI-Assisted Modeling

## Blender 構成要素
- **Modifiers**: Remesh (Voxel), Decimate, Bevel
- **Shaders/Nodes**: Principled BSDF, Texture Coordinate, Mapping
- **Sim/Rig**: None
- **Lighting/World**: Three-point lighting with neutral grey background
- **Camera**: Turntable orbit around the object
- **Animation**: 360-degree rotation on Z-axis

## 著作権回避・オリジナル被写体計画
架空の「レトロフューチャーな小型探査ドローン」。球体とシリンダーを組み合わせたラフ形状から、錆びた金属と配線が露出した高密度なメカニカルモデルへ昇華させる。

> 特定の既存アニメやゲームのメカデザインを避け、汎用的なインダストリアル・サイバーパンク様式のパーツ構成で技術再現を行う。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Nanobana (AI Image Gen), Varco 3D (Image-to-3D)
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev

## 再現手順
1. Blenderで基本図形を使い、探査ドローンの大まかなシルエットを構築する
2. ビューポート表示をキャプチャし、local_compositor_lookdevで質感を仮当てする
3. local_procedural_meshを用いて、AI生成画像から得られるような微細な凹凸をディスプレイスメントで再現する
4. Voxel Remeshを適用してメッシュを統合し、最終的なトポロジを整える
