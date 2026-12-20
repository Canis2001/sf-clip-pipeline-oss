# 工程計画（production plan）とダッシュボード 設計

状態: 設計（実装は PC 側スレッドがこの形に合わせて行う）。スキーマは [schemas/production_plan.schema.json](../schemas/production_plan.schema.json)、
割り当て規則と資源の既定値は [config/resource_profiles.json](../config/resource_profiles.json)。

## 1. 狙い

- 作品は **アイデア → 3Dの動きの線（棒と円）で合意 → 画像で様式を決定 → すべて決まってから本番描画** の順で進める。
  本番描画（GPU・AI Studio・Flow の消費）は、人が合意した後にしか始まらない。
- その間ずっと、AI（監督）が **作業ごとに使うアプリ・GPU・モデル・API・資源・座標系のパス・時間** を計画データとして書き出し、
  最終目標（尺・解像度・様式・締め切り・予算）に合わせて組み替える。
- サブエージェントと外注作業（AI Studio, Flow）は、その計画データを **ダッシュボード** から受け取り、状態を書き戻す。
  工程管理の台帳は1つだけ。
- 爆発・煙などの重ね合わせで隠れる部分は描かない。どこが隠れるかは監督エージェントが自動で計算し、節約量を計画に載せる。

## 2. 既存の仕組みとの関係（作り直さない）

| 既存 | この設計での位置 |
|---|---|
| `clip.json`（A plan） | 関門 G0 の成果物 |
| `explore`（棒と点のモック）, `rough.trajectory` + `storyboard.svg`, `harness lock` → `rough_lock.json` | 関門 G1（動きの線）。そのまま使う |
| スタイルパック（cel, real, mixed…） | 関門 G2 で選ぶ候補 |
| `jobs.json`（B decompose） | 計画の「何を作るか」。各 task は job を1つ指す（人や Web の作業は job なし） |
| `run_state.json`（C run） | **唯一の進捗台帳**。担当者・リース・実績時間を足す |
| 指紋（run.fingerprints）による差分再計算 | そのまま。関門を通過した後の変更は、その場面だけ再計算 |
| executors（local / colab / openclaw） | 計画の `assign.resource` が executor を決める |

新しく足すのは、**計画（production_plan.json）**、**関門 G0/G2/G3/G4**、**隠れ判定（occlusion.json）**、**ダッシュボードと claim/report API** の4つ。

## 3. 関門（gate）

```mermaid
flowchart LR
  G0[G0 アイデア<br/>clip.json 下書き] --> G1[G1 動きの線<br/>棒・円の3D軌道+カメラ]
  G1 --> G2[G2 画像様式<br/>AI Studio でキー画像]
  G2 --> G3[G3 計画承認<br/>時間・費用・割り当て]
  G3 --> R[本番描画<br/>PC GPU / Colab / Flow]
  R --> G4[G4 納品確認]
```

| 関門 | 合意するもの | 成果物 | 通過の記録 | 通過前に動いてよい作業 |
|---|---|---|---|---|
| G0 idea | 何を作るか（キャスト、山場、視点、尺） | `clip.json` | `gates/idea.json` | explore、計画作成 |
| G1 motion | 全アクターとカメラの3D軌道、カット割り | `work/<S>/rough/trajectory.json`, `storyboard.svg` | `rough_lock.json`（既存） | phase=rough の job |
| G2 look | 様式（スタイルパック）、場面ごとのキー画像、配色、外注する場面 | `look/<S>/key_*.png`, `look/look.json` | `gates/look.json` | `look.*` task（キー画像づくり）、資産づくり |
| G3 plan | 割り当て、予想時間、費用、隠れ判定による省略 | `production_plan.json` | `gates/plan.json` | なし（見積りの更新のみ） |
| G4 delivery | 完成版 | `edit/final.mp4` | `gates/delivery.json` | — |

規則:

