# SFクリップ制作 総合設計書（高精細モデルを安く・汎用的に）

> この文書の編集元は Claude Docs 版です。リポジトリ版は同じ内容の写しです。

最終更新 2026-12-17

## 目的と設計原則

AIモックアップ並みの高精細な艦を、毎回の生成費をほぼゼロにして何隻でも作れるようにする。方法は「形はGeminiが書くコードで一度だけ作る、細部は絵と部品の使い回しで出す、動きは座標で付ける」の3つに分けること。

1. **AI生成は資産を作る時だけ。** Geminiが書くモデルの生成コード、テクスチャ、設定画は一度作ってアセット台帳に固定し、全カット・全作品で使い回す。毎コマ使うAIはアップスケールだけ。
2. **細かさはポリゴンでなくテクスチャで出す。** 装甲の継ぎ目・汚れ・窓は、色・凹凸（ノーマル）・粗さのマップに描く。形は中程度の解像度に保ち、レンダも転送も軽くする。
3. **部品は一度作って並べ替える。** 砲塔・エンジン・アンテナ・艦橋を部品ライブラリにし、設計図（JSON）どおりに配置して艦を組む。艦が増えるほど1隻あたりは安くなる。
4. **場面ごとにAI監督が最適化する。** 何を使い回し、どの状態差分（無傷→損傷→残骸）を差し替え、どこだけにAI動画を使うかを監督が計画し、数値で合否を確かめてからレンダする。
5. **オリジナルのみ。** 雰囲気の参考は言葉で書き、既存作品の名前・デザインは入力にも出力にも入れない。

## 全体フロー

AI生成は下段の「アセット工場」に集め、中段の場面づくりはJSONと座標だけで回す。撮り直しやカット追加は中段だけで済むので、生成費が増えない。

```mermaid
flowchart TB
  subgraph A[依頼と設計]
    R[依頼<br/>やりたい場面を一文で] --> G[Gemini 設計<br/>艦の設計図・場面案] --> D[OpenClaw 監督<br/>ショットリスト作成]
  end
  subgraph S[場面ごと：生成ほぼゼロ、JSONの書き換えで撮り直し]
    BL[仕組み・構図確認<br/>PC・framing_report] --> RN[本番レンダ<br/>PC＋Colabでカット並列] --> UP[AIアップスケール<br/>Real-ESRGAN（毎コマ）] --> ED[編集・書き出し<br/>FilmCraft]
  end
  subgraph F[一度だけ作る：アセット工場（AI生成はここに集める）]
    SH[設定画<br/>Nano Banana（Web）] --> I3[モデル生成コード<br/>Gemini＋Blender] --> PT[部品＋表面で組立<br/>設計図どおりに配置] --> LG[(アセット台帳<br/>無傷・損傷・残骸)]
  end
  D -- ショットリスト --> BL
  BL -- 数値で直す --> D
  G -. 設計図 .-> PT
  LG -- 台帳のアセット --> RN
  FL[Google Flow<br/>人物・見せ場の数秒] -.-> ED
```

依頼をGeminiが艦の設計図と場面案にし、OpenClaw監督がショットリストを書く。PCの仮組みで構図の数値を確かめて監督に戻し、合格したらPCとColabでカットごとに本番レンダ、AI拡大、FilmCraftで編集する。Geminiの設計図は下段の「部品＋表面で組立」でも使う。人物や見せ場の数秒だけGoogle Flowで作って編集で差し込む。

## 高精細モデルを安く作る4つの層

高精細さの9割はテクスチャと部品の密度から来る。そこで、形はGeminiのコードで一度だけ作り、細部は部品と絵で足し、最後にAIで拡大する4層に分ける。

| 層 | やること | 道具 | 費用の発生 | 再利用の単位 |
| --- | --- | --- | --- | --- |
| A. 大きな形 | 設定画と設計図を見たGeminiがBlender Pythonの生成コードを書き、Blenderで実行して形を作る。試写を見せて直させる | 主：Gemini（AI StudioのWeb画面）＋Blender。補助：TRELLIS.2（曲面の多い形や下絵用） | 1隻につき数往復の文字生成。実行はPCのBlenderで数秒 | 艦の船体 |
| B. 部品 | 砲塔・エンジン・アンテナ・艦橋・窓列をジオメトリノードの部品にし、設計図JSONの座標どおりに配置 | Blenderジオメトリノード、既存の `lib/hero_lib.py` のビルダー | 部品1種につき1回 | 部品（全艦で共有） |
| C. 表面 | 装甲パネル・継ぎ目・汚れ・焦げを色・ノーマル・粗さのマップで出す。手続き型シェーダーを基本に、柄だけ画像を足す | Blenderシェーダー、CC0の素材（ambientCG、Poly Haven）、Nano Bananaのタイル画像 | 柄1種につき画像1枚 | マテリアル（全艦で共有） |
| D. 仕上げ | 本番フレームをAIで2〜4倍に拡大。見せ場の静止コマだけAIで描き込み | Real-ESRGAN＋spandrel（Colab）、Nano Bananaの画像編集 | 毎コマだがGPU時間のみ。描き込みはキーコマ数枚 | なし（出力のみ） |

