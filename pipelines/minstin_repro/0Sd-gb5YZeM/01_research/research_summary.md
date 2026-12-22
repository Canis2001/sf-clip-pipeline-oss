# リサーチ要約: Newjeans ハニのダンスを3Dで作り (`0Sd-gb5YZeM`)

- **URL**: https://www.youtube.com/shorts/0Sd-gb5YZeM
- **カテゴリ**: `AIx3D`
- **Technique Slug**: `dance_mocap_cloth_simulation`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
AIモーションキャプチャで生成したダンスアニメーションを外部ツールと連携して足元のスライドや不自然さを修正し、クロスシミュレーションで衣装を作成するワークフロー。足裏の接地固定や補間処理を施し、布地の質感をテクスチャで詳細に表現している。最終的なルックデブとレンダリングはBlender環境を用いて統合する。

## 抽出技術
- motion_capture
- foot_locking
- cloth_simulation
- texture_baking
- look_development

## Blender 構成要素
- **Modifiers**: Cloth, Armature, Solidify, Subdivision Surface
- **Shaders/Nodes**: Principled BSDF, Bump, Noise Texture, Color Ramp
- **Sim/Rig**: Cloth Simulation, Inverse Kinematics (IK), Armature Deform
- **Lighting/World**: 3点スタジオライティング（キーライト、フィルライト、リムライト）とニュートラルなダークグレーのワールド背景
- **Camera**: 被写体を捉える安定したミディアムショットの固定カメラ
- **Animation**: AI生成およびクリーンアップされた24fpsのダンスモーション

## 著作権回避・オリジナル被写体計画
特定のアイドルや実在人物の容姿・衣装デザインを一切使用せず、標準的なサイバーパンク風のマネキンキャラクターと手続き型のデニム風セットアップ衣装を用いてダンスモーションとクロスシミュレーションの技術を完全に再現する。

> 特定のアーティスト名、楽曲、衣装の形状、および実在の商標ロゴや著作権物は完全に除外。モーションの構造、足裏の接地補正技術、およびクロスシミュレーションのワークフローのみを抽象化してオリジナルアセットで構築する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Move AI, Cascadeur, Marvelous Designer, Substance Painter
- 使用アダプタ: local_procedural_mesh, local_blender_cloth, local_compositor_lookdev

## 再現手順
1. 1. ローカルプロシージャルメッシュまたは基本アバターを用意し、アーマチュアをセットアップする。
2. 2. ダンスアニメーションを適用し、足裏の接地部分にコンストレイントやIKを設定して滑りを補正する。
3. 3. local_blender_clothアダプタを使用して、アバターに追従する衣服のクロスシミュレーションを実行する。
4. 4. プロシージャルなデニム風シェーダーとバンプマップを適用し、Blenderのコンポジターでルックデブを仕上げてレンダリングする。
