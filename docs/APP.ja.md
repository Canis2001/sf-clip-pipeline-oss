# ハーネスのアプリ（`python -m harness app`）

キーを入れて、許可を入れて、ボタンで進める1枚のアプリです。`http://127.0.0.1:8770/` で開き、外からは届きません。

```
python -m harness app                 # ブラウザが開く
python -m harness app --runs D:\ai_tmp\runs --port 8770 --no-browser
```

## 画面

| 画面 | できること |
|---|---|
| 接続と許可 | Gemini API キー（AI Studio）と OpenClaw トークンの保存、接続テスト、サービスごとの許可スイッチ、使うモデルの選択 |
| 制作 | 場面を書いてラフ探索を開く → 分解 → ラフ描画 → ラフ確定 → 絵柄で描画 → 完成を見る。文章・画像・動画を1回だけ試す欄 |
| ランタイム | Colab GPU の起動・停止・すべて解放、ハーネスが起動したものの記録 |

## キーの置き場

- 環境変数（`GEMINI_API_KEY` など）が最優先です。
- 画面で保存したキーは OS の鍵置き場（Windows 資格情報マネージャー等、`pip install keyring`）に入ります。
  `keyring` がないときだけ `~/.sfcp/keys.json`（本人だけ読めるファイル）に入ります。
- リポジトリ、`sfcp.config.json`、作品フォルダには書きません。画面にキーの中身は返しません。

## 許可（authority）

お金や GPU を使う呼び出しは、本人が許可したサービスにだけ行います。許可は `~/.sfcp/grants.json` にあり、
アプリの「接続と許可」か `python -m harness grant <service> on|off` で切り替えます。MCP 経由のエージェントは許可を読めますが、変えられません。

| service | 中身 | 既定 |
|---|---|---|
| plan | 文章AI（計画・分解） | 許可（前からの動き） |
| image | Nano Banana 画像 API | 未許可 |
| video | Gemini Omni / Veo の動画 API | 未許可 |
| colab | Colab GPU | 許可（前からの動き） |
| openclaw | OpenClaw 監督 | 許可 |

`SFCP_GRANTS=all` で全部許可（CI や自分だけの機械向け）。

## Colab

[Google Colab CLI](https://github.com/googlecolab/google-colab-cli)（`pip install google-colab-cli`、Windows は WSL の中）を使います。
サインインは CLI の Google ログイン（初回の `colab sessions` で開く）です。起動と停止は `~/.sfcp/runtimes.jsonl` に記録し、
「すべて解放」と `python -m harness runtimes release` は記録上開いているものと CLI が見せる稼働中のものを全部止めます。描画ジョブの終わりにも自動で止めます。

## 無課金の経路（既定）

- **画像**: AI Studio の Web（Nano Banana）。「送る」でいつものブラウザに AI Studio が開き、プロンプトはクリップボードにコピー済み。
  できた画像はダウンロードフォルダ、または Google ドライブ同期の「Google AI Studio」フォルダ（チャットに画像が埋め込まれて保存される）から自動で取り込みます。
- **動画**: Flow の Web。同じく開いてプロンプトを渡し、ダウンロードした mp4 を取り込みます（プランのクレジットを使用）。
- **文章（計画・分解）**: OpenClaw に頼みます。OpenClaw は Google AI Ultra のサインインで Gemini を使うので API 課金はかかりません。
  ただし OpenClaw の Ultra サインインは文章だけで、画像・動画の生成は API キーが要る（[OpenClaw の Google の説明](https://docs.openclaw.ai/providers/google)）ため、画像・動画は Web にしています。
- Web 画面の操作そのものは自動化しません（サイトの規約のため）。開く・渡す・取り込むだけを自動にしています。
- 取り込み先は `~/.sfcp/settings.json` の `watch_dirs` と `aistudio_drive_dir`（または `AISTUDIO_DRIVE_DIR`）で変えられます。

## Flow と動画

Google Flow には公開 API がありません。そこで2つの口を持ちます。

- `video`（gemini_video）: Gemini API キーで Google の動画モデルを呼びます。既定は `gemini-omni-1.1-flash`
  （[Interactions API](https://ai.google.dev/gemini-api/docs/omni)）。`veo-` で始まるモデル名なら旧来の `predictLongRunning` を使います。
- `flow-web`（既定）: Flow の画面で作ります。上の無課金の経路のとおりです。
- `video` は API（課金）で、選んだときだけ使います。

MCP からは `video_generate`（run, prompt, name, image, mount）、`permissions`、`runtimes` で使えます。
