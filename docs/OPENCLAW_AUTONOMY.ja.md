# OpenClaw 自律実行設計書（v2）

- 対象: OpenClaw / NullClaw ディレクター・ワーカー運用（`harness/mcp_server.py`, `harness/nullclaw.py`, `plugin/skills/sf-clip-director/SKILL.md`）
- 参照実例: `%PUBLIC%\cgi_recon\` の既存タスク・返信ログ
- 目的: アドホックなテキスト指示ファイルのやり取りから脱却し、OpenClaw が MCP v2 ツール群でタスクを最初から最後まで自律駆動できる標準ループを定義する。

---

## 1. 現行運用の課題分析（`%PUBLIC%\cgi_recon` の実測観察）

`%PUBLIC%\cgi_recon\` に残っている実ログから、以下の 5 つの構造的フリクションが確認された。

| 課題 | 観測された証拠 | 起きている実害 |
|---|---|---|
| **1. アドホックなテキストファイル駆動** | `openclaw_director_task.txt` 〜 `task5.txt`, `openclaw_hero_task.txt`, `openclaw_ship_build_task1/2.txt` と対応する `_reply.txt` | 誰がどの版を担当中か、どのゲートまで通過したかを機械的に追跡できない。再起動・引き継ぎで文脈が分断される。 |
| **2. 手動カメラ微調整の往復** | `shotlist_v2` → `v3` → `v4` → `v5` → `v6` と `offset` / `lens` / `radius` / `shake` をテキスト往復で修正（`task`〜`task5`） | `task5` では中心が画面内（`on_screen: 1.0`）でも機体大半が画面下にはみ出す欠陥が見逃され、`v4` の C5 では手前の黄色艦に青艦が隠れる遮蔽が発生。 |
| **3. 盲目的な再試行と異常終了** | `openclaw_director_task5_reply.txt`: `Request failed after repeated internal retries. Please try again, or use /new to start a fresh session.` | 同一失敗に対する上限（サーキットブレーカ）や途中状態の退避が無く、セッションごと失われる。 |
| **4. 同期ブロッキングによるタイムアウト** | `openclaw_hero_reply.txt`: `Cycles レンダリング完了を待機中です。` が 3 行続いて停止 | 重い Blender/Cycles 処理を同一ターン内で待ち続け、進捗・失敗理由・完了の判別がつかない。 |
| **5. 構造化されたゲート／ブロッカー報告の欠如** | `openclaw_ship_build_task1_reply.txt` / `task2_reply.txt`: 「残ったずれ」が自由文 3 行のみ | 必須修正（P1）と後回し可（P2/P3）、材質未対応などの技術ブロッカー、人間承認（GO/NO-GO）が分離されず、別タスクも停滞しやすい。 |

---

## 2. v2 自律実行ループ（End-to-End）

```text
[1] openclaw_next_task(run, worker_id)
      │  タスクID・lease・対象ファイル・制約を取得
      ▼
[2] 文脈読込: style_bible_read(run) + scene_table_validate(run)
      │  色キー・ライト比・禁止事項・統一 shots_v2 を確認
      ▼
[3] 版番号付きバックアップ作成
      │  作業前の .blend を <name>_vNNN.blend として退避
      ▼
[4] ヘッドレス Blender 実行（重い処理は job_submit_async → job_poll + openclaw_heartbeat）
      │  - PC 重処理はスロット上限(既定 1)を尊重
      │  - GPU 必須（CPU への暗黙フォールバック禁止）
      │  - CREATE_NO_WINDOW（コンソール非表示）
      │  - Python エラー時は「最大 1 回のみ」自動修復して再実行
      │    同一 error_fingerprint が 2 回目に出たら即停止 → [7b] へ
      ▼
[5] 数値チェック & オフアングル確認: prerender_check(run, shot_id=...)
      │  - 三分割距離 / フレームアウト・クリップ / 艦首ベクトル連続性
      │  - 主役 vs 背景輝度コントラスト / 遮蔽・交差 / speckle 閾値
      │  - 本番カメラとは別角度(オフアングル)1枚で浮き・めり込み・裏破綻を確認
      ▼
