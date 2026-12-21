# 再現検証レポート: ぎこちないゲームの動きを、AIはどこまで実写っぽくできる？ (`76LMlmnKbVY`)

- **ステータス**: `done`
- **試行回数**: 2 / 3
- **Technique Slug**: `ai_gameplay_to_liveaction_vignette`
- **解析モデル**: `gemini-2.5-flash` / **生成モデル**: `gemini-2.5-flash`
- **元動画URL**: https://www.youtube.com/shorts/76LMlmnKbVY

## 技術要点
ゲームエンジンのローポリ・無機質なアニメーションとプロトタイプ背景をベースに、AI動画変換ツールとコンポジット技術を組み合わせて実写映画のような質感へと昇華させる手法を解説しています。Blender内では、構図やライティング、被写体のレイアウトを設計し、リファレンス用のプレビューアニメーションとして構築します。最終的に、レンズ歪みやビネット、色調補正を加えることで、疑似的な実写POV映像への変換基盤を作成します。

- **抽出技術**: ゲームプレイプレビューの活用, POVカメラアングル構築, プロシージャル廊下・教室モデリング, ビネット・レンズディストーション合成, マルチキャラクター配置設計
- **著作権回避・オリジナル設計**: 著作権を完全に回避するため、実在の学校やキャラクター、既存のゲームアセットは一切使用しません。代わりに、無機質な木製マネキン人形（オリジナルプロシージャルモデル）を主人公およびモブとして配置し、幾何学的な近代建築風の廊下・教室セットを構築します。アニメーションの動きの硬さやぎこちなさをあえて残し、AI変換前のベース素材としての「ゲームプロトタイプ風3Dシーン」を完全に自社製アセットで再現します。
- **ローカル代替アダプタ**: local_procedural_mesh, local_compositor_lookdev, local_silent_meta

## 検証結果
- **MP4**: `C:\Users\Z4-U9\Shared\minstin_shorts_campaign\renders\76LMlmnKbVY\repro_9x16.mp4`
- **コンタクトシート**: `pipelines/minstin_repro/76LMlmnKbVY/02_reproduction/contact_sheet.png`
- **検証JSON**: `pipelines/minstin_repro/76LMlmnKbVY/02_reproduction/verify_report.json`
- **所要時間**: `9.98s`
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
- Attempt 1: FAIL checks=['blender_exit_zero', 'no_python_traceback', 'mp4_exists', 'ffprobe_ok', 'resolution_1080x1920', 'duration_positive', 'no_black_or_flat_frames'] (1.74s)
- Attempt 2: PASS (9.98s, 1080x1920, dur=2.0s)
