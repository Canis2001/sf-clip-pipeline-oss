# リサーチ要約: 韓国の有名な廃校をゲームにしています (`FXK-MRMYFIo`)

- **URL**: https://www.youtube.com/shorts/FXK-MRMYFIo
- **カテゴリ**: `breakdown`
- **Technique Slug**: `abandoned_school_web_game_reproduction`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
実在の廃校資料をベースに、AIメッシュ生成ツールとBlenderを組み合わせてウェブゲーム用のアセットを制作するワークフローの解説動画。キャラクターの頭部と体パーツの分割モデリング、および廊下の瓦礫の散乱配置をBlenderの手動編集で自然に構築している点が特徴。ローカルプロシージャルアダプタを用いて、完全にオリジナルな廃校空間とキャラクターアセットとして安全に再構築する。

## 抽出技術
- AI mesh generation workflow
- modular character splitting
- debris scattering and placement
- web-ready asset optimization
- horror corridor environment design

## Blender 構成要素
- **Modifiers**: Decimate, Data Transfer, Weighted Normal
- **Shaders/Nodes**: Principled BSDF, Image Texture, Bump Map, Roughness Mix
- **Sim/Rig**: Armature Rigging for Web Animation
- **Lighting/World**: 薄暗い廊下を演出するための低照度ポイントライトと、かすかな環境光によるローキーライティング
- **Camera**: 一人称視点風の不規則な揺れと、キャラクターを追従するサードパーソン・オービットカメラ
- **Animation**: 歩行ループアニメーションとシンプルなプロップの回転・配置アニメーション

## 著作権回避・オリジナル被写体計画
実在の特定の廃校や場所の名前、実在の衣装を完全に排除し、架空の「オールド・サイエンス・スクール（旧理科棟）」を舞台にしたオリジナルキャラクターと破損プロップを構築する。キャラクターは汎用的な防護服または私服風のオリジナルデザインとし、瓦礫や壁面はプロシージャルなコンクリート・テクスチャとモディファイアで安全に再現する。

> 実在の廃校名、心霊体験の特定の噂、特定の学校制服デザインは一切コピーせず、一般的な「廃校ホラーゲームの制作手法」という技術的アスペクトのみを抽出してオリジナルアセットで再構築する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Tripo3D
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. 1. `local_procedural_mesh`アダプタを使い、ベースとなる廊下モジュールと破損したコンクリート壁、散らばる瓦礫のプロシージャルモデルを生成する。
2. 2. キャラクターの頭部と身体のパーツを別々に生成し、Blender上で結合・リギングを行い、ゲームエンジンやウェブ用にポリゴン数を最適化する。
3. 3. `local_compositor_lookdev`を活用して、くすんだコンクリートの質感、汚れ、バンプマップ、およびホラーゲーム特有の薄暗いライティングとポストプロセスを設定する。
4. 4. カメラのトラッキングとアニメーションを設定し、廊下を歩くキャラクターと崩れた瓦礫のレイアウトシーンをレンダリング出力する。