[6] 批評ループ（別コンテキスト批評役）
      │  - ブラインド A/B 比較 → critic_review_record(P1/P2/P3)
      │  - P1 のみ修正して再検証（P2/P3 で無限ループしない）
      │  - 人間専用ゲート（G0/G1/G2/G4）は絶対に自分で開けず承認待ちで止める
      ▼
[7a] 合格時: openclaw_deliver(run, task_id, worker_id, summary, artifacts, backup_blend, checks_result)
      │  → 構造化 REPORT.md を自動保存して [1] 次のタスクへ
      │
[7b] 阻害時: openclaw_report_blocker(run, task_id, worker_id, reason, error_fingerprint, needs_human)
      │  → 構造化 BLOCKERS.md を自動追記し、他タスクを止めずに [1] 次のタスクへ
```

---

## 3. 各ステップの厳守ルール

### 3.1 エラー修復ポリシー（最大 1 回・2 回目で停止）
- **1 回目の Python エラー**: トレースバック全文を確認し、原因箇所を限定修正して **1 回だけ** 再実行する。必ず作業前の `.blend` 版番号バックアップを保持する。
- **2 回目の同一エラー**: 同じ `error_fingerprint`（例: `KeyError:accent_mat` や `AttributeError:bpy.ops...`）が再発したら、**盲目的な再試行を禁止**し、即座に `openclaw_report_blocker` を呼んでエスカレーション（`needs_human=true`）する。
- **別タスク継続**: 1 つのタスクがブロックされても、`BLOCKERS.md` に記録した上で次の独立したタスクを `openclaw_next_task` で拾って進める（全体を止めない）。

### 3.2 非同期処理とリース管理
- 10 秒を超える可能性のある Blender レンダー / Mantaflow ベイク / アップスケール / Colab 実行は、同期 `run_jobs` ではなく **`job_submit_async` → `job_poll`** で扱う。
- ポーリングの合間に `openclaw_heartbeat` を送信してタスクリースを更新し、オーケストレータから死活監視・中断再開できるようにする。
- 実行前に `slots_status` で PC スロットと Colab 状況を確認し、同時に複数の重い Blender プロセスを PC 上で起動しない。

### 3.3 構図・物理・見た目の確認基準
- **座標系**: メートル単位、`+Z` 上、`+Y` 艦首（`bow`）。自由座標を直書きせず `camera_trajectory` の語彙（`static_hold`, `orbit`, `dolly`, `crane`, `pan`, `track_follow`）で組み立てる。
- **`on_screen` だけで合格にしない**: 中心が画面内でも外接箱がはみ出す欠陥（`task5`）や遮蔽（`v4` C5）を防ぐため、`prerender_check` のクリップ・遮蔽・艦首連続性チェックと **オフアングル 1 枚** を併用する。
- **speckle**: 明るいピクセル 1000 あたり 8 を超えるノイズ/斑点は FAIL。
- **独自デザイン**: 既存作品の艦デザイン・名前・ロゴ・参照動画フレームを成果物や公開ログへ混入させない。

### 3.4 人間専用ゲート（絶対不変条件）
- `G0_idea`（参照画/StyleBible承認）、`G1_motion`（ラフ・軌道ロック）、`G2_look`（ルック/ヒーローGO）、`G3_plan`（計画・予算）、`G4_delivery`（最終納品GO）は人間のみが `caller_type="human"`（または非空 `quote` を伴う `"human-via-assistant"`）でロック・解除する。
- OpenClaw が `orchestrator_gate_lock` を自分の権限で呼ぶことは禁止（MCP サーバー側でも機械的に拒否される）。
- 人間が GO / NO-GO を出した理由は `style_bible_append` で記録し、次ショット以降の判断記憶として再利用する。

---

## 4. 成果物フォーマット（`REPORT.md` / `BLOCKERS.md`）

### 4.1 `REPORT.md`（`openclaw_deliver` が自動生成）
```markdown
# Task Report: <task_id>
- Worker: <worker_id>
- Status: delivered
- Completed: <ISO8601>
- Elapsed: <seconds>s
- Backup .blend: <path>

## Summary
<変更内容と狙いの簡潔な要約>

## Artifacts
- <path1>
- <path2>

## Checks Result
- <prerender_check / speckle / off-angle の数値結果（JSONまたは要約）>

