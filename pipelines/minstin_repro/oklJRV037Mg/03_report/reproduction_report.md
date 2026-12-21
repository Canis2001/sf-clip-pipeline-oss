# 再現検証レポート: Blender 3Dでリアルなソウル鍾路をつくる (`oklJRV037Mg`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `procedural_urban_alley`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/oklJRV037Mg

## 技術要点
実在の路地裏の写真をリファレンスに、看板や自動販売機、段ボールなどのオブジェクトをモデリングして配置し、リアルな都市の小路シーンを構築する手法。足りない部分は追加素材で補完し、猫などの生き物を配置することで画面にロマンチックなライブ感を加える。Blenderのオブジェクト配置とライティング、質感を活かした環境アート制作のワークフロー。

- **抽出技術**: 環境プロップ配置, フォトリアルシェーディング, アセットブレンディング, カメラワーク演出
- **著作権回避・オリジナル設計**: 特定の地名や実在店舗の看板・ロゴを完全に排除し、架空の「ネオン街の路地裏・夜市風の小路」をオリジナルで構築する。段ボール、自動販売機、配電ボックスなどのプロップは手続き型モデルやジェネリックな形状で代替し、ライティングとタイルの質感を重視して寂れた路地のロマンチックな雰囲気を再現する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\oklJRV037Mg\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/oklJRV037Mg/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/oklJRV037Mg/02_reproduction/verify_report.json`
- **所要時間**: `11.23s`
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
- Attempt 1: PASS (11.23s, 1080x1920, dur=2.0s)
