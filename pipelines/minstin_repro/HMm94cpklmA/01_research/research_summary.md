# リサーチ要約: 話題のMAGI-2をSeedance 2.5と比較してみた (`HMm94cpklmA`)

- **URL**: https://www.youtube.com/shorts/HMm94cpklmA
- **カテゴリ**: `AIx3D`
- **Technique Slug**: `ai_video_generation_comparison`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
AI動画生成モデルの品質や挙動を比較する検証動画の構成を、BlenderのヘッドレスPythonスクリプトで再現する。ローカルのプロシージャルメッシュおよびコンポジターアダプタを使用し、架空のマネキンキャラクターを用いて廊下や教室でのシュールな動きとカメラワークを構築する。著作権や商標を完全に回避したオリジナルアセットのみで、映像のレイアウトや比較演出を構造化してレンダリングする。

## 抽出技術
- AI video comparison workflow
- Procedural corridor generation
- Fisheye camera projection
- Multi-angle split layout

## Blender 構成要素
- **Modifiers**: Array, Solidify, Bevel
- **Shaders/Nodes**: Principled BSDF, Lens Distortion, Color Ramp
- **Sim/Rig**: Inverse Kinematics, Armature Rigging
- **Lighting/World**: 暗めの廊下を模したエリアライトと、窓からの青みがかった環境光によるローキーライティング
- **Camera**: 広角レンズ（フィッシュアイ効果付き）によるローアングルからの追従移動
- **Animation**: マネキンキャラクターによる不規則かつユーモラスな歩行・走行サイクル

## 著作権回避・オリジナル被写体計画
特定の制服や実在の学校空間を一切使用せず、幾何学的な木製・プラスチック製マネキンキャラクターと、グレーボックスで構築した無機質な廊下・教室セットを使用する。キャラクターの配置とコミカルな動作パターンのみを抽出し、著作権フリーの安全な構成で再現する。

> 実在の人物、制服、校舎デザイン、およびAIモデルの商標や固有のUI要素を一切排除し、純粋な構図・モーション・レイアウトの技術的検証のみに限定する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Seedance 2.5, MAGI-2
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_blender_cloth, local_silent_meta

## 再現手順
1. 1. ヘッドレスBlender（bpy）を初期化し、廊下と教室のプロシージャル・ジオメトリを構築する。
2. 2. 独自のリグを持つマネキンキャラクターを複数配置し、アニメーションとポーズを設定する。
3. 3. 広角レンズを設定したカメラを配置し、レンズ歪み効果（Fisheye）をコンポジターノードで適用する。
4. 4. 画面分割レイアウトを模したマルチビューポート環境を構築し、レンダリングを実行する。