**層A（Geminiでモデルを作る）の使い方。** Geminiは3Dファイルを直接は出さないが、Blender Python（bpy）のスクリプトを書いて形を作れる。設定画（側面・上面・斜め）と設計図JSONを渡し、`build_<艦名>.py` を書かせる。PCのBlenderで実行して3方向の試写を撮り、設定画と並べてGeminiに見せて直させる。2〜4往復で形が決まる。出来たスクリプトはそのまま台帳に入るので、シード固定で何度でも同じ艦を作り直せ、色や部品の差し替えもコードの数値を変えるだけで済む。今の `lib/hero_lib.py` の艦もこのやり方で作ったものと同じ形式になる。

TRELLIS.2は補助に回す。曲面の多い形（有機的な船体、岩、残骸）や、Geminiのコードで出しにくいシルエットの下絵が欲しい時だけ、設定画からGLBを作って参照モデルにする。24GBのVRAMが要るのでColabのL4以上で動かす。

**層B（部品ライブラリ）の使い方。** 部品は「ソケット」（取り付け点の座標・向き・大きさ）で配置する。Gemini 4 Neonなどに設計図JSON（どの部品を、どこに、何個）を書かせ、Blenderがそれを読んで組む。新しい艦は設計図を変えるだけで作れ、形のブレも出ない。

**層C（表面）の使い方。** 艦ごとの色は塗装パラメータで変え、柄（パネル割り・ロゴのない警告帯など）は共通のタイル画像を使う。アニメ調では同じマップをセル陰影用に2〜3段に量子化し、輪郭線はFreestyleで出す。

**層D（仕上げ）の使い方。** 毎コマのAIはアップスケールだけにする。AIの描き込みはコマごとに絵が揺れるので、静止で見せる数枚（タイトル、ポスター、止め絵）に限る。

## アセット台帳と状態別バリアント

すべての素材は `assets/registry.json` に1行ずつ登録し、シーンは台帳のIDだけを参照する。台帳を見れば、何を作り直せて、何が生成済みの固定ファイルかが分かる。

| 種類 | 中身 | 再現方法 | 例 |
| --- | --- | --- | --- |
| hull | 艦の船体（層A） | GLBファイルを固定し、元の設定画とプロンプトも保存 | `hull_battleship_a.glb` |
| part | 部品（層B） | スクリプト＋シード、またはGLB。ソケット情報つき | 砲塔3連、エンジン小、アンテナ |
| blueprint | 艦の設計図 | JSON。船体ID、部品IDとソケット、塗装 | `ship_yellow.json` |
| material | 表面（層C） | シェーダー＋タイル画像 | 装甲パネル、焦げ |
| image | 背景・惑星・爆発スプライト | 画像ファイル＋プロンプト | 星雲パノラマ |
| variant | 状態差分 | 設計図への差分（部品を外す、損傷マテリアル、破片） | intact / damaged / wreck |

状態差分は「別の艦を作る」のではなく、同じ設計図に差分を当てて作る。ショットリストのイベント（被弾、シールド、撃沈）が時刻を決め、Blenderがその瞬間に差分を切り替える。これで、損傷した艦も無傷の艦と同じ形・同じ色のまま動く。

設計図の例：

```json
{"id": "ship_yellow", "hull": "hull_battleship_a", "paint": [0.85, 0.58, 0.08],
 "parts": [{"part": "turret_triple", "socket": "deck_fore_1"},
           {"part": "engine_large", "socket": "stern", "count": 3}],
 "variants": {"damaged": {"material": "scorched_armor", "remove": ["antenna_main"]}}}
```

## 計算資源の配置とコスト

重い処理は借りたGPU、軽い反復はPC、生成はWeb画面という分担にする。外部に送るのはコードとJSONだけで、.blendは送らず向こうで作り直す。

