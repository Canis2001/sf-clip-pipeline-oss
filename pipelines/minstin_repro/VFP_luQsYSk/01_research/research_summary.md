# リサーチ要約: 壁際で倒れた兵士が、空まで飛んでいく理由 (`VFP_luQsYSk`)

- **URL**: https://www.youtube.com/shorts/VFP_luQsYSk
- **カテゴリ**: `technique`
- **Technique Slug**: `ragdoll_penetration_glitch_physics`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
ゲームエンジンにおける物理演算とカプセル判定の仕様により、壁にめり込んだ腕や部位が高速で押し出される現象を解説・再現した技術動画。歩行中のカプセル衝突判定から、倒れた瞬間のラグドールへの移行、そしてめり込み解消時の高速度ベクトル発生メカニズムを3DCGで視覚化している。Blenderの物理シミュレーションとアニメーション遷移を組み合わせることで、このエンジンの挙動を完全にローカルで再現する。

## 抽出技術
- Rigid Body Physics
- Collision Penetration Resolution
- Ragdoll Transition
- Geometry Nodes Diagramming
- Cloth Simulation

## Blender 構成要素
- **Modifiers**: Cloth, Solidify, Collision
- **Shaders/Nodes**: Principled BSDF with snow procedural displacement, Wireframe node for collision capsule debug overlay
- **Sim/Rig**: Rigid Body World, Active/Passive Collision, Armature constraint mapping
- **Lighting/World**: Overcast snowy day lighting with a soft blue sky gradient, weak sun lamp, and world fog for atmospheric depth.
- **Camera**: Smooth tracking shot following an abstract character from behind, transitioning to a static side-angle medium shot for the wall interaction.
- **Animation**: Keyframed walk cycle transitioning sharply to active rigid body physics simulation at a specific timeline frame.

## 著作権回避・オリジナル被写体計画
実在の軍服やキャラクターを完全に排除し、シンプルな幾何学的カプセル構造を持つオリジナル・メカニカルダミー（オレンジとグレーのツートンカラーのロボット人形）を使用する。背景には雪の積もった抽象的な石造りの壁とモルタル建築物を配置し、技術解説用の2Dオーバーレイ図解はBlenderのビューポートギズモとGeometry Nodesで完全に自作・内製化する。

> 特定のゲームタイトル、実在の軍隊、キャラクターデザインの意匠を一切使用せず、純粋な物理演算のグリッチ現象（めり込み解消による射出バグ）のアルゴリズム解説という技術的側面の特化再現に限定する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Unity / Unreal Engine physics breakdown diagrams
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_blender_cloth, local_silent_meta

## 再現手順
1. 1. Blenderヘッドレススクリプトで、雪景色を模した石壁と地面のプレーン、およびカプセル状の衝突判定を持つオリジナル・ロボットメッシュを生成する。
2. 2. ロボットに歩行アニメーションをベイクし、特定のフレームでRigid Body（ラグドール）へ切り替わるドライバとキーフレームを設定する。
3. 3. あえて腕の一部を壁の内部に深くめり込ませた状態で物理シミュレーションを開始し、衝突解消（Collisions Push-out）による瞬間的な高速ベクトル発生を検証する。
4. 4. ビューポート上にGeometry Nodesを用いたワイヤーフレームのカプセル図解と速度ベクトル（5m/s）のテキストインジケーターを合成してレンダリング出力する。
