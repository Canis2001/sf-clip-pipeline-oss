# リサーチ要約: Blender3Dのパーティクルシステムで表現する鳥の群れ (`khG0mXiOUuE`)

- **URL**: https://www.youtube.com/shorts/khG0mXiOUuE
- **カテゴリ**: `technique`
- **Technique Slug**: `flock_of_birds_boids_particles`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
BlenderのパーティクルシステムとBoids物理演算を活用し、有機的な鳥の群れを効率的に表現するテクニック。ポーズブラシとシェイプキーを用いて羽ばたきアニメーションを作成した個体を複数用意し、コレクションとしてパーティクルに割り当てる。さらにタービュレンスフォースを加えることで、自然でダイナミックな群れの動きを構築する。

## 抽出技術
- Particle System
- Boids Physics
- Shape Keys
- Pose Brush
- Collection Instancing
- Force Fields (Turbulence)

## Blender 構成要素
- **Modifiers**: Shape Key Animation
- **Shaders/Nodes**: Principled BSDF
- **Sim/Rig**: Boids Particle Simulation, Turbulence Force Field
- **Lighting/World**: シンプルな3点ライティングとダークグラデーションのワールド背景
- **Camera**: 被写体を捉える固定カメラまたは緩やかなオービット
- **Animation**: シェイプキーによる羽の上下動ループアニメーションと、パーティクルによる群れの群行動

## 著作権回避・オリジナル被写体計画
著作権フリーのロープロファイルなオリジナル幾何学バードメッシュ（あるいはシンプルなローポリ鳥型プロキシ）を使用し、ポーズブラシとシェイプキーで羽ばたきアニメーションを自作する。商標や特定の実在鳥類の外観依存を避け、純粋なBoids挙動の美しさを検証するシーンに昇華させる。

> 特定のアニメーション作品や実在のAI生成キャラクター、商標権のあるキャラクターの形状は一切使用せず、Blender標準機能を用いたプロシージャル・オリジナル形状の群れ表現に完全に置き換える。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: AI Mesh Generator
- 使用アダプタ: local_procedural_mesh, local_silent_meta

## 再現手順
1. ローポリゴンのオリジナル鳥モデルを生成・配置し、ポーズブラシとシェイプキーで翼の上下アニメーション（キーフレーム）を設定する
2. アニメーションの開始タイミングが異なる複数の鳥モデルを1つのコレクションにまとめる
3. エミューターとなるスフィアメッシュを追加し、パーティクルシステムのレンダー設定で作成したコレクションを指定する
4. パーティクルのフィジックスを「Boids」に設定し、タービュレンスフォースを追加して自然な群れのうねりと動きを演出する