| 処理 | 場所 | 理由 |
| --- | --- | --- |
| 設計図・ショットリストの作成 | Gemini（WebかAPI）、OpenClaw監督 | 文字だけなので安い |
| 設定画・背景・柄の画像 | AI StudioのWeb画面（Nano Banana） | 無料のAPI枞では使えない。一度だけ作る |
| 艦のモデル（層A） | Gemini（Web）がコードを書き、PCのBlenderで実行。TRELLIS.2を使う時だけColab L4かA100 | 文字生成だけでGPU不要。艦ごとに数往復 |
| 仕組み・構図確認・静止画 | PC | 秒〜分で回る反復 |
| アニメ調の全コマ（EEVEE） | PC | 速く、転送が要らない |
| 写実寄りの全コマ（Cycles） | PCのGPUとColab 1台にカットを配って並列（`tools/render_cuts_parallel.ps1`） | ColabのGPUは同時1台まで（2026-12-17実測、2台目は割り当て拒否）。重いカットから空いた方へ配る |
| AIアップスケール | Colab | 毎コマだがGPU時間だけでトークン不要 |
| 人物・見せ場の数秒 | Google Flow | ここだけ動画生成。CGの最初と最後のコマを参照に使う |
| 編集・色・音 | PCのFilmCraft | 無料 |

**生成回数の見積り（設計上の上限）。**

- 新しい艦１隻：設定画1〜4枚、Geminiとのコードのやり取り2〜4往復、設計図の文字生成1回。部品と柄は既存を使う。
- 新しい場面１つ：画像は0枚が基本。新しい背景が要る時だけ1枚。動画生成は人物・見せ場がある場面だけ。
- 撮り直し・カット追加：生成0回。JSONを書き換えて再レンダするだけ。

Colabの料金はコンピュートユニットで消費するので、実際の金額は最初の試験で「1秒あたりのGPU分数」を測って台帳に記録する。

## 品質の合否基準と自動検査

各段階は数値で合否を決め、不合格なら次の高い処理に進まない。人が見るのは★の所だけにする。

| 段階 | 検査 | 合格の目安 |
| --- | --- | --- |
| ショットリスト | `validate`（スキーマ＋論理） | エラー0件 |
| 仕組み | `framing_report.json` | そのカットの主役が画面に0.8以上、大きさ0.15以上 |
| 艦のモデル | 面数、左右対称のずれ、設定画とのシルエット一致度 | 側面・上面のシルエットが設定画と大きくずれない（数値は最初の試験で決める） |
| 艦の組み立て | 部品の重なり、ソケットの取りこぼし | 重なり0、未使用ソケットは設計図どおり |
| ★立ち絵 | 3方向の静止画 | 人がOKを出す |
| ★代表コマ | 各カット1枚の本番画質 | 監督レビュー＋人がOKを出す |
| 全コマ | 欠けコマ、真っ黒・真っ白のコマ | フレーム数が一致、異常コマ0 |
| ★完成 | 編集後の通し映像 | 人がOKを出す |

艦のモデルの合否は、設定画と同じ角度でモデルを撮り、シルエットを重ねて比べる自動検査を作る。今の追跡試作（`experimental/track`）の比較の仕組みを流用できる。

## ツール選定と最新状況（2026年12月時点）

