# リサーチ要約: 低い縁石に触れた車が、空まで跳ねる理由 (`nfqz2lseckk`)

- **URL**: https://www.youtube.com/shorts/nfqz2lseckk
- **カテゴリ**: `technique`
- **Technique Slug**: `raycast_suspension_glitch_physics`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
オープンワールドゲーム等で一般的な「レークキャスト・サスペンション（簡易車高計測）」の仕組みと、縁石の角に接触した際のレイが急短縮することで発生する急激な跳ね上がり現象をBlenderのノードとジオメトリカルな図解で解説する技術ショートの再現。車体中央から下方に伸ばしたレイ（計測線）が縁石のエッジを跨ぐ瞬間のバネの挙動を、ワイヤーフレームとエミッシブなラインで視覚化する。ローカルプロシージャル表現により著作権リスクを完全に回避して構築。

## 抽出技術
- raycast_suspension_simulation
- wireframe_blueprint_overlay
- emissive_laser_line_gizmo
- procedural_curb_collision

## Blender 構成要素
- **Modifiers**: Geometry Nodes (Raycast Line & Spring Diagram), Solidify, Bevel
- **Shaders/Nodes**: Emission Shader, Transparent BSDF, Wireframe Node, Mix Shader
- **Sim/Rig**: G, e, o, m, e, t, r, y,  , N, o, d, e, s,  , R, a, y, c, a, s, t,  , N, o, d, e,  , &,  , D, r, i, v, e, r, -, b, a, s, e, d,  , S, p, r, i, n, g,  , C, o, m, p, r, e, s, s, i, o, n,  , A, n, i, m, a, t, i, o, n
- **Lighting/World**: Three-point neutral studio setup combined with bright directional sunlight and deep blue sky background gradient.
- **Camera**: Locked low-angle tracking shot parallel to the vehicle body, transitioning to a stylized blueprint sectional view.
- **Animation**: Keyframed vehicle forward motion, sudden upward vertical translation triggered by ray length reduction, spring compression scaling.

## 著作権回避・オリジナル被写体計画
実在のゲームや車種の形状を一切使用せず、完全にオリジナルのローポリゴンなキュービックカー（青緑色の直方体ベースのボディ）と無機質なコンクリート製縁石ブロックを配置。内部のサスペンション構造はオリジナルデザインの幾何学的ワイヤーフレームと発光する黄色いバネ・レイのインジケーターで表現する。

> 実在の自動車メーカー名、車種、特定のゲームタイトル（GTA等）のモデルやアセットは一切使用せず、完全に架空のローポリスタイルと技術解説用の汎用ダイアグラム表現に置き換えて著作権・商標権を完全に回避する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Game Engine Physics Debugger, Custom Raycast Suspension Visualizer
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. Blender 5.3のヘッドレスPython(bpy)環境で、ローポリゴンのオリジナルボックスカーと縁石付き道路メッシュを生成する。
2. Geometry Nodesを使用して、車体底面から下向きに伸びるレイキャスト（光線）と、接触位置の高さに応じたスプリングの伸縮アニメーションを構築する。
3. 車体が縁石のエッジに差し掛かった瞬間にレイの長さが急激に短くなり、それに伴って車体が垂直方向に強く押し上げられる挙動をキーフレームまたはドライバーで設定する。
4. 解説用の断面図ビュー（ワイヤーフレーム表示およびエミッシブなインジケーターライン）をコンポジットとマテリアル切り替えで合成し、ショート動画用の縦長構図でレンダリングする。
