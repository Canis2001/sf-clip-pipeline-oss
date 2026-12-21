# 再現検証レポート: どうぶつの森の夜は、なぜ電源を切っても進むのか (`IqQW64imw1M`)

- **ステータス**: `done`
- **試行回数**: 1 / 3
- **Technique Slug**: `retro_game_diorama_lookdev`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/IqQW64imw1M

## 技術要点
本動画は、レトロゲームのハードウェア基板構造と、ローポリゴンで構築された牧歌的な村の風景を行き来しながら背景解説を行う演出が特徴です。BlenderのEeveeレンダーを活用し、低解像度なテクスチャとフラットな陰影を組み合わせることで、初代家庭用ゲーム機の質感を再現しています。さらに、時間経過によるライティングの切り替えとプロシージャルな草花の配置により、ゲームの内部機構とワールド表現を直感的に視覚化しています。

- **抽出技術**: Retro Game Aesthetic, Low-Poly Diorama, Hardware PCB Modeling, Day-Night Cycle Lighting, Geometry Nodes Grass Scattering
- **著作権回避・オリジナル設計**: 著作権を完全に回避するため、任天堂やどうぶつの森のキャラクター・ロゴ・固有名詞は一切使用しません。代わりに、架空のレトロミニチュア世界として「緑豊かな丘陵地帯の自作ミニチュア村」と「汎用的な緑色のレトロカートリッジ型基板（コイン電池とICチップ配置）」をモデリングし、同様のカメラワークとライティング変化で技術解説シーンを構築します。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\IqQW64imw1M\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/IqQW64imw1M/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/IqQW64imw1M/02_reproduction/verify_report.json`
- **所要時間**: `11.29s`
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
- Attempt 1: PASS (11.29s, 1080x1920, dur=2.0s)