モデル作りは、GeminiにBlenderの生成コードを書かせる方法を主にする。Geminiは3Dファイルを直接は出さず、コードかBlender MCP経由で3Dを作る（[Tripoの検証記事](https://www.tripo3d.ai/blog/how-to-make-3d-models-with-gemini-4-neon)）。画像→3DのTRELLIS.2は補助、Hunyuan3D 2.1は比較用に留める。

| 用途 | 道具 | 採用 | 注意点 |
| --- | --- | --- | --- |
| 艦のモデル（形） | Gemini（AI StudioのWeb画面）がBlender Pythonを書く | 主 | 3Dファイルを直接は出さない。コードを書き、Blenderで実行して試写を見せて直させる。Tripoの検証では1回6〜12分、出来は「手続き型の下地」まで |
| 設計図・計画 | [Gemini 4 Neon](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/) | 正式 | 2026年11月18日発表。AI Studioの有料枠、Pro・Ultraで利用可。無料のAPI枠には無い。Blender MCPでの3D作成例あり |
| 画像→3D | [TRELLIS.2-4B](https://huggingface.co/microsoft/TRELLIS.2-4B/blob/main/README.md) | 補助 | MIT。GLB＋PBR。VRAM 24GB以上。H100で解像度1024³が約17秒。曲面の多い形や下絵用 |
| 画像→3D（比較） | [Hunyuan3D 2.1](https://www.huggingface.co/tencent/Hunyuan3D-2.1/blob/main/README.md) | 予備 | Tencentの独自ライセンス。EUでは利用不可。OSSの依存には入れない |
| 設定画・柄 | Nano Banana（AI StudioのWeb画面） | 正式 | 画像だけでメッシュは作れない。生成物は台帳で固定 |
| 表面の素材 | [ambientCG](https://ambientcg.com)、[Poly Haven](https://www.polyhaven.com/license) | 正式 | CC0。金属・塗装・汚れの基本材質に使う |
| 部品の配置 | Blenderジオメトリノード | 正式 | 設計図JSONを読んで配置するスクリプトを新規に作る |
| 対話での形作り | [blender-mcp](https://github.com/ahujasid/blender-mcp) | 任意 | GeminiやClaudeが動いているBlenderを直接操作する。手で試す時だけ使い、最後はスクリプトに書き戻す |
| GPUの操作 | [Google Colab CLI](https://github.com/googlecolab/google-colab-cli) | 正式 | Linux・macOSのみ。WindowsはWSL経由。付属の `colab-operator` スキルを監督に渡す |
| AI拡大 | [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)＋[spandrel](https://github.com/chaiNNer-org/spandrel) | 正式 | 既に実装済み |
| AI動画 | [Google Flow](https://labs.google/flow) | 限定 | 人物・見せ場の数秒だけ |
| 編集 | [FilmCraft](https://github.com/storytold/filmcraft) | 正式 | 無料・OSS |

画像→3Dのモデルは半年単位で入れ替わるので、層Aは「GLBを出すものなら何でも差し替えられる」形にしておく。

## 段階的な実装計画

小さく試して、各段階の関門を通ったら次へ進む。最初の2段階だけで「今の黄色艦より高精細か」が判定できる。

1. **Geminiでモデルを作る試験（艦1隻）。** 既存の黄色艦の設定画をGeminiに渡してBlenderの生成コードを書かせ、今の版と同じカメラで並べて撮る。比較のためTRELLIS.2版も1つ作る。
   - 関門：人が「精細さが上がった」と判断し、シルエットが設定画と合う。
2. **表面の試験。** CC0素材＋Nano Bananaのパネル柄1枚で装甲マテリアルを作り、アニメ調と写実寄りの両方で確認。
   - 関門：1920×1080の寄りで細部が潰れない。
3. **部品ライブラリと設計図。** 砲塔・エンジン・アンテナ・艦橋の4種を部品化し、設計図JSONから艦を組むスクリプトを作る。Geminiに設計図を2案書かせて組む。
   - 関門：設計図を変えるだけで別の艦ができ、部品の重なり0。
4. **状態差分。** 無傷・損傷・残骸を設計図の差分として定義し、ショットリストのイベントで切り替える。
   - 関門：被弾の前後で艦の形と色が変わらず、損傷だけが出る。
5. **工程3〜4の汎用化。** 配役を台帳から読むようにし、黄色・青の固定名をなくす。
   - 関門：3隻以上の別の場面がコード変更なしで通る。
6. **PC＋Colabでのカット並列レンダ。** カットをPCのGPUとColab 1台に配り、終わったらColabを自動で止める。
   - 関門：実測の「1秒あたりのGPU分数」が台帳に記録される。
7. **OSSへの反映。** 各段階を `pipeline.ps1` のコマンドと監督プロンプトに追加し、READMEを更新する。

## リスクと未決事項

| リスク | 影響 | 対策 |
| --- | --- | --- |
| Geminiのコードでは形が単純になりやすい | 艦の印象が設定画と変わる | 細部は部品とテクスチャで足す。曲面の多い形は TRELLIS.2 の下絵を参照させる。設定画は白背景・真横・真上で描かせる |
| TRELLIS.2用の24GBのGPUが確保できない | 補助の下絵が作れない | 主の方法（Geminiのコード）はGPU不要なので止まらない |
| モデルのライセンス | 公開や商用で問題になる | OSSの必須依存はMIT・CC0のものだけにする |
| 生成素材が既存作品に似る | 公開できない | プロンプトに作品名を書かない。人が★で確認する |
| AI動画の艦がCGと合わない | つなぎ目が目立つ | 人物中心のカットに限り、最初と最後のコマをCGから渡す |

未決事項：

- [ ] 写実寄りとアニメ調のどちらを標準にするか（今はアニメ調＋惑星だけ写実）
- [ ] Gemini 4 Neonの有料枠を使うか、無料の範囲で別のモデルにするか
- [ ] リポジトリのライセンス（案はGPL-3.0）と公開の時期

## 出典

- [TRELLIS.2-4B モデルカード](https://huggingface.co/microsoft/TRELLIS.2-4B/blob/main/README.md)
- [Hunyuan3D 2.1 モデルカード](https://www.huggingface.co/tencent/Hunyuan3D-2.1/blob/main/README.md)
- [Introducing Gemini 4 Neon（Google）](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/)
- [Google Colab CLI](https://github.com/googlecolab/google-colab-cli)
- [FilmCraft](https://github.com/storytold/filmcraft)
- [Poly Haven ライセンス](https://www.polyhaven.com/license)、[ambientCG](https://ambientcg.com)