1. **関門を通すのは人だけ。** ダッシュボードのボタン、または人がチャットで「OK」と言った後に Claude が `gate_lock` を呼ぶ。
   サブエージェントは関門を通せない（API が拒否する）。記録には `by`（person / claude-on-behalf）と、その時点の成果物のダイジェストを残す。
2. **本番描画（phase=style の render / upscale / ext.flow）は G1・G2・G3 がすべて通過してから。** `harness.gates` で外せる（既定は全部有効）。
   既存の `rough_gate` は G1 だけの特例として残す。
3. 関門を通った後の変更は、**関門を戻さず差分再計算**（既存の指紋の仕組み）。ただし変更が関門の成果物そのもの
   （例: G2 後に様式パックを替える）のときは、その関門だけ `reopened` になり、ダッシュボードに赤で出る。後段は止まらず、影響する task だけ waiting に戻る。
4. G3 の承認は「計画のダイジェスト」に対して行う。見積りが **予算の上限（時間・Colab 時間・Flow クレジット）を超える変更** が後で入ったら G3 を自動で reopen する。超えない変更は承認のまま。

### G2 の作業（画像のセットアップ）

1. 場面ごとに、G1 の軌道からキーフレーム（山場の時刻、各カットの中央）を選ぶ（`look.keyframe` task、自動）。
2. その時刻の棒・円の絵（`sketch.frame_svg` → PNG）を構図ガイドとして、AI Studio（Nano Banana 3, Web）にキー画像を依頼する
   （`look.still` task、resource=`aistudio_web`）。依頼文は様式パックごとに生成。2〜4候補。
3. 人が候補を選ぶ → `look/look.json` に「場面 → 採用キー画像・様式パック・配色・外注の有無」を書く → G2 通過。
4. `outsource: "flow"` の場面は、ここで Flow 用の素材（キー画像、動きの説明、カメラ軌道のガイド動画）が揃う。

## 4. 計画データ production_plan.json

**計画は決定的に再生成できる「何を・どこで・どうやって」。進捗は run_state.json だけに書く。** 2つを混ぜない
（計画を作り直しても進捗が消えない、進捗を書いても計画の指紋が変わらない）。

生成: `python -m harness schedule <run>`（decompose の後に自動でも実行）。入力は `clip.json`, `jobs.json`, `scene_plan.json`,
`comp_recipe.json`, `look/look.json`（あれば）, `config/resource_profiles.json` + `sfcp.config.json → harness.resources`, 実績履歴, `work/*/occlusion.json`。

最上位:

| キー | 内容 |
|---|---|
| `goal` | 尺、解像度、fps、様式パック、締め切り（任意）、予算（`max_hours`, `max_colab_hours`, `max_aistudio_images`, `max_flow_credits`） |
| `gates` | G0〜G4 の状態（open / locked / reopened）、通過時刻、誰が、ダイジェスト |
| `coord_systems` | 座標系の定義（下記）。task の入出力はここの名前で座標系を示す |
| `resources` | 使える資源（PC GPU, Colab L4, AI Studio Web, Flow Web, OpenClaw, 人）と同時実行数・単価・上限 |
| `tasks` | 作業の一覧（下記） |
| `schedule` | 資源ごとの割り付け（開始・終了の予定）、クリティカルパス、全体の所要時間 |
| `totals` | 合計時間、Colab 時間、AI Studio 枚数、Flow クレジット、隠れ判定で省いた時間 |
| `fingerprint` | 計画のダイジェスト（G3 承認の対象） |

### 4.1 座標系（coord_systems）

座標の取り違えを防ぐため、ファイルごとに座標系を名前で持つ。既定値:

