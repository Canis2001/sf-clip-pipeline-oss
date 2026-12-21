# リサーチ要約: BlenderとAIでアイデアを映像化する方法 #tripo3D #comfyui (`SU6unEC7mSw`)

- **URL**: https://www.youtube.com/shorts/SU6unEC7mSw
- **カテゴリ**: `AIx3D`
- **Technique Slug**: `ai_assisted_proxy_workflow`
- **解析モデル**: `gemini-3-flash-preview`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
3Dモデルをプロキシとして使用し、AIでディテールを補完するハイブリッドワークフロー。Blenderで低負荷なアニメーションとカラーマスクを作成し、AIで一貫性のある高品質な映像へ変換します。レンダリング時間を大幅に短縮しつつ、構図と動きを完全に制御する手法です。

## 抽出技術
- Proxy Animation
- Color Masking
- AI Video Synthesis
- Workbench Rendering

## Blender 構成要素
- **Modifiers**: Decimate (for proxy optimization), Armature
- **Shaders/Nodes**: Emission (for RGB masking), Vertex Color
- **Sim/Rig**: Rigify for character movement, Parenting constraints
- **Lighting/World**: Flat lighting with Workbench for fast export
- **Camera**: Static or simple tracking to maintain AI consistency
- **Animation**: Keyframed character and vehicle interaction

## 著作権回避・オリジナル被写体計画
砂漠を走るオリジナルのスチームパンク風ロボットと、その背に乗る探検家。特定の版権を避け、汎用的な歯車や革の質感を強調したデザイン。背景は3色のカラーマスク（空、地面、遠景）で構成。

> カウボーイやサメといった既存の組み合わせを避け、独自のスチームパンク・メカと汎用キャラクターに変更。AI生成時のプロンプトから特定作品名を排除し、技術的な『カラーマスクによる領域指定』のみを再現。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Tripo3D, ComfyUI
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev

## 再現手順
1. local_procedural_meshでロボットと人物の簡易モデルを生成しリグを適用
2. Blender上でアニメーションを作成し、背景をRGBの3色で塗り分ける
3. Workbenchエンジンでカラーマスク付きの連番画像を高速書き出し
4. local_compositor_lookdevでAIフィルタをシミュレートし、ディテールを合成
