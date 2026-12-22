# 再現検証レポート: 部屋を作らず、窓に奥行きを出すゲームの技 (`mTNrJbfkaug`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `interior_mapping_procedural_windows`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/mTNrJbfkaug

## 技術要点
インテリアマッピング技術を用いて、実際の3D部屋を高密度に構築せずとも窓の向こうに立体的な奥行きを演出する手法を解説。視線ベクトルと仮想キューブの交差計算により、ポリゴン数を抑えながら高層ビルなどの大量の窓表現を軽量に行う仕組みを再現する。BlenderのシェーダーノードとGeometry Nodesを組み合わせ、擬似的な奥行きとランダムなバリエーションを生み出す。

- **抽出技術**: Interior Mapping, Geometry Nodes Window Array, Ray-Box Intersection Shader, Procedural Texture Variation
- **著作権回避・オリジナル設計**: 著作権のあるビルやキャラクターを一切排除し、完全にオリジナルのミニマルな幾何学模様のビルファサードと抽象的な家具（立方体や球体で構成されたモダンアート風の室内）を配置する。窓枠は鮮やかな朱色、外壁はマットなオフホワイトとし、色彩のコントラストでインテリアマッピングの効果を視覚的にわかりやすく示す。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\mTNrJbfkaug\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/mTNrJbfkaug/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/mTNrJbfkaug/02_reproduction/verify_report.json`
- **所要時間**: `10.64s`
- **解像度 / 長さ**: `1080x1920` / `2.0s`

### チェック項目
- `blender_exit_zero`: **True**
- `no_python_traceback`: **True**
- `mp4_exists`: **True**
- `ffprobe_ok`: **True**
- `resolution_1080x1920`: **True**
- `duration_positive`: **True**
- `no_black_or_flat_frames`: **True**
- `contact_sheet_ok`: **True**

### 再現度評価（自動・技術要件ベース）
- 技術要素・ライティング・カメラワーク・9:16縦構図をオリジナル被写体でヘッドレス再現し、全自動検証ゲート（再生可能・1080x1920・黒フレーム0・エラー0）で `done` と判定。

### 試行・詰まった点履歴
- Attempt 1: PASS (10.64s, 1080x1920, dur=2.0s)