| 名前 | 定義 | 使う所 |
|---|---|---|
| `world` | 右手系、+Z 上、単位 m（シーン単位）、原点は場面ごと | shotlist の actors/paths、trajectory.json、Blender |
| `camera` | 各カメラ（camera1…N）の視点。前方 = look_at 方向、上 = world +Z から作る（`sketch.project` と同じ） | カメラ軌道 x(t) |
| `screen_px` | 描画解像度のピクセル、原点左上、y 下向き | 描画フレーム |
| `screen_norm` | 0〜1 に正規化した screen、原点左上 | comp_recipe の overlay_fx、occlusion.json |
| `ref_video` | 参考動画のピクセル（tracks.py の sfcp.tracks/1） | 参考動画の軌道 |

task の `io.inputs[]` / `io.outputs[]` は `{path, coord, format}` を持ち、`io.transforms[]` に変換の経路を書く
（例: `["world→camera: scenes/S1/shotlist.json#cameras.camera2", "camera→screen_norm: lens 35mm, 960x540"]`）。
これが「使う座標系のパス」。実装は `sketch.Motion` / `sketch.project` を唯一の変換とし、Blender 側も同じ値を使う（camera.bake 済み）。

### 4.2 task

```json
{
  "id": "render:S2#C1",
  "job": "render:S2#C1",
  "gate": "render",
  "scene": "S2",
  "title": "S2 カット1 本番描画",
  "assign": {
    "resource": "pc_gpu",
    "executor": "local",
    "app": "blender",
    "app_mode": "EEVEE",
    "gpu": "pc",
    "model": "eevee",
    "api": {"type": "cli", "ref": "commands.render.layer"},
    "agent_role": "render_worker",
    "why": "eevee + cel 様式 → PC GPU（Colab より速い: 0.9 s/f 対 2.1 s/f + 準備 6 分）"
  },
  "io": {
    "inputs": [{"path": "scenes/S2/shotlist.json", "coord": "world"}, {"path": "work/S2/fx/fx.blend", "coord": "world"}],
    "outputs": [{"path": "work/S2/parts/C1/frames", "coord": "screen_px", "format": "png_rgba"}],
    "transforms": ["world→camera: shotlist.cameras.camera1", "camera→screen_px: 960x540"]
  },
  "estimate": {"seconds": 410, "frames": 96, "sec_per_frame": 0.9, "setup_s": 25, "basis": "history", "samples": 7},
  "cost": {"colab_hours": 0, "aistudio_images": 0, "flow_credits": 0},
  "savings": {"occlusion": {"frames_skipped": 14, "actor_frames_hidden": 31, "seconds_saved": 22}},
  "depends": ["fx:S2"]
}
```

task の種類（`kind`）は jobs.json の kind に、人・Web の作業を足したもの:

| kind | 何 | 資源 |
|---|---|---|
| jobs.json の全 kind | 既存のとおり | 割り当て規則で決定 |
| `idea.plan` | clip.json を作る／直す | planner（Gemini Web / OpenClaw / CLI） |
| `look.keyframe` | キーフレームの時刻を選び、棒・円の構図ガイド PNG を出す | local（CPU） |
| `look.still` | AI Studio（Nano Banana 3）でキー画像の候補を作る | aistudio_web |
| `ext.flow` | Google Flow に場面を外注し、動画を受け取る | flow_web |
| `review.compare` | 参考動画と比べ、劣る点を挙げる（改善ループ） | reviewer（Claude） |
| `gate.*` | 人の合意待ち | person |

`ext.flow` の場面は、`render.*` の代わりに `ext.flow` の出力（`work/<S>/ext/flow.mp4`）を `comp.scene` が読む
（decompose がその場面の render job を作らない）。

### 4.3 割り当て規則（assign）

`config/resource_profiles.json → rules` を上から順に当て、最初に合ったものを使う。`sfcp.config.json → harness.assign` で上書きできる。
規則で候補が複数あるときだけ、次の式で選ぶ:

```
score = 予想時間(秒) + λ_colab × Colab時間 + λ_flow × クレジット + λ_img × 画像枚数     （小さい方）
制約: 資源の同時実行数（Colab は 1）、予算の上限、Web 作業は人またはブラウザ担当がいること
```

