# リサーチ要約: 生成AI 3Dモデリング最適化ワークフロー (`3jpUuXzVb1s`)

- **URL**: https://www.youtube.com/shorts/3jpUuXzVb1s
- **カテゴリ**: `AIx3D | technique`
- **Technique Slug**: `ai_mesh_optimization_bake`
- **解析モデル**: `gemini-3-flash-preview`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
AI生成されたハイポリメッシュをBlenderで最適化するワークフロー。リメッシュによるローポリ化と、ハイポリからのテクスチャ・法線ベイクを組み合わせ、軽量なアニメーション用モデルを構築する手法を解説している。

## 抽出技術
- AI-to-3D
- Retopology
- Texture Baking
- Normal Map Generation

## Blender 構成要素
- **Modifiers**: Multiresolution, Decimate
- **Shaders/Nodes**: Image Texture, Normal Map, Principled BSDF
- **Sim/Rig**: Rigify (Basic)
- **Lighting/World**: HDRI Environment with Area Lights for baking
- **Camera**: Turntable orbit
- **Animation**: Simple keyframe rotation

## 著作権回避・オリジナル被写体計画
特定の民族衣装を避け、幾何学的なパーツを組み合わせた『スチームパンク風の架空の探検家ロボット』を被写体とする。ボヘミアンな布の質感をプロシージャルなノイズテクスチャで再現し、著作権に抵触しない独自デザインを構築する。

> 実在のAIサービス画面や特定の人物画像は使用せず、local_procedural_meshで生成した高密度メッシュを「AI出力物」と見立てて最適化工程のみを技術再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Hitem3D (AI Modeling Service)
- 使用アダプタ: local_procedural_mesh

## 再現手順
1. local_procedural_meshで複雑なハイポリモデルを生成
2. モデルを複製し、Voxel Remeshでトポロジーを均一化
3. ハイポリからローポリへSelected to Activeでベイクを実行
4. ベイクしたマップを適用し、軽量なターンテーブル動画をレンダリング
