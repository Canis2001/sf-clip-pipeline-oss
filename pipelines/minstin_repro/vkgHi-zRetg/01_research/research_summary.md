# リサーチ要約: 壁の中でも、なぜ銃は消えない？ (`vkgHi-zRetg`)

- **URL**: https://www.youtube.com/shorts/vkgHi-zRetg
- **カテゴリ**: `technique`
- **Technique Slug**: `fps_weapon_layering_trick`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
FPSゲーム等で壁に密着した際に銃が貫通して隠れてしまう問題を解決するため、背景レイヤーと手元の銃・腕レイヤーを別々に描画してコンポジットで重ね合わせる技術を解説・再現している。Blenderのレンダーレイヤー機能とビューレイヤーを駆使することで、物理的な衝突判定と視覚的な描画を独立させて自然な見せ方を構築するワークフローである。オリジナルモデルを用いたプロシージャルなステージとカメラアニメーションでこの演出手法を完全に再現する。

## 抽出技術
- View Layers
- Compositor Overlapping
- Toon Shading
- Depth Separation
- Procedural Mesh Generation

## Blender 構成要素
- **Modifiers**: Solidify, Bevel
- **Shaders/Nodes**: Principled BSDF, Emission, Shader to RGB, Color Ramp
- **Sim/Rig**: Armature FK/IK
- **Lighting/World**: フラットなスタジオライティングとシンプルな環境光によるセルルック調のルックデヴ
- **Camera**: 一人称視点（FPS）を模した固定から壁への接近、および俯瞰アングルの切り替え
- **Animation**: 腕と銃のモデルを別レイヤーで同期させた平行移動アニメーション

## 著作権回避・オリジナル被写体計画
特定のゲームタイトルやキャラクターを完全に排除し、完全にローカルプロシージャル生成されたサイバネティックな幾何学ブロック（青いグリッド壁）と、ローポリゴンの匿名マネキン腕および幾何学ツール（未来風ガジェット）を使用する。シーンは独立した2つのビューレイヤー（WorldLayer, WeaponLayer）に分離し、コンポジットノードでアルファ合成を行うことで著作権を完全に回避する。

> 既存の特定のFPSゲーム（例：Apex Legends, Valorant等）のアセットや意匠は一切使用せず、純粋なテクニック（レイヤー分離による貫通回避）のみを汎用的なローポリ・セルシェーダーオブジェクトで再実装する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Unity / Unreal Engine concepts, External Compositing Tools
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. local_procedural_meshアダプタを呼び出し、グリッド状の壁面ステージとシンプルな幾何学ガジェット・マネキンの腕モデルをスクリプトで自動生成する。
2. シーン内に2つのビューレイヤー（'WorldLayer' と 'WeaponLayer'）を設定し、背景と手元のオブジェクトの所属レイヤーを分ける。
3. コンポジットノードエディタで Render Layers ノードを2つ配置し、Alpha Over ノードを用いて手元レイヤーを背景レイヤーの上に強制的に重ね合わせることで貫通を回避する構造を構築する。
4. local_silent_metaアダプタを適用し、指定されたフレーム数（48フレーム）とカメラワークでアニメーションをベイクし、出力設定を完了する。