既定の規則（要点）:

| 条件 | 資源 / アプリ / モデル |
|---|---|
| rough の job（asset.*, motion.block, rough.trajectory, scene.merge） | pc_cpu / Blender |
| render.*, engine=eevee | pc_gpu / Blender EEVEE |
| render.*, engine=cycles | colab_l4 / Blender Cycles (OptiX)。PC の見積りの方が短ければ pc_gpu |
| render.* で場面の PC 見積りが `colab_threshold_s` を超え、Colab が空いている | colab_l4 に移す（準備時間込みで比べる） |
| upscale | colab_l4 / Real-ESRGAN（`models.upscale`） |
| look.still | aistudio_web / Nano Banana 3（Web、手渡しまたはブラウザ担当） |
| ext.flow | flow_web / Veo（Flow、Web） |
| comp.scene, edit.timeline, frames.join | pc_cpu / ffmpeg |
| idea.plan, review.compare | planner / reviewer（Claude・Gemini・OpenClaw のマウント） |

`assign.why` に、選んだ理由を1行で残す（ダッシュボードに出る）。

### 4.4 時間の見積り

```
seconds = setup_s + frames × sec_per_frame × (1 - 隠れて省くフレームの割合) + transfer_s
```

- `sec_per_frame` は **実績履歴の中央値**（kind × resource × 解像度帯 × 様式パック の直近10件、`basis: "history"`）。
  無ければ `resource_profiles.json → speed` の既定値（`basis: "profile"`）。
- 実績は job 終了時に `~/.sfcp/history.jsonl` に1行足す（kind, resource, res, pack, frames, seconds）。個人パスは入れない。
- Web 作業（AI Studio, Flow）は、枚数・本数 × 1件の平均時間 + 人の待ち時間（`person_wait_s`、既定 15 分）。
- `schedule` は資源ごとの同時実行数で、依存順にリストスケジューリングする（クリティカルパス優先）。
  所要時間（makespan）と、締め切りに対する余裕を出す。

## 5. 隠れ判定（occlusion）: 重ね合わせで隠れる部分を描かない

### 5.1 計算

場面ごとに、フレームごと、アクターごとに「画面に見えるか」を判定する。入力は shotlist（world）、カメラ、
comp_recipe の `overlay_fx`（爆発・煙の track: 時刻, x, y, size、screen_norm）。

1. アクターの境界球（中心 = 軌道上の位置、半径 = `size/2`）を `sketch.project` で画面へ投影 → 画面上の円（中心, 半径 r = size/2 × fp / z）。
2. 隠すもの（occluder）の **不透明部分** を、同じフレームの画面上の形として作る。
   - 爆発・煙のスプライト: そのフレームのスプライトのアルファで、`α ≥ 0.98` の部分（`step6_finish/fx_sprites.py` と同じ関数で描いて測る。
     近似が必要なら種類ごとの「不透明な芯の半径 × 寿命の区間」表を `resource_profiles.json → occluders` に持つ）。
   - 画面外（視錐台の外）、カメラの後ろ: それ自体が「隠れ」。
   - 他の艦の陰: 手前の艦の境界球が奥の艦の円を完全に含み、深度が手前のときだけ（保守的）。
3. 判定: アクターの円を **余白（2px + そのフレームの画面上の移動量 = モーションブラー分）だけ広げて**、不透明部分に完全に含まれれば `hidden`。
   一部だけ含まれる割合も `cover`（0〜1）として出す。
4. 区間にまとめる。区間の両端を1フレームずつ縮める（出入りのちらつき防止）。3フレーム未満の区間は捨てる。

出力 `work/<S>/occlusion.json`:

