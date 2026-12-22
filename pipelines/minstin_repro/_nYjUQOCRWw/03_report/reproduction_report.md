# 再現検証レポート: Blender3dで80年代シティポップ風の3Dシーンを作って見ました。 (`_nYjUQOCRWw`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `city_pop_curved_road_scene`
- **解析モデル**: `gemini-4-hydrogen` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/_nYjUQOCRWw

## 技術要点
カーブに沿って湾曲する道路メッシュをSpinツール等で構築し、その周辺にヤシの木やトロピカルな植生、白壁に赤瓦屋根の異国風建築を配置する80年代シティポップ風3Dシーンの制作フローです。強い太陽光と青空（Nishita Sky等）によるコントラストのあるライティングと、散乱光（大気・ブルーム）を組み合わせることで、エモくノスタルジックな夏の空気感を演出しています。

- **抽出技術**: カーブ・スピンによる湾曲道路モデリング, トロピカル植生（ヤシの木・低木）の配置, 白壁・赤瓦のスパニッシュ/リゾート風建築, 高コントラストな太陽光と散乱光ライティング
- **著作権回避・オリジナル設計**: 著作権や実在の特定施設に依存しないオリジナルのリゾート沿岸シーンとして、湾曲したアスファルト道路と歩道、白い漆喰壁とテラコッタ瓦の時計塔風パビリオン、プロシージャル生成したヤシの木と南国低木を配置し、80年代シティポップ風の鮮やかな青空と散乱光で仕上げる。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\_nYjUQOCRWw\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/_nYjUQOCRWw/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/_nYjUQOCRWw/02_reproduction/verify_report.json`
- **所要時間**: `9.71s`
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
- Attempt 1: PASS (9.71s, 1080x1920, dur=2.0s)
