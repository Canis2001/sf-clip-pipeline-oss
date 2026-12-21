# リサーチ要約: どうぶつの森の夜は、なぜ電源を切っても進むのか (`IqQW64imw1M`)

- **URL**: https://www.youtube.com/shorts/IqQW64imw1M
- **カテゴリ**: `technique`
- **Technique Slug**: `retro_game_diorama_lookdev`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
本動画は、レトロゲームのハードウェア基板構造と、ローポリゴンで構築された牧歌的な村の風景を行き来しながら背景解説を行う演出が特徴です。BlenderのEeveeレンダーを活用し、低解像度なテクスチャとフラットな陰影を組み合わせることで、初代家庭用ゲーム機の質感を再現しています。さらに、時間経過によるライティングの切り替えとプロシージャルな草花の配置により、ゲームの内部機構とワールド表現を直感的に視覚化しています。

## 抽出技術
- Retro Game Aesthetic
- Low-Poly Diorama
- Hardware PCB Modeling
- Day-Night Cycle Lighting
- Geometry Nodes Grass Scattering

## Blender 構成要素
- **Modifiers**: Geometry Nodes (Grass Scattering), Decimate (Low-Poly Look), Solidify (Cartridge casing)
- **Shaders/Nodes**: Diffuse BSDF with Nearest Filtering, Emission Shader for Moon and Lights, Principled BSDF for PCB and Metallic Pins
- **Sim/Rig**: Static scene with solar-system style sun/moon rotation, Camera dolly animation tracking the village and PCB
- **Lighting/World**: Eevee engine, World background color gradient for sky, directional sun light mixed with low-intensity ambient light for night scenes.
- **Camera**: Smooth dolly forward through low-poly terrain, cutting to a macro top-down shot of a stylized green circuit board with coin cell battery.
- **Animation**: Sun and moon rotation along a circular path, time-lapse color transition from sunset/day to deep night.

## 著作権回避・オリジナル被写体計画
著作権を完全に回避するため、任天堂やどうぶつの森のキャラクター・ロゴ・固有名詞は一切使用しません。代わりに、架空のレトロミニチュア世界として「緑豊かな丘陵地帯の自作ミニチュア村」と「汎用的な緑色のレトロカートリッジ型基板（コイン電池とICチップ配置）」をモデリングし、同様のカメラワークとライティング変化で技術解説シーンを構築します。

> 商標権および著作権を遵守するため、既存のゲームタイトル、キャラクター、企業ロゴ、特定のハードウェア名称は排除し、一般的な「レトロな基板構造」と「ローポリゴンの村の情景」という抽象的な技術・美術スタイルのみを再構築します。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Video Editing Software, Text-to-Speech / Voiceover Tool
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. 1. Blenderでローポリゴンの地面、家、低解像度の木々を配置した牧歌的な村のシーンを作成する。
2. 2. Geometry Nodesを使用して、地面に低ポリゴンの草を大量にインスタンス配置する。
3. 3. シーン2として、緑色の基板ベースの上にコイン電池、黒いICチップ、金色の端子を配置した架空のカートリッジ内部モデルを作成する。
4. 4. Eeveeレンダー設定でテクスチャの補間を「Closest」にし、太陽と月の回転アニメーションおよび時間帯によるスカイカラーの変化を設定してレンダリングする。
