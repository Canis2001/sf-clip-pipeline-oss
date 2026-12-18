# 宇宙艦シーン制作パイプライン 操作マニュアル

最終更新 2026-12-17。以下 `<repo>` はこのリポジトリを置いたフォルダ。AI監督を別の OS ユーザーで動かす場合は、そのユーザーも読める場所（Windows なら全ユーザー共有の Public フォルダの下など）に置く。
PC ごとの違い（Blender の場所、Colab CLI、AI Studio の同期フォルダ）は `sfcp.config.json` か環境変数で指定する（`sfcp.config.example.json` 参照）。

## 1. 役割

| 役 | 担当 | やること |
| --- | --- | --- |
| 発注・最終確認 | 制作者（人） | 演出の注文、★の段階での OK / やり直し |
| 監督 | OpenClaw | ショットリスト（絵コンテ）を書く、プレビューと構図レポートを見て直す |
| 道具作り | コーディング支援AI（例：Claude Code）と人 | Blender スクリプト、判定ツール、手順書を作る・直す |
| デザイン画 | Nano Banana 3（AI Studio の Web 画面） | 艦の立ち絵（4方向）を描く |
| 本番レンダリング | Colab GPU（`pipeline.ps1 colab`） | 高解像度の連番画像を描き、AIで拡大する |

## 2. 入口はひとつ：pipeline.ps1

    powershell -ExecutionPolicy Bypass -File <repo>\pipeline.ps1 <コマンド> [オプション]

| コマンド | 段階 | 例 |
| --- | --- | --- |
| `blocking` | 1 動き | `pipeline.ps1 blocking -Shotlist runs\director\shotlist_v2.json -Out runs\director\v2` |
| `designs` | 2 デザイン画の取り込み | `pipeline.ps1 designs -Chat "<チャット名>" -Out design\sheets` |
| `track` | 参考動画から動きを写す（試作） | `pipeline.ps1 track -Src clips\clip.mp4 -Tags clips\tags.json -Out runs\clip1` |
| `validate` | 書いたショットリストの検査（Blender 不要） | `pipeline.ps1 validate -Shotlist runs\director\shotlist_v2.json` → `SHOTLIST_OK` |
| `models` / `merge` / `fx` | 工程1・3・4 | `pipeline.ps1 merge -Blocking ...\stage1_blocking.blend -Models ...\models.blend -Out runs\merge -Still 100` |
| `colab` / `colab-status` | 工程1〜5をColab GPUで | `pipeline.ps1 colab -Shotlist ... -Gpu L4` |
| `selftest` | 道具の健康診断 | `pipeline.ps1 selftest` → 最後に `all_match=True` が出れば正常 |

`-Scale 0.5`（既定）はプレビューを半分の解像度で描く。`-NoRender` はシーンと構図レポートだけ作って描画しない（速い）。

## 3. 段階1：動き（ショットリスト → Blender）

1. 監督が `shotlist.json` を書く。書式は `stage1_motion\README_shotlist.md`、見本は `stage1_motion\shotlist_example.json`。
2. `pipeline.ps1 validate` で検査し、`pipeline.ps1 blocking` を実行（10秒・240フレームで約1〜2分）。
3. 出力フォルダで確認：
   - `framing_report.json` … カットごとに各艦が映っている割合 `on_screen` と大きさ `size_avg`。目安は両方の艦が 0.8 以上映り、主役が 0.15 以上。
   - `review_contact.jpg` … 1秒ごとの静止画一覧。`review.mp4` … 灰色の仮形状プレビュー。
   - `stage1_blocking.blend` … Blender で開いて手で直すこともできる。
4. 監督が直して版を上げる（v2, v3…）。最後に制作者が `review.mp4` を見て OK を出す。

OpenClaw に監督をさせる時の頼み方の雛形：`director\prompts\`（`{ROOT}` などを書き換えて使う）。実行は

    openclaw agent --agent main --session-key agent:main:director --thinking medium --timeout 900 --message-file <repo>\runs\director\task.md

## 4. 段階2：艦のデザイン画（AI Studio の Web 画面）

1. Google アカウントでログインしたブラウザで `https://aistudio.google.com/prompts/new_chat?model=gemini-nano-banana-3` を開く。
2. 指示文の書き方：「1970年代のセルアニメのメカ設定画風、オリジナルの艦、黄色（または青）、形の特徴…、白背景に側面・上面・正面・斜めの4方向、黒い線画と2段の陰影、文字・ロゴなし」。既存作品の名前は書かず、特徴を言葉で書く。
3. 生成されたチャットは自動で Google ドライブの「Google AI Studio」フォルダに保存され、Google ドライブ（パソコン版）で PC の `…\マイドライブ\Google AI Studio\<チャット名>` に同期される（場所は `aistudio_drive_dir` で指定、未指定なら自動で探す）。
4. `pipeline.ps1 designs -Chat "<チャット名>" -Out design\sheets` で画像と指示文を取り出す（`sheet_01.jpg` と `sheet_01_prompt.txt` …）。
5. 制作者が各艦の案から1つずつ選び、`assets/registry.json` に登録する。

注意：API キー（無料枠）からは Nano Banana 3 は使えない（上限0）。Web 画面を使う。

## 5. 参考動画から動きを写す（試作）

`clips\` に動画と `tags.json`（1フレーム目で各物体を囲う箱と名前）を置き、`pipeline.ps1 track`。暗い宇宙背景と物体ごとに色が違う映像向け。カメラは回転のみ推定。詳しくは `experimental/track/README.md`。

## 6. フォルダ

| 場所 | 中身 |
| --- | --- |
| `pipeline.ps1` | 入口 |
| `stage1_motion\` | ショットリスト → Blender のスクリプトと書式説明 |
| `tools\` | Colab 操作、AI Studio 画像の取り出し、プレビュー動画と一覧画像、ショットリスト検査 |
| `director\` | AI監督への頼み方の雛形 |
| `step1_models\` `step3_merge\` `step4_fx\` `step5_upscale\` | 本番工程 |
| `design\sheets\` | 取り込んだ立ち絵 |
| `runs\` | 実行結果（版ごとのフォルダ） |
| `experimental\track\` | 参考動画の追跡〜一致判定（試作） |
| `pylib\` | Blender 同梱 Python 用の追加ライブラリ（OpenCV、SciPy） |

## 7. 困ったとき

| 症状 | 原因 | 対処 |
| --- | --- | --- |
| 監督エージェントで `No Python at ...` | 監督の OS ユーザーから別ユーザーの Python が見えない | pipeline.ps1 を使う（既定で Blender 同梱 Python を使う） |
| 監督エージェントで `cv2 has no attribute imread` など | pylib のファイル権限が作成したユーザーだけになっている | `icacls <repo> /reset /T /Q` |
| `designs` で画像が足りない | Google ドライブの同期待ち（数分〜十数分）。1チャットが約15MBを超えるとドライブに保存されなくなる | 時間をおいて再実行。1チャット1デザインにする |
| AI Studio で 429 | API キーの無料枠 | Web 画面で生成する |
| `framing_report` で艦が 0.0 | カメラが艦を見ていない | `look_at` を艦名にする、`offset` を後ろ寄り・上寄りにする、`lens` を小さくする |
