# リサーチ要約: Marvelous DesignerからBlender3Dへ 衣装シミュレーションチュートリアル (`-TrVmSHPZYg`)

- **URL**: https://www.youtube.com/shorts/-TrVmSHPZYg
- **カテゴリ**: `technique`
- **Technique Slug**: `marvelous_to_blender_cloth_workflow`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
Marvelous Designerの3Dペンツールでアバター上に直感的に衣装パターンを作成し、対称複製やウィンドコントローラーでディテールを調整する手法を紹介している。作成したシミュレーションはアレンビック形式でBlenderへインポートされ、UV展開とマテリアル適用を経て最終的なシーンが構築される。一連のワークフローを通じて、3D作品の質感を大幅にランクアップさせることが可能となる。

## 抽出技術
- 3D Pen Pattern Making
- Symmetric Duplication
- Wind Force Simulation
- Alembic Cache Workflow
- UV and Material Application

## Blender 構成要素
- **Modifiers**: Cloth, Solidify, Subdivision Surface
- **Shaders/Nodes**: Principled BSDF, Image Texture, Normal Map
- **Sim/Rig**: Wind Force Field, Alembic Mesh Sequence Cache
- **Lighting/World**: HDRI Environment lighting with sun lamp for sharp shadows
- **Camera**: Smooth orbital tracking shot focusing on the animated character
- **Animation**: Imported Alembic vertex animation combined with procedural wind forces

## 著作権回避・オリジナル被写体計画
特定のキャラクターやIPを完全に排除し、シンプルなオリジナルのロボットまたはマネキンアバターに対し、幾何学模様のポンチョ型クロスシミュレーションを適用する。背景にはローカルプロシージャル生成した抽象的な柱と草原のセットを配置し、風に揺れるクロスの動きを強調する。

> 元動画の人物アバター、キャラクターの顔立ち、服装のデザイン、ブランドロゴは一切使用せず、純粋な衣服のモデリング手法とAlembicキャッシュ連携のワークフローのみをオリジナル要素で再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Marvelous Designer, Cascader
- 使用アダプタ: local_blender_cloth, local_procedural_mesh

## 再現手順
1. Blenderのヘッドレススクリプトにてベースとなるアバターメッシュを生成・配置する
2. クロス用のシンプルフラットメッシュを配置し、Clothモディファイアを設定する
3. Windフォースフィールドを追加して布が風になびくアニメーションをベイクする
4. Alembic形式のエクスポート・インポート処理をシミュレートし、PBRマテリアルを適用する
