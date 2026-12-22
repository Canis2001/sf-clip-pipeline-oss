# リサーチ要約: ゲームの雨が、世界じゅうに降って見える理由です。 (`uaLss177zDk`)

- **URL**: https://www.youtube.com/shorts/uaLss177zDk
- **カテゴリ**: `technique`
- **Technique Slug**: `camera_relative_rain_volume`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
ゲーム開発における擬似的な雨表現の仕組みを解説した映像です。カメラの視頭台（ビュー frustum）や円錐状のエリアにパーティクルやテクスチャを追従させ、効率的に雨が降っているように見せるテクニックを再現します。Blenderのジオメトリノードとカメラ連動のオフセット配置を駆使して、低負荷かつ視覚的に自然な雨ボリュームを構築します。

## 抽出技術
- Geometry Nodes Rain Volume
- Camera-Relative Particle Box
- Frustum Culling Simulation
- Stylized Cel Shading

## Blender 構成要素
- **Modifiers**: Geometry Nodes, Solidify, Subdivision Surface
- **Shaders/Nodes**: Principled BSDF, Emission Shader, Object Info, Vector Math
- **Sim/Rig**: Point Instance Simulation, Camera Constraint Hook
- **Lighting/World**: フラットなセルルック環境光と、青色ベースのグラデーション背景によるテクニカルデモ風ライティング
- **Camera**: 被写体を俯瞰する固定アングルから、カメラ前方へオフセットされた雨ボリューム箱の断面図を示すテクニカルカットへの切り替え
- **Animation**: カメラ位置に追従する雨パーティクルのオフセットループアニメーション

## 著作権回避・オリジナル被写体計画
著作権フリーのロープロポリゴン製オリジナルプロトタイプくん（幾何学的ロボット）と、無機質なグリッド状の工業用プラットフォームを用いて技術デモを構築します。

> 既存のゲームタイトル、キャラクター、特定メーカーのロゴや商標は一切使用せず、純粋なグラフィックスアルゴリズムとテクニカル解説のビジュアル構成のみをBlenderプロシージャル機能で再構築します。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Custom Educational Scripting
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. 1. オリジナルのロボットメッシュとグリッド状のフロアを配置し、ルックデブ用の青みがかったシャドウマテリアルを適用する。
2. 2. カメラの前方に追従するプロシージャルな「雨の箱（Bounding Box）」をジオメトリノードで作成し、内部にライン状のインスタンスを配置する。
3. 3. カメラの移動ベクトルに合わせて雨パーティクルがループして落下するよう、ノード内で位置のモジュロ演算を設定する。
4. 4. カメラの視野錐体（Frustum）と雨ボックスの位置関係を示すカットアウェイ（断面）用のアニメーションカメラワークを構築してレンダリングする。
