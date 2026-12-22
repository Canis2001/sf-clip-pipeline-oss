# リサーチ要約: Like Jennieのダンスを3Dで作って見ました。 (`4MeV2wunIo4`)

- **URL**: https://www.youtube.com/shorts/4MeV2wunIo4
- **カテゴリ**: `AIx3D`
- **Technique Slug**: `ai_mocap_dance_pipeline`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `False`

## 要約
外部ツールによる顔の3Dスキャン（FaceBuilder）と動画からのモーションキャプチャを組み合わせ、キャラクターアニメーションを構築するワークフローです。CC4や外部シミュレーションソフトを活用し、ダンスモーションと衣装のクロスシミュレーションを統合しています。Blender 5.3のヘッドレス環境では、ローカルアダプタを用いて一連のパイプラインおよびクロス・メッシュ処理を完走させます。

## 抽出技術
- FaceBuilder Workflow
- Video Mocap Integration
- Character Rigging
- Cloth Simulation
- Procedural Lookdev

## Blender 構成要素
- **Modifiers**: Cloth, Armature, Subdivision Surface
- **Shaders/Nodes**: Principled BSDF, Image Texture, Roughness Map
- **Sim/Rig**: Rigify Armature, Cloth Physics Simulation
- **Lighting/World**: 3点スタジオライティング（キーライト、フィルライト、バックライト）およびシンプルなHDR環境光
- **Camera**: 被写体周囲をスムーズに回転するオービットカメラワーク
- **Animation**: インポートされたダンスモーションデータ（FBX/BVH）によるキャラクターアニメーション

## 著作権回避・オリジナル被写体計画
実在のアーティストやキャラクターの意匠を一切排除し、完全にオリジナルのサイバーパンク風アバター（幾何学模様のヘルメット着用、汎用ユニフォーム）とモジュール式ロボットベースメッシュを使用してダンスとクロスシミュレーションのワークフローを再現する。

> 固有の顔立ち、衣装デザイン、楽曲名、ブランドロゴ、商標などは一切使用せず、ポーズ構築、フェイシャルメッシュのトポロジー生成、およびクロスシミュレーション技術の仕組みのみを抽出して再構築します。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: FaceBuilder, Character Creator 4 (CC4), Video Mocap Tool, Cascadeur
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_blender_cloth, local_silent_meta

## 再現手順
1. local_procedural_meshアダプタを用いて、ベースとなるオリジナルキャラクターのメッシュとアーマチュアを生成する。
2. モーションデータ（BVH/FBX）をインポートし、Rigifyリグ構造にバインドしてダンスアニメーションを適用する。
3. Clothモディファイアとlocal_blender_clothアダプタを設定し、衣服部分の物理シミュレーションを計算・ベイクする。
4. local_compositor_lookdevおよびヘッドレスレンダリングパイプラインを実行し、指定のカメラワークとライティングでシーケンスを出力する。
