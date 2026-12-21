# リサーチ要約: Blender3D Rigging Technique: Driver Utilization (`JoJH_Y2kHSw`)

- **URL**: https://www.youtube.com/shorts/JoJH_Y2kHSw
- **カテゴリ**: `technique`
- **Technique Slug**: `mechanical_bone_drivers`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
単一のコントロールボーンの移動量に対して複数のメカニカルパーツが連動して回転する複雑な動きを、Blenderのドライバー機能を用いて効率的に構築するテクニックです。ワールドZ軸の変位をターゲットとして、ドライバーの数値係数（マイナス値やウェイト）やリミットロテーションを調整することで、精巧な機械的リンケージアニメーションを実現します。

## 抽出技術
- Bone Drivers
- Mechanical Rigging
- Constraint Integration
- Transform Channels
- Procedural Linkage

## Blender 構成要素
- **Modifiers**: Armature
- **Shaders/Nodes**: Principled BSDF, Metallic Roughness Setup
- **Sim/Rig**: Custom Bone Drivers, Limit Rotation Constraint, Parent-Child Hierarchy
- **Lighting/World**: 3-point studio lighting with a neutral gray background to highlight mechanical forms.
- **Camera**: Static framing with slight orbit to inspect mechanical interlocking parts.
- **Animation**: Linear vertical motion of control bone mapped via expression drivers to multi-axis rotational output.

## 著作権回避・オリジナル被写体計画
著作権フリーの独自デザインによる「多関節シリンダー機構を持つ工業用ローボティック・ピストンタワー」をプロシージャルに生成し、中央のマスターコントロールボーンの上下動に追従して周囲の4つの独立したジョイントが連動回転する仕組みを再現する。

> 既存の特定のロボットやIP（ガンダムや映画メカ等）の形状を一切模倣せず、純粋な機械的リギング・ドライバー構築の数学的ロジックとワークフローのみをオリジナル形状で再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: なし
- 使用アダプタ: local_procedural_mesh

## 再現手順
1. コントロール用ボーンと4つの連動用メカニカルボーンを含むアーマチュア構造を構築する。
2. 連動用ボーンのローカルX軸回転に対してPython式ドライバーを追加し、ターゲットをコントロールボーンのワールドZ軸位置に設定する。
3. ドライバーの係数をマイナス値に設定し、ウェイトや変数を調整して回転方向と速度を同期させる。
4. リミットロテーションコンストレイントを追加して機械的な可動範囲を制限し、アニメーションをベイクして完走させる。