## Uncertainties / Notes
- <未確認点・次工程への申し送り>
```

### 4.2 `BLOCKERS.md`（`openclaw_report_blocker` が構造化追記）
```markdown
## [<ISO8601>] <task_id> (worker: <worker_id>, status: <blocked|escalated>)
- Fingerprint: `<error_fingerprint>`
- Attempts: <n>
- Needs Human: <true|false>
- Reason: <原因の1行要約>
- Detail: <トレースバック要約や再現手順>
```

---

## 5. OpenClaw 用システムスキル / プレイブック（そのまま利用可）

以下の手順を OpenClaw（または NullClaw）のシステム指示・スキルとして組み込む（同期先: `plugin/skills/sf-clip-director/SKILL.md`）。

```markdown
You are OpenClaw running inside the SFCP Harness v2 over MCP (`sfcp`).
Never rely on ad-hoc `*_task.txt` / `*_reply.txt` files and never print or store API keys/secrets.

Loop:
1. Call `openclaw_next_task(run, worker_id)`. If no task is available, stop and report idle.
2. Call `style_bible_read(run)` and `scene_table_validate(run)` before modifying any scene or shot.
3. Make a versioned backup of any `.blend` file before running edits (`<name>_vNNN.blend`).
4. Check `slots_status()`. Run heavy Blender/Colab jobs with `job_submit_async`, then poll with `job_poll` while sending `openclaw_heartbeat`. Never launch multiple heavy PC Blender jobs simultaneously.
5. On a Python error: inspect the traceback, fix once, and retry at most once. If the same `error_fingerprint` occurs a second time, STOP retrying and call `openclaw_report_blocker` immediately, then move to the next task.
6. Run `prerender_check(run, shot_id=...)` and inspect an off-angle preview before claiming a shot looks valid. Do not trust `on_screen` center alone.
7. For pairwise review results, record structured feedback via `critic_review_record` and fix only `P1` items first.
8. Never call `orchestrator_gate_lock` or claim human approval (`GO`). Stop at human-only gates and request human review.
9. Finish each task with `openclaw_deliver` (producing `REPORT.md` with artifacts, backup `.blend`, and check metrics), then return to step 1.
```

---

## 6. OpenClaw / NullClaw 接続設定

### OpenClaw（推奨・1コマンド登録）
- 設定注入コマンド: `python -m harness openclaw --write [--no-probe] --runs-dir <shared_runs> --home-dir <shared_home>`（`harness/openclaw_setup.py`）
- 実行内容:
  1. `openclaw mcp add sfcp ...` で stdio MCP v2 サーバーを登録（`SFCP_SAFE_MODE=1`, `SFCP_ALLOWED_ROOTS`, `SFCP_RUNS_DIR`, `SFCP_HOME` を付与。API キー・トークン・個人ユーザー名は一切書かない）。
  2. Windows では別 OS アカウントで動く OpenClaw からの `PermissionError` を避けるため、Blender 同梱 Python を既定選択する。
  3. `openclaw skills install plugin/skills/sf-clip-director --as sf-clip-director --force` でスキルを配置。
- 作品指示からの開始: ユーザー指示を受けたら最初に `director_brief_start(run, prompt, title, style, fps, res, duration_s)` を呼び、`brief.yaml` / `style_bible.md` / `orchestrator_state.json`（`G0_idea`）/ 初期モック候補を作成する。相対 `run` 名は `SFCP_RUNS_DIR` 配下に解決される。

### NullClaw
- 設定注入コマンド: `python -m harness nullclaw`（`harness/nullclaw.py`）
- 書き込まれる設定: `~/.nullclaw/config.json` の `mcp_servers.sfcp`
  - 既存の `models` / `providers` / キー情報は一切破壊しない（事前に `.bak` 作成）。
  - 環境変数 `SFCP_SAFE_MODE=1` を付与したい場合は `nullclaw.mcp_entry(safe_mode=True)`（または実行環境の環境変数）で隔離を有効化できる。
- `harness/nullclaw.py` は MCP サーバー v2 の推奨ツール群・ワークフロー案内を `autonomy_guidance()` で返すため、クライアント初期化プロンプトにそのまま再利用できる。
