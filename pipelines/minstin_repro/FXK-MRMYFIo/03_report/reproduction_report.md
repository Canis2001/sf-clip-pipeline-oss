# 再現検証レポート: 韓国の有名な廃校をゲームにしています (`FXK-MRMYFIo`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `abandoned_school_web_game_reproduction`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/FXK-MRMYFIo

## 技術要点
実在の廃校資料をベースに、AIメッシュ生成ツールとBlenderを組み合わせてウェブゲーム用のアセットを制作するワークフローの解説動画。キャラクターの頭部と体パーツの分割モデリング、および廊下の瓦礫の散乱配置をBlenderの手動編集で自然に構築している点が特徴。ローカルプロシージャルアダプタを用いて、完全にオリジナルな廃校空間とキャラクターアセットとして安全に再構築する。

- **抽出技術**: AI mesh generation workflow, modular character splitting, debris scattering and placement, web-ready asset optimization, horror corridor environment design
- **著作権回避・オリジナル設計**: 実在の特定の廃校や場所の名前、実在の衣装を完全に排除し、架空の「オールド・サイエンス・スクール（旧理科棟）」を舞台にしたオリジナルキャラクターと破損プロップを構築する。キャラクターは汎用的な防護服または私服風のオリジナルデザインとし、瓦礫や壁面はプロシージャルなコンクリート・テクスチャとモディファイアで安全に再現する。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\FXK-MRMYFIo\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/FXK-MRMYFIo/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/FXK-MRMYFIo/02_reproduction/verify_report.json`
- **所要時間**: `11.44s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.88s)
- Attempt 2: PASS (11.44s, 1080x1920, dur=2.0s)
