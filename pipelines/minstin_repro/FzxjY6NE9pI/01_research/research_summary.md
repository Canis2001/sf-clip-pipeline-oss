# リサーチ要約: 昔の日本映画が緑に見える理由 (`FzxjY6NE9pI`)

- **URL**: https://www.youtube.com/shorts/FzxjY6NE9pI
- **カテゴリ**: `technique`
- **Technique Slug**: `fluorescent_green_film_look`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
蛍光灯特有のスペクトル（水銀の緑色のピーク）が古いフィルムや感光に与える影響を、Blenderのコンポジターと色温度調整ノードで再現する技術解説動画です。室内の暖色系照明から冷たい蛍光灯の緑がかる環境へのスイッチングや、フィルムグレインを組み合わせたルックデヴ手法が特徴です。多様なライティング環境による色味の変化を比較するマルチアングル演出を含みます。

## 抽出技術
- 蛍光灯の緑色スペクトル再現
- カラーコンポジットと色温度シフト
- レトロインテリアのモデリングと配置
- フィルムグレイン・露出エフェクト
- マルチアングル・比較グリッド演出

## Blender 構成要素
- **Modifiers**: Solidify, Bevel, Array
- **Shaders/Nodes**: Principled BSDF, Hue/Saturation/Value, Color Ramp, Emission Shader (Green Mercury Peak)
- **Sim/Rig**: Camera Orbit Rig
- **Lighting/World**: Point lights for tungsten bulbs, large overhead flat emission planes for fluorescent circular lights, World shader with soft ambient bounce.
- **Camera**: Fixed low-angle interior composition with smooth transition cuts and split-screen comparison.
- **Animation**: Switching light source emission color from warm 2700K to mercury-spiked green fluorescent 5000K.

## 著作権回避・オリジナル被写体計画
著作権フリーのオリジナルデザインによる「和風テイストのローポリ室内セット（丸形ローテーブル、座布団、天井照明、チェスト）」を構築し、照明の色温度切替による「緑かぶり現象」の技術的検証を行います。既存のキャラクターやIPは一切使用せず、純粋な物理・光学表現の解説シーンとして構成します。

> 実在の映画作品、アニメ、店舗ロゴ等の意匠は一切使用しない。純粋に蛍光灯の水銀スペクトルによるカラーシフトという物理現象およびBlenderでのコンポジット手法のみを再現する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: None
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. 1. ローポリゴンで和室空間（床、畳、壁、ローテーブル、天井灯）を構築する。
2. 2. シーン内のライトをタングステン電球の暖色（2700K）から、水銀スペクトルを模した緑色の強い蛍光灯（5000K+Green Tint）へ切り替えるアニメーションを設定する。
3. 3. コンポジターノードでHue/SaturationとColor Rampを調整し、フィルム特有の緑かぶりとレトロな質感を付与する。
4. 4. 4分割の比較画面やカットシーンを配置し、スクリプトで自動レンダリングを完走させる。