```json
{"version": 1, "scene": "S2", "res": [960, 540], "fp": "…",
 "hidden": {"blue_cruiser": [[118, 131]], "yellow_battleship": []},
 "all_ships_hidden": [[120, 129]],
 "partial": {"blue_cruiser": [[110, 117, 0.82]]},
 "state_switch_windows": {"blue_cruiser": [[118, 131]]},
 "savings": {"frames_skipped": 10, "actor_frames_hidden": 14, "seconds_saved": 9.0}}
```

指紋: shotlist・overlay_fx・occluders の表が変われば再計算（job `scene.occlusion`、phase=style、`scene.fx` の後・`render.*` の前）。

### 5.2 描画への反映

| 結果 | 反映 |
|---|---|
| `hidden[actor]`（重ねて描く場合: layered） | ships レイヤーでその区間だけそのアクターを非表示にして描く |
| `all_ships_hidden`（layered） | ships レイヤーのその区間は描かず、透明フレームを書く |
| `all_ships_hidden`（beauty 1枚描き） | その区間は背景だけで描く（艦を非表示）。爆発は edit レイヤーで上に乗る |
| `partial` で cover ≥ 0.7 | そのアクターを簡略版（proxy / impostor）に落とす |
| `state_switch_windows` | 損傷状態の切り替え（intact→damaged→wreck）をこの区間の中に置く。壊れる途中を作らずに済む |
| 画面外の区間 | そのアクターを非表示 |

render の job の `args.hide = {actor: [[a,b],...]}`、`args.skip_frames = [[a,b],...]` で渡す（`render_layer.py` が受け取る）。
節約量（frames_skipped, seconds_saved）は task の `savings.occlusion` と `totals.saved_seconds` に載り、ダッシュボードに出る。

監督エージェントは逆向きにも使う: 損傷状態の切り替えや艦の差し替え（高精細 ↔ 簡略）を、隠れる区間に寄せるよう
爆発のタイミングを提案できる（`review.compare` の改善案として、定数ではなく規則として出す）。

### 5.3 安全側の決まり

- 判定は常に保守的（迷えば描く）。光源としての爆発が艦を照らす分は、艦が完全に隠れていれば見えないので省いてよい。
- 隠れ判定を使った場面は、comp 後にその区間の1フレームを抜き出し、艦が見えていないことを自動確認する
  （艦のマスク画素数が 0）。見えていたら、その区間を描き直す task を自動で足す。

## 6. ダッシュボードとサブエージェント

### 6.1 画面（`python -m harness board <run>` → http://127.0.0.1:8766/、ローカルのみ）

明るい背景、AIアプリ風。1画面に:

1. **関門バー**: G0〜G4 の状態。人が押す「合意」ボタン（G1 は storyboard、G2 はキー画像の選択、G3 は見積り表を見てから）。
2. **資源レーンのガント**: PC GPU / PC CPU / Colab L4 / AI Studio / Flow / 人 の行。予定（薄い）と実績（濃い）、遅れは赤。
3. **場面 × 工程の表**: 行 = 場面、列 = 線・様式・描画・合成・拡大。セルの色 = 状態、クリックで task の詳細。
4. **task の詳細**: アプリ・GPU・モデル・API・座標系のパス・予想と実績の時間・担当・証拠（出力のサムネイル、ログ末尾）・選んだ理由。
5. **費用パネル**: 合計時間と締め切りまでの余裕、Colab 時間、AI Studio 枚数、Flow クレジット、隠れ判定で省いた時間。
6. **人の作業トレイ**: AI Studio・Flow への手渡し（依頼文のコピー、構図ガイドのダウンロード、結果のアップロード欄）。

更新は 2 秒ごとのポーリング（`GET /api/state`）。

### 6.2 API（サブエージェントはここから仕事を取る）

