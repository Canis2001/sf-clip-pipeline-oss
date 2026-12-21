# リサーチ要約: 昔のゲームの学校、明るい廊下がなぜか不安になる理由 (`K3gzwm-rBPo`)

- **URL**: https://www.youtube.com/shorts/K3gzwm-rBPo
- **カテゴリ**: `technique`
- **Technique Slug**: `liminal_space_corridor_lookdev`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
ノスタルジックかつ不気味なリミナルスペース特有の雰囲気を、Blenderのプロシージャルテクスチャとカスタムシェーダーで再現する手法。窓からの強い日光が床に作る規則的な影と、くすんだ壁面のマテリアルが心理的な不安感を煽る演出を生み出す。カメラの低速な直線移動と狭めの画角により、閉塞感と奥行きを強調している。

## 抽出技術
- procedural_stains_shader
- sun_shadow_geometry
- liminal_space_composition
- retro_game_color_grading

## Blender 構成要素
- **Modifiers**: Array, Solidify, Bevel
- **Shaders/Nodes**: Principled BSDF, ColorRamp, Noise Texture, Voronoi Texture, Ambient Occlusion
- **Sim/Rig**: Camera Path Constraint
- **Lighting/World**: 高角度からのシャープなサンライト（Area/Sun灯）と、環境光としての淡いスカイブルーのワールド背景。被写界深度による奥行きの強調。
- **Camera**: 廊下の中心軸に沿った一定速度のドリーイン、わずかな手ブレ風ノイズを付加
- **Animation**: カメラ位置のZ軸移動と、カーテンの微小な揺らぎ（シェイプキーまたはクロスシミュレーション）

## 著作権回避・オリジナル被写体計画
特定の学校や既存ゲームのIPを一切排除し、完全に架空のコンクリート造りの閉鎖空間（オリジナル・リミナルスペース）を構築する。並んだ扉、単色の壁、等間隔の窓と床の木目／リノリウム風テクスチャはすべてBlenderのノードでプロシージャル生成し、著作権リスクを完全に回避する。

> 実在のゲーム、アニメ、学校建築、固有名詞の意匠は一切コピーせず、リミナルスペースが持つ一般的な心理的演出手法（光のコントラスト、単調な構造の連続性）のみを技術的に再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: AI Upscaler, Video Editor
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. Pythonスクリプトで廊下のベースメッシュ（床・壁・天井・等間隔の扉）をArrayモディファイアを用いて自動生成する。
2. 壁面と床面にノイズテクスチャとカラーランプを組み合わせた汚れ・劣化表現（プロシージャル・ウェザリング）のシェーダーを適用する。
3. 窓の角度に合わせてSunライトを配置し、床に強い影のストライプが落ちるようにライティングを調整する。
4. コンポジターノードで微量のレンズ歪み、ブルーム、レトロゲーム風のカラーバランス調整を行い、不気味な空気感を仕上げる。
