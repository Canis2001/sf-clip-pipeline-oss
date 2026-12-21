# リサーチ要約: Blender3dでスライム質感の表現〜ショトリアル-1 (`PTb6kZVbrCs`)

- **URL**: https://www.youtube.com/shorts/PTb6kZVbrCs
- **カテゴリ**: `technique`
- **Technique Slug**: `slime_soft_body_simulation`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
Blenderのソフトボディシミュレーションを活用し、ぷにぷとしたスライムの質感を表現するチュートリアル動画です。UVスフィアをベースに表情のテクスチャを貼り付け、エッジのプル・プッシュパラメータを調整することで柔らかい動きを再現しています。床面や追加オブジェクトにコリジョンを設定し、落下時のリアルな変形とインタラクションを実現しています。

## 抽出技術
- Soft Body Simulation
- Collision Physics
- UV Mapping Texture
- Shader Nodes Lookdev

## Blender 構成要素
- **Modifiers**: Collision, Soft Body
- **Shaders/Nodes**: Principled BSDF, Image Texture, Value Node
- **Sim/Rig**: Soft Body Edges (Pull/Push), Collision Physics
- **Lighting/World**: 3点ライティングによる柔らかい透過表現と反射のセットアップ
- **Camera**: 被写体を捉える固定アングル、または緩やかなオービット視点
- **Animation**: オブジェクトの落下とソフトボディによる形状変化のベイク

## 著作権回避・オリジナル被写体計画
特定のキャラクターやIPを完全に排除し、完全にオリジナルの幾何学的なカプセル形状（またはシンプルマスコット）を被写体に採用します。表面には手続き型で生成した抽象的な表情と水玉模様を配置し、ソフトボディの変形とコリジョン判定の挙動のみを純粋に再現します。

> 既存のゲームやアニメに登場するスライムの形状・色彩・顔デザインは一切使用せず、完全にオリジナルのメッシュ形状とテクスチャを用いた技術検証として構築します。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: なし
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev

## 再現手順
1. UVスフィアを生成し、適切な分割数を持たせたベースメッシュを用意する。
2. ベースメッシュに表情用の画像テクスチャを割り当て、マテリアルを設定する。
3. 床面オブジェクトと障害物オブジェクトを作成し、それぞれにコリジョン物理演算を設定する。
4. スライムオブジェクトにソフトボディを追加し、エッジのPull・Pushパラメータを調整して落下・衝突シミュレーションをベイクする。