| メソッド | 用途 | 誰が |
|---|---|---|
| `GET /api/plan` | production_plan.json | 全員 |
| `GET /api/state` | run_state.json + 関門 + リース | 全員 |
| `POST /api/claim {agent, role, resources[], kinds[]}` | 実行可能（依存が done・関門通過済み・資源に空き）な task を1つ割り当て、リースを返す | サブエージェント |
| `POST /api/heartbeat {task, agent}` | リース延長（既定 10 分、Colab・Flow は 30 分） | サブエージェント |
| `POST /api/report {task, agent, status, evidence[], actual_seconds, note}` | 結果。`done` は **出力ファイルが全部あるときだけ受理**（既存 outputs_exist と同じ判定）。無ければ `failed: missing outputs` | サブエージェント・人 |
| `POST /api/gate {gate, action: lock|reopen, by}` | 関門。`by` が person の時だけ受理（ダッシュボードのボタン、または人の合意を受けた Claude が `claude-on-behalf` + 人の発言の引用） | 人 |
| `POST /api/replan` | schedule をやり直す（割り当て・見積り） | 監督 |

同じ関数を MCP ツールにも出す: `plan_show`, `task_claim`, `task_heartbeat`, `task_report`, `gate_status`, `gate_lock`, `replan`。
ダッシュボードと MCP と `harness run` は、同じ `board` モジュールを通して run_state.json を読み書きする。

### 6.3 状態とリース

task の状態: `waiting`（関門待ち）→ `ready` → `claimed`（リース中）→ `running` → `done` / `failed` / `blocked` / `needs_person`。

- run_state.json の各 task に `owner`, `lease_until`, `attempts`, `actual_seconds`, `evidence` を足す。
- 書き込みは `run_state.lock` の排他（O_EXCL で作るロックファイル）+ 一時ファイル → rename。同時書き込みで壊さない。
- リース切れは `ready` に戻す（attempts +1、3回で `needs_person`）。
- `harness run` 自身も1人のワーカーとして claim/report する（local と colab の executor が担当）。既存の並列実行はそのまま。

### 6.4 役割（サブエージェント）

| role | 取る task | 備考 |
|---|---|---|
| `director` | idea.plan, replan, review.compare の結果から clip.json の修正 | 監督（OpenClaw / Claude） |
| `render_worker` | resource = pc_gpu, pc_cpu | PC 上の Claude または harness run |
| `colab_worker` | resource = colab_l4 | 1つだけ。終わったら必ずセッションを止める |
| `web_operator` | aistudio_web, flow_web | ブラウザ担当。ログインや規約の判断が要るときは `needs_person` で人に渡す |
| `reviewer` | review.compare | 参考動画と比べ、劣る点を毎回挙げ、規則（taste）に変える |

## 7. 設定

`sfcp.config.json → harness`:

```json
"gates": ["idea", "motion", "look", "plan"],
"budget": {"max_hours": 6, "max_colab_hours": 3, "max_aistudio_images": 60, "max_flow_credits": 200, "deadline": null},
"resources": {"pc_gpu": {"slots": 2, "gpu": "RTX (PC)"}, "colab_l4": {"slots": 1}},
"assign": [],
"occlusion": {"enabled": true, "alpha_opaque": 0.98, "margin_px": 2, "min_run": 3, "simplify_cover": 0.7},
"board": {"port": 8766, "lease_s": 600}
```

## 8. 実装の分担と順序（PC 側スレッド向け）

1. `harness/plan_data.py`（schedule）: jobs.json + 規則 + 見積り → production_plan.json。スキーマで検証。
2. `harness/occlusion.py` と job `scene.occlusion`、`render_layer.py` の `--hide` / `--skip-frames`。
3. `harness/board.py`（ロック付きの run_state 読み書き、claim/report/gate）と、`run.py` をそれ経由に。
4. `harness/board_server.py` + `board_ui.html`、MCP ツール追加。
5. G2: `look.keyframe`、`look.still` の依頼文と手渡し、`look/look.json`、`ext.flow`。
6. テスト: 関門を通さず本番描画が始まらないこと、claim の排他、`done` が出力なしで拒否されること、隠れ判定の合成シーン（爆発が艦を完全に覆う）で区間が出ること。
