# リサーチ要約: 昔のゲームの鏡の正体 (`XIITGyrlf04`)

- **URL**: https://www.youtube.com/shorts/XIITGyrlf04
- **カテゴリ**: `technique`
- **Technique Slug**: `retro_game_mirror_portal`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
古い3Dゲームやオープンワールドにおける「鏡」の軽量な実装トリックを解説する動画。実際の鏡面反射計算ではなく、壁の向こうに左右反転した同一の部屋（ポータル構造）を配置し、同期したクローンキャラクターを動かすことでメモリ負荷を軽減する技術を再現する。Blenderのリンク複製とアニメーション反転制御によって、この古典的なトリックを現代のビューポートおよびヘッドレスレンダリングで可視化する。

## 抽出技術
- Portal Rendering Simulation
- Room Mirroring Trick
- Linked Duplication
- Coordinate Inversion Animation
- Retro Game Optimization Technique

## Blender 構成要素
- **Modifiers**: Mirror Modifier, Array Modifier
- **Shaders/Nodes**: Principled BSDF, Transparent BSDF, Mix Shader
- **Sim/Rig**: Copy Location Constraint, Copy Rotation Constraint
- **Lighting/World**: Warm indoor chandelier point lights combined with cool exterior window light, creating a classic vintage cafe atmosphere.
- **Camera**: Dynamic dolly and top-down orthographic transition showcasing the double-room portal layout.
- **Animation**: Synchronized character movement with mirrored X-axis translation and flipped face normals for retro illusion.

## 著作権回避・オリジナル被写体計画
実在の人物や商用ゲームのキャラクター（マリオ等）を一切使用せず、完全にオリジナルデザインの「ヴィンテージ調カフェルーム」と「クラシックな給仕スタッフ（ウェーター・ロボット）」をスクリプトでプロシージャル生成する。部屋の壁を一部開口させ、もう一つの反転ルームと連動するポータル構造を構築する。

> ゲームキャラクターや特定のIP資産の意匠は一切使用しない。一般的なレトロゲームの最適化手法（ポータル方式の鏡の偽装）という技術的コンセプトのみを抽出し、オリジナルモデルで完全に再構築する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: None
- 使用アダプタ: local_procedural_mesh, local_silent_meta

## 再現手順
1. Blender 5.3のヘッドレススクリプト(bpy)を実行し、基準となるカフェの部屋メッシュを構築する。
2. 部屋のX軸反対側に同一のレイアウトを持つ『反転した部屋』を複製・配置し、ポータル（窓としての鏡枠）を設置する。
3. メインキャラクター（給仕スタッフ）のモーションデータを読み込み、反転ルーム側にX軸反転したクローンキャラクターを配置・同期させる。
4. カメラをメインルーム内部からトップダウンの俯瞰視点へ遷移させ、鏡の裏側の秘密（2つの部屋が存在する構造）を視覚的に明らかにするアニメーションをレンダリングする。
