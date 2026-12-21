# リサーチ要約: FPSで頭しか見えない敵に撃たれる本当の理由 (`oq7_Dc-bEeY`)

- **URL**: https://www.youtube.com/shorts/oq7_Dc-bEeY
- **カテゴリ**: `breakdown`
- **Technique Slug**: `fps_headshot_mechanics_breakdown`
- **解析モデル**: `gemini-2.5-flash`
- **元動画取得**: `True` / **参照フレーム**: `4` 枚 / **字幕**: `True`

## 要約
FPSゲームにおける「カメラ位置起点の弾道計算（目線発射）」と、物理的な銃口位置のギャップに関する解説アニメーションをBlenderのノードとジオメトリで再現する。キャラクターの半透明化（Xray X-Rayシェーダー）、弾道のビーム描画、そして壁の向こうから目線を起点に弾が飛ぶ様子を視覚化する。プロシージャルなコンクリート壁や標的ターゲットを配置し、技術的な仕組みを分かりやすく分解表現する。

## 抽出技術
- Xray Wireframe Lookdev
- Procedural Laser Beam
- Camera-based Raycasting Visualization
- Concrete Wall Modifiers
- Annotation Callouts

## Blender 構成要素
- **Modifiers**: Array, Solidify, Bevel
- **Shaders/Nodes**: Fresnel, Emission, Transparent BSDF, Layer Weight
- **Sim/Rig**: Armature basic constraints, Custom empty tracker for eye target
- **Lighting/World**: Soft sun light with overcast HDRI, neutral ambient occlusion for technical schematic feel
- **Camera**: Locked orbit shot slowly panning around the tactical cover barrier to reveal the skeleton/ghost mesh
- **Animation**: Keyframed laser beam pulse emission and material alpha transition from opaque to ghost x-ray view

## 著作権回避・オリジナル被写体計画
特定の版権キャラクターや実在の軍事部隊衣装を一切使わず、シンプルな幾何学マネキン（シリンダー・キューブベースのローカライズド・タクティカルフィギュア）とコンクリートブロック風のプロシージャル壁面モデルを使用して、メカニクス解説シーンを完全にクリーンに構築する。

> 既存の特定のゲームタイトル（PUBG, Apex Legends, EFT等）のキャラクターモデル、アセット、固有UI、フォントを一切使用せず、純粋な3D技術解説用インフォグラフィックとしての構造のみをゼロから自社制作する。

## 外部ツール・ローカル代替アダプタ
- 検出外部ツール: Game Engine Capture, Video Editing Overlays
- 使用アダプタ: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 再現手順
1. Blender 5.3をヘッドレス起動し、ベースグリッドとコンクリート壁（Array+Solidify）をプロシージャル生成する。
2. オリジナルマネキンキャラクターにFresnelとEmissionを組み合わせたホログラフィック・Xレイ風半透明マテリアルを適用する。
3. キャラクターの目の位置（Camera/Eye Empty）からターゲットの的へ向けて発光するレーザービーム（Emission Shader付きシリンダー）を配置する。
4. コンポジターでブルームとレンズエフェクトを適用し、カメラをオービットアニメーションさせて360度から仕組みがわかる映像としてレンダリング出力する。
