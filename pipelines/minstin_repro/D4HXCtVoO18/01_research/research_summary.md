# リサーチ要約: GTAで振り返ると、前の車が消える理由 (`D4HXCtVoO18`)

- **URL**: https://www.youtube.com/shorts/D4HXCtVoO18
- **カテゴリ**: `technique`
- **Technique Slug**: `procedural_lod_occlusion_culling`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
初期3Dゲームにおけるメモリ制限とLOD（Level of Detail）構造をBlenderのGeometry Nodesで完全再現した解説アニメーション。カメラの視錐台外および一定距離外にあるインスタンス化された車両を動的にカリングし、リソース節約のためのオクルージョン演出を視覚化しています。ローカルプロシージャルメッシュを用いて低ポリゴンなレトロゲーム調都市環境を構築し、ドライビング視点からの動的なオブジェクト生成・消去ロジックをPythonスクリプトで制御します。

## 抽出技術
- Geometry Nodes Instance Culling
- Procedural City Generation
- Retro Low-Poly Shading
- Camera Frustum Occlusion Logic
- Dynamic Object Pooling via Scripting

## Blender 構成要素
- **Modifiers**: Geometry Nodes (City Grid & Dynamic Car Spawner), Decimate (Low-poly aesthetic), Array (Bridge & Palm Trees)
- **Shaders/Nodes**: Diffuse BSDF with baked vertex-like flat colors, Distance-based fog/horizon clipping via Vector Math, Emission shaders for simplified retro neon lights
- **Sim/Rig**: bpy script driver for distance-based object visibility toggling
- **Lighting/World**: World background set to a flat retro gradient (Deep blue to cyan), minimal sun lamp with hard shadows to mimic early 2000s hardware limitations.
- **Camera**: First-person hood cam with subtle vehicle suspension bobbing, followed by a 180-degree quick snap to demonstrate asset culling.
- **Animation**: Keyframed vehicle movement along a curve with procedural population limits (max 8 visible unique models).

## 著作権回避・オリジナル被写体計画
実在のゲームタイトルや商標車両を一切使用せず、黄色のシンプルなオリジナル低ポリゴンボックスカーと、ブロック状のオリジナルビル群・赤茶色のトラス橋を配置した「レトロフューチャー都市の交通シミュレーション空間」を構築する。カメラ位置からの距離と向き（内積計算）に応じて、前方および後方のインスタンス車両が動的にポップイン・ポップアウトする挙動をPythonとGeometry Nodesで再現する。

> 特定ゲームの名称、ロゴ、キャラクター、商標登録された車両デザインを一切排除し、完全にオリジナルのローポリゴンアセットと独自の都市構造物を用いて、技術的仕組み（カリングとメモリ制限演出）のみを再構築する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: None
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. 1. bpyを使用して、ローポリゴンのグリッド道路、直方体ビル群、およびトラス橋をプロシージャルに生成・配置する。
2. 2. 車両のマスターコレクションを作成し、Geometry Nodesまたはbpyスクリプトを用いてカメラからの距離と視線ベクトルに応じたインスタンスの有効/無効（カリング）制御を実装する。
3. 3. PS2初期の質感を再現するため、フラットなシェーディングと距離に応じたフォグ（霞み）をコンポジターおよびマテリアルノードで適用する。
4. 4. カメラを車両のボンネット視点に配置し、後方を振り返るアニメーションと連動して瞬時に前方の車が消える演出をベイク・レンダリングする。
