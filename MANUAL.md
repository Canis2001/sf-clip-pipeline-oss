# 宇宙艦シーン制作パイプライン 操作マニュアル

最終更新 2026-12-17。置き場所は `C:\Users\Public\cgi_recon`（OpenClaw が別の Windows ユーザー z4-u9 で動くため、全ユーザーが読める Public に置いている）。

## 1. 役割

| 役 | 担当 | やること |
| --- | --- | --- |
| 発注・最終確認 | 発注者 | 演出の注文、★の段階での OK / やり直し |
| 監督 | OpenClaw | ショットリスト（絵コンテ）を書く、プレビューと構図レポートを見て直す |
| 道具作り | Claude | Blender スクリプト、判定ツール、手順書を作る・直す |
| デザイン画 | Nano Banana 3（AI Studio の Web 画面） | 艦の立ち絵（4方向）を描く |
| 本番レンダリング | Colab（段階6で整備予定） | 高解像度の連番画像を描く |

## 2. 入口はひとつ：pipeline.ps1

    powershell -ExecutionPolicy Bypass -File C:\Users\Public\cgi_recon\pipeline.ps1 <コマンド> [オプション]

| コマンド | 段階 | 例 |
| --- | --- | --- |
| `blocking` | 1 動き | `pipeline.ps1 blocking -Shotlist runs\director\shotlist_v2.json -Out runs\director\v2` |
| `designs` | 2 デザイン画の取り込み | `pipeline.ps1 designs -Chat "Retro Space Battleship Mecha Design" -Out design\sheets` |
| `track` | 参考動画から動きを写す（試作） | `pipeline.ps1 track -Src clips\clip.mp4 -Tags clips\tags.json -Out runs\clip1` |
| `selftest` | 道具の健康診断 | `pipeline.ps1 selftest` → 最後に `all_match=True` が出れば正常 |

`-Scale 0.5`（既定）はプレビューを半分の解像度で描く。`-NoRender` はシーンと構図レポートだけ作って描画しない（速い）。

## 3. 段階1：動き（ショットリスト → Blender）

1. 監督が `shotlist.json` を書く。書式は `stage1_motion\README_shotlist.md`、見本は `stage1_motion\shotlist_example.json`。
2. `pipeline.ps1 blocking` を実行（10秒・240フレームで約1〜2分）。
3. 出力フォルダで確認：
   - `framing_report.json` … カットごとに各艦が映っている割合 `on_screen` と大きさ `size_avg`。目安は両方の艦が 0.8 以上映り、主役が 0.15 以上。
   - `review_contact.jpg` … 1秒ごとの静止画一覧。`review.mp4` … 灰色の仮形状プレビュー。
   - `stage1_blocking.blend` … Blender で開いて手で直すこともできる。
4. 監督が直して版を上げる（v2, v3…）。最後に 発注者が `review.mp4` を見て OK を出す。

OpenClaw に監督をさせる時の頼み方の見本：`openclaw_director_task.txt`。実行は

    openclaw agent --agent main --session-key agent:main:director --thinking medium --timeout 900 --message-file C:\Users\Public\cgi_recon\openclaw_director_task.txt

## 4. 段階2：艦のデザイン画（AI Studio の Web 画面）

1. Chrome（ULTRA でログイン済みの方）で `https://aistudio.google.com/prompts/new_chat?model=gemini-nano-banana-3` を開く。
2. 指示文の書き方：「1970年代のセルアニメのメカ設定画風、オリジナルの艦、黄色（または青）、形の特徴…、白背景に側面・上面・正面・斜めの4方向、黒い線画と2段の陰影、文字・ロゴなし」。既存作品の名前は書かず、特徴を言葉で書く。
3. 生成されたチャットは自動で Google ドライブの「Google AI Studio」フォルダに保存され、PC の `G:\マイドライブ\Google AI Studio\<チャット名>` に同期される。
4. `pipeline.ps1 designs -Chat "<チャット名>" -Out design\sheets` で画像と指示文を取り出す（`sheet_01.jpg` と `sheet_01_prompt.txt` …）。
5. 発注者が黄色艦・青艦から1案ずつ選ぶ。

注意：API キー（無料枠）からは Nano Banana 3 は使えない（上限0）。Web 画面を使う。

## 5. 参考動画から動きを写す（試作）

`clips\` に動画と `tags.json`（1フレーム目で各物体を囲う箱と名前）を置き、`pipeline.ps1 track`。暗い宇宙背景と物体ごとに色が違う映像向け。カメラは回転のみ推定。詳しくは `README.md`。

## 6. フォルダ

| 場所 | 中身 |
| --- | --- |
| `pipeline.ps1` | 入口 |
| `stage1_motion\` | ショットリスト → Blender のスクリプトと書式説明 |
| `tools\` | AI Studio 画像の取り出し、プレビュー動画と一覧画像の作成 |
| `design\sheets\` | 取り込んだ立ち絵 |
| `runs\` | 実行結果（版ごとのフォルダ） |
| `track.py` `lift3d.py` `build_blender.py` `compare.py` `run_all.ps1` | 参考動画の追跡〜一致判定（試作） |
| `pylib\` | Blender 同梱 Python 用の追加ライブラリ（OpenCV、SciPy） |

## 7. 困ったとき

| 症状 | 原因 | 対処 |
| --- | --- | --- |
| OpenClaw で `No Python at ...USER...` | z4-u9 から USER の Python が見えない | pipeline.ps1 を使う（Blender 同梱 Python を使う設定済み） |
| OpenClaw で `cv2 has no attribute imread` など | pylib のファイル権限が USER だけになっている | `icacls C:\Users\Public\cgi_recon /reset /T /Q` |
| `designs` で画像が足りない | Google ドライブの同期待ち（数分〜十数分） | 時間をおいて再実行。`G:` のファイル更新時刻を確認 |
| AI Studio で 429 | API キーの無料枠 | Web 画面で生成する |
| `framing_report` で艦が 0.0 | カメラが艦を見ていない | `look_at` を艦名にする、`offset` を後ろ寄り・上寄りにする、`lens` を小さくする |
