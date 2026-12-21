# SF Clip Pipeline（SFクリップ制作パイプライン）

**毎コマをAIで生成せず、アセットを使い回して「動かす」ことで、一貫したSF映像を安く作る。**

[English README](README.md)

AI監督（シェルを使えるエージェント。例：[OpenClaw](https://openclaw.ai/)）がショットリストを書き、
[Blender](https://www.blender.org/) が決定論的に作った再利用モデルで動きを組み、
クラウドGPU（[Google Colab](https://github.com/googlecolab/google-colab-cli)）が本番レンダリングとAI拡大を行う。
AI生成は「静止画の背景を一度だけ」と「人物・見せ場の数秒」に絞る。

> 状態：動作する v0.2.0 プロトタイプ（Harness v2・Orchestrator・人間専用ゲート・レンダー前数値検査・P1〜P3批評ループ・PC GPUスロット調停・Colab pull/Drive転送・MCP v2 50ツール・OpenClaw登録CLI・艦隊戦v09デモ・v3.2 Geometry Nodes艦アセット同梱）。仕様は今後変わります。

## 原則

1. **アセットを使い回し、座標で動かす。** 艦・惑星・背景・エフェクト素材は一度だけ作る。各カットは
   **レイヤー＋位置／回転／カメラのキーフレーム**で作る。カット追加や撮り直しはAI生成ゼロ。
2. **形のある物は決定論的に。** 艦や部品はスクリプト＋シードで作るので、どのPCでも同じ形に作り直せる。
   画像（背景・テクスチャ・設定画）は一度生成してファイルで固定し、[`assets/registry.json`](assets/registry.json)（アセット台帳）に登録する。
3. **AI生成は元が取れる所だけ。** 毎コマAIを使うのは**アップスケール**だけ。動画生成（Google Flow など）は人物と数秒の見せ場だけに使い、
   CGの最初と最後のコマを参照に添えて、艦と背景をCGカットと同じに保つ。
4. **場面ごとにAI監督が最適化する。** 何を使い回すか、どの状態差分（無傷→損傷→残骸）を差し替えるか、どのアセットを用意するか、
   最後にどうつなぐかを場面ごとに計画し、好みではなく数値（構図レポート）で確認する。
5. **オリジナルのデザインだけ。** 特徴は言葉で書き、既存作品の名前やデザインは使わない。

## 全体の流れ

**prompt → Gemini で緻密に設計 → OpenClaw 監督が場面ごとに設計・最適化 → アセット用意 → カットごとに並列レンダ → AIアップスケール → 結合**

1. **prompt**: 人が「何が起きる映像か」を書く。
2. **艦の設計（Gemini、AI Studio Web）**: 寸法・全部位・三面図が成り立つレベルの仕様書を JSON で出させる（`design/specs/<ship>.json`、形式は [`step1_models/SHIP_SPEC.md`](step1_models/SHIP_SPEC.md)）。デザインは独自のもの。
3. **組み立て**: `step1_models/build_from_spec.py` が仕様書から Blender で艦を作る（決定論的。同じ仕様書なら同じ艦）。
4. **監督（OpenClaw）**: ショットリストを書き、場面ごとに最適化計画（scene_plan）を考える（[`stage1_motion/DIRECTOR_GUIDE.md`](stage1_motion/DIRECTOR_GUIDE.md)、[`director/`](director/README.md)）。
   どのアセットを使い回すか、どの状態に差し替えるか（無傷→破損→残骸を被弾の閃光で切り替え）、物理計算を避けられる所はどこか。足りないアセットは台帳に書き、用意してからレンダへ回す。
5. **状態別アセット**: 艦は `intact / damaged / wreck` の3状態を持ち、`effects.py` が被弾フレームで差し替える（確認は `step1_models/preview_states.py`）。
6. **並列レンダ**: `tools/render_cuts_parallel.ps1` がカットを重い順に PC の GPU と Colab（同時1台まで）へ配り、最後に1本へつなぐ。アニメ調（EEVEE）は PC の方が速い。
7. **AIアップスケール**: Real-ESRGAN（Colab GPU）。
8. **結合・仕上げ**: FilmCraft で色・音・Flow 差し込み・書き出し。

## 工程

**ハーネス**（`python -m harness`）: 指示文 → クリップ設定 → 層ごとの作業 → PCのGPU / Colab / OpenClaw → ffmpeg と OpenTimelineIO で編集、を各段のファイル契約つきで自動化。[docs/HARNESS.md](docs/HARNESS.md)。

全体図とデータの受け渡しは [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。高精細モデルを安く作る総合設計（Geminiが書くBlenderのモデル生成コード、部品ライブラリ、テクスチャで細部、状態差分）は [docs/DESIGN.ja.md](docs/DESIGN.ja.md)。

| # | 工程 | スクリプト | 実行場所 |
|---|---|---|---|
| 1 | 素材：艦モデル＋立ち絵、静止画（背景・惑星・爆発素材） | `step1_models/build_models.py`、`tools/aistudio_extract.py` | PC（数秒）／AI Studio Web |
| 2 | 動き：監督のショットリスト → 灰色の仮組み＋構図レポート | `stage1_motion/scene_from_shotlist.py` | PC |
| 3 | マージ：本番モデルを動きに載せ、惑星・宇宙・ライト | `step3_merge/merge.py` | PC か Colab GPU |
| 4 | エフェクト（損傷・煙・火花・ビーム・火球・手ぶれ・Glare）と絵柄（セル陰影＋輪郭線） | `step4_fx/effects.py`、`step4_fx/anime_look.py` | PC（EEVEE）か Colab GPU |
| 5 | AIアップスケール | `step5_upscale/upscale.py` | Colab GPU |
| 6 | 編集・色・AI動画の差し込み・書き出し | 無料の編集ソフト（例：[FilmCraft](https://github.com/storytold/filmcraft)） | PC |

## OpenClaw 経由で作品指示する

1コマンドで SFCP MCP v2 サーバー（`sfcp`、`director_brief_start` を含む全50ツール）と `sf-clip-director` スキルを OpenClaw に登録できます。API キーや個人情報は書き込まず、Windows では別OSユーザーで動く OpenClaw からも実行できるよう Blender 同梱 Python を自動選択します。

```powershell
# 実行内容の確認（dry run）
python -m harness openclaw --runs-dir "<共有runsディレクトリ>" --home-dir "<共有.sfcpディレクトリ>"

# 登録実行（OpenClaw Gateway 稼働中は --no-probe を付与）
python -m harness openclaw --write --no-probe --runs-dir "<共有runsディレクトリ>" --home-dir "<共有.sfcpディレクトリ>"
openclaw mcp reload
openclaw mcp doctor
```

登録後、Discord やチャットから OpenClaw に日本語／英語で作品指示を送るだけです。

> 「惑星上空で2隻の宇宙艦がすれ違う15秒のアニメ調クリップを作って。1280x544、24fps。」

OpenClaw は `director_brief_start` を呼んで `brief.yaml`・`style_bible.md`・`orchestrator_state.json`（`G0_idea`）・初期モック候補を作成し、絵コンテを提示した上で人間専用ゲート（`G0_idea` → `G1_motion` → `G2_look` → `G3_plan` → `G4_delivery`）の GO を待って進めます。

## はじめかた

```powershell
git clone <このリポジトリ> sf-clip-pipeline; cd sf-clip-pipeline
copy sfcp.config.example.json sfcp.config.json      # 自動検出で見つからない時だけ編集
.\pipeline.ps1 validate -Shotlist stage1_motion\shotlist_example.json
.\pipeline.ps1 blocking -Shotlist stage1_motion\shotlist_example.json -Out runs\demo
.\pipeline.ps1 colab -Shotlist stage1_motion\shotlist_example.json -Gpu L4     # WSL＋Colab CLI がある場合
```

設定は **環境変数 → `sfcp.config.json` → 自動検出** の順に決まります（`SFCP_BLENDER`、`SFCP_PYTHON`、`COLAB_CLI`、`AISTUDIO_DRIVE_DIR` など）。
特定のPCのパスやユーザー名には依存しません。`sfcp.config.json` は git に入りません。キーやトークンはコミットしないでください。

詳しい操作は [docs/MANUAL.ja.md](docs/MANUAL.ja.md)、監督への頼み方の雛形は [director/](director/README.md)、
実例は [examples/chase_demo/](examples/chase_demo)。

## 使っている既存のOSS・サービス（自作せず引用）

| 用途 | プロジェクト |
|---|---|
| 3D・レンダリング | [Blender](https://www.blender.org/) |
| AI監督 | [OpenClaw](https://openclaw.ai/)（他のシェル型エージェントでも可） |
| ターミナルからColab GPU | [Google Colab CLI](https://github.com/googlecolab/google-colab-cli)（付属の `colab-operator` スキルも利用可） |
| AIアップスケール | [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) の重みを [spandrel](https://github.com/chaiNNer-org/spandrel) で読み込み |
| 静止画生成 | Google AI Studio（Web）の Nano Banana |
| 動画生成（任意） | [Google Flow](https://labs.google/flow/) |
| 編集 | [FilmCraft](https://github.com/storytold/filmcraft) など無料の編集ソフト |
| エージェントの土台（推奨） | [NullClaw](https://github.com/nullclaw/nullclaw)（MIT）。ハーネスをMCPサーバーとして差し込む |
| エージェントアプリ内のビューア | [MCP Apps](https://github.com/modelcontextprotocol/ext-apps) と [Antigravity](https://antigravity.google/) のファイルビューア（`.sfclip` を絵コンテで開く） |
| 対話でBlender操作（任意） | [blender-mcp](https://github.com/ahujasid/blender-mcp) |

一覧とライセンスは [docs/CREDITS.md](docs/CREDITS.md)。

## 制限

- 工程3〜4は見本の配役（`yellow`・`blue`・`planet1`）向けに書かれています。台帳から任意の配役に広げるのが次の課題です。
- `pipeline.ps1` は Windows 向け。Linux/macOS では Blender スクリプトを直接呼びます。
- `experimental/track`（参考動画から動きを写す試作）はカメラ回転のみ推定、奥行きは見かけの大きさから出します。

## ライセンス

コードは **GPL-3.0-or-later**（[LICENSE](LICENSE)）。Blender の Python API を使うため、Blender と同じ GPL を選んでいます。
このパイプラインで作った映像はあなたのもの。外部のモデルやサービスはそれぞれの規約に従います。
