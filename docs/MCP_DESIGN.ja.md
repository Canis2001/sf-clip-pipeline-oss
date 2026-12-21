# SFCP MCP Server v2 設計仕様書

- 対象: `harness/mcp_server.py`（stdio JSON-RPC 2.0: `python -m harness mcp`）
- 対象クライアント: OpenClaw / NullClaw、Claude Code、Antigravity、その他 MCP 対応ホスト
- 互換性方針: **v1 の既存 25 ツールと `open_sfcp_file` / `storyboard` の MCP Apps UI メタデータを完全維持**した上で、v2 ツール群・リソース群・非同期ジョブ制御・`SAFE_MODE` ワークスペース隔離を追加する。

---

## 1. 全体アーキテクチャと設計原則

### 1.1 役割分割（疎結合・遅延インポート）
`mcp_server.py` は薄いプロトコル層（JSON-RPC 2.0 + 入力検証 + 安全制御 + 結果整形）に徹し、ドメインロジックは既存・新設モジュールへ **遅延インポート（lazy import）** で委譲する。

- オーケストレータ / 数値チェック / カメラ軌道: `harness.orchestrator`, `harness.checks`, `harness.camera_moves`
- 計算リソース / スロット / 非同期実行: `harness.slots`, `harness.runtimes`, `harness.run`, `harness.executors`
- 既存互換ループ: `harness.explore`, `harness.feedback`, `harness.workspace`, `harness.decompose`, `harness.styles`, `harness.taste`, `harness.video`, `harness.providers`, `harness.grants`

新設モジュールが一時的に未配置またはインポート不可な環境でも、MCP サーバー全体の起動や既存 25 ツールの呼び出しは壊れず、該当 v2 ツール呼び出し時のみ構造化されたエラーメッセージ（`Unavailable` / `ImportError`）を返す。

### 1.2 MCP タイムアウト防止（非同期 `job_id` モデル）
`%PUBLIC%\cgi_recon\openclaw_hero_reply.txt` では Cycles レンダリング完了を同期的に待ち続けて応答が途切れる問題が発生した。これを防ぐため、v2 では以下の二層構造を徹底する。

1. **短時間同期ツール**（目安 < 数秒）: スキーマ検証、軌道生成、状態取得、`style_bible` 読み書き、タスククレーム/ハートビート/納品/ブロッカー登録、批評結果保存。
2. **長時間非同期ジョブ**（Blender レンダー、Mantaflow ベイク、Colab 実行、アップスケール）:
   - `job_submit_async` がバックグラウンドスレッド（`ThreadPoolExecutor` / daemon worker）へ投入し、**即座に `{"job_id": "...", "status": "queued"}` を返す**。
   - ジョブ状態は `<run>/async_jobs/<job_id>.json`（または `SFCP_HOME/async_jobs/<job_id>.json`）に原子保存（`.tmp` → `os.replace`）。
   - クライアントは `job_poll(job_id)` で `queued` / `running` / `done` / `failed` をポーリングし、経過秒・末尾ログ・結果サマリを取得する。
   - サーバープロセス側でスロット（`slots.acquire`）と `finally: slots.release()` を確実に扱う（`run.py` / `slots.py` 経由）。

### 1.3 `SAFE_MODE` ワークスペース隔離と秘密情報保護
MCP 経由のツール呼び出しが意図しないパスや本番データ、秘密情報へアクセスしないよう、以下の保護を備える。

| 環境変数 | 既定値 | 動作 |
|---|---|---|
| `SFCP_SAFE_MODE`（または `BLENDER_MCP_SAFE_MODE`） | `0`（有効化時は `1`/`true`） | パス系引数（`run`, `video`, `scene_table`, `style_bible`, `artifact_paths` 等）を許可ルート配下に制限 |
| `SFCP_ALLOWED_ROOTS` | `REPO` と `SFCP_HOME`（および `os.getcwd()`） | `os.pathsep` 区切りの許可ルート一覧。`os.path.realpath` でシンボリックリンクと `..` トラバーサルを解決後に前方一致検証 |
| `OPENCLAW_GATEWAY_TOKEN` 等 | 環境変数のみ | API キー・トークン・PII を設定ファイル・ログ・MCP 応答・`REPORT.md` に絶対に書かない |

さらに、ツールエラーおよびログ文字列の返却時に、典型的なシークレット形式（`Bearer ...`, `api_key=...`, `token=...` 等）を簡易マスクするサニタイズフィルタを適用する。

### 1.4 人間専用ゲート（Human-Only Gate）の不変条件
AI エージェント（`openclaw`, `director`, `critic`, `worker`, `agent` 等）が勝手に「承認済み」「GO」に遷移することを防ぐ。

- `orchestrator_gate_lock` および人間承認を要する `orchestrator_transition` は、`caller_type` が `orchestrator.HUMAN_CALLER_TYPES`（`"human"` または非空 `quote` を伴う `"human-via-assistant"`）であることを必須検証する。
- `caller_type` が上記以外の呼び出し、または未指定の場合は、`GateLockError`（`PermissionError`）を送出して `isError: true` で拒否し、状態ファイルは一切変更しない。
- 実発注・送金・外部公開・既存フランチャイズ模倣は扱わない。

---

## 2. MCP リソース仕様

| URI | MIME Type | 内容 | 備考 |
|---|---|---|---|
| `ui://sfcp/viewer.html` | `text/html;profile=mcp-app` | `.sfclip` / `.sfshot` インタラクティブ絵コンテビューア | v1 完全互換 |
| `sfcp://schema/shots_v2` | `application/json` | 統一 `shots_v2.schema.json` の内容 | `schemas/` に存在する場合に返却 |
| `sfcp://schema/review_p1_p3` | `application/json` | `review_p1_p3.schema.json` の内容 | `schemas/` に存在する場合に返却 |
| `sfcp://schema/orchestrator_state` | `application/json` | `orchestrator_state.schema.json` の内容 | `schemas/` に存在する場合に返却 |

`resources/list` は常に利用可能なリソース一覧を返し、未知の URI への `resources/read` は JSON-RPC エラー `-32002` を返す（v1 互換）。

---

## 3. 役割別ツール一覧

### 3.1 グループ A: Orchestrator 制御・人間専用ゲート

| ツール名 | 必須引数 | 説明 | 委譲先（遅延インポート） |
|---|---|---|---|
| `orchestrator_state` | `run` | `G0_idea`→`G1_motion`→`G2_look`→`G3_plan`→`RENDER`→`G4_delivery`→`DONE`（異常時は `HALTED`）の現在状態、ゲート、タスク台帳、批評ラウンド、サーキットブレーカ状態を返す。任意引数: `init_if_missing`, `tasks` | `harness.orchestrator` |
| `orchestrator_transition` | `run`, `target_stage` | ステージ遷移要求・確認。未ロックの人間専用ゲートを跨ぐ遷移は非人間 `caller_type` では拒否。任意引数: `caller_type`, `actor`, `quote`, `reason` | `harness.orchestrator` |
| `orchestrator_gate_lock` | `run`, `gate`, `caller_type`, `locked_by` | 人間専用ゲート（`G0_idea`, `G1_motion`, `G2_look`, `G3_plan`, `G4_delivery`）のロック／再オープン（`action="reopen"`）。ロック時は非人間 `caller_type` を必ず拒否（状態ファイル未作成のまま拒否）。`action="reopen"` は成果物変更や予算超過時の差し戻し用途として orchestrator / human から呼び出し可能。任意引数: `quote`, `digest`, `deliverables_ready`, `action`, `reason` | `harness.orchestrator` |

### 3.2 グループ B: SceneTable / Camera / Pre-render Numeric Checks

| ツール名 | 必須引数 | 説明 | 委譲先（遅延インポート） |
|---|---|---|---|
| `scene_table_validate` | なし（`run` / `path` / `scene_table` のいずれか） | 統一 `shots_v2` / `scene_table.json` を検証（必要に応じて `unify=true` で `fleet_bench` / `fleet_fable` を `sfcp.shots/2` へ変換し検証）。任意引数: `unify`, `source_hint` | `harness.orchestrator` (`unify_scene_table`, `validate_shots_v2`) |
| `camera_trajectory` | `moves` | 決まった語彙（`static_hold`, `orbit`, `dolly`, `crane`, `pan`, `track_follow`）とパラメータから ease-in-out 付きキーフレーム列と速度スパイク検査結果を返す。任意引数: `fps`, `max_speed_mps`, `default_pos`, `default_target`, `default_lens_mm` | `harness.camera_moves` |
| `prerender_check` | なし（`run` / `shot` / `scene_table` のいずれか） | レンダー前／プレビュー数値チェックを実行（三分割距離、フレーミング/画面外クリップ、艦首ベクトル連続性、速度スパイク、惑星境界、任意 `speckle_metrics`）。`aspect` 省略時は `doc["res"]`（例: `[1280, 544]` → `2.3529`）から自動導出。任意引数: `shot_id`, `fps`, `aspect`, `max_cam_speed_mps`, `max_bow_angle_deg`, `speckle_metrics` | `harness.checks` |

### 3.3 グループ C: Pairwise Critic & StyleBible メモリ

| ツール名 | 必須引数 | 説明 | 保存先 / 委譲先 |
|---|---|---|---|
| `style_bible_read` | `run` | `<run>/style_bible.md`（色キー、ライト比、レンズ、AgX/CDL、禁止事項、過去の人間の判断）を読み出す | `<run>/style_bible.md` |
| `style_bible_append` | `run`, `decision`, `reason` | GO / NO-GO 理由や修正パターンを `style_bible.md` 末尾へ追記（既存本文を破壊しない）。任意引数: `author`, `shot_id`, `tags` | `<run>/style_bible.md` |
| `critic_review_record` | `run`, `shot_id` | 別コンテキスト批評役（`critic_context_id != generator_context_id` 検証）の P1-P3 批評レポートを構築・保存し、`orchestrator_state.json` がある場合は `schedule_critic_outcome` で `PASS`/`RETRY_P1`/`ESCALATE_HUMAN` を判定。任意引数: `round`, `check_results`, `pairwise`, `critic_context_id`, `generator_context_id`, `candidate_id`, `max_p1_retries`, `schedule` | `harness.checks` + `harness.orchestrator` + `<run>/review/<shot_id>_r<round>.json` |

### 3.4 グループ D: Compute / Colab / Slots 非同期ジョブディスパッチ

| ツール名 | 必須引数 | 説明 | 委譲先（遅延インポート） |
|---|---|---|---|
| `slots_status` | なし | PC 重処理スロットの使用状況（`limit`, `in_use`, `free`, `holders`）と Colab ランタイムの `open_sessions` / `leases` / `queue` / `recent_ledger` を返す。任意引数: `limit` | `harness.slots`, `harness.runtimes` |
| `job_submit_async` | `run` | 重い `run_jobs`（Blender render / FX bake / upscale / Colab）を非同期スレッドで開始し、即座に `job_id` を返却。任意引数: `phase`, `only`, `dry_run`, `executor` | `harness.run` |
| `job_poll` | `job_id` | 非同期ジョブの状態（`queued` / `running` / `done` / `failed`）、経過秒、末尾ログ、`summary`、`error` を返す。任意引数: `run` | `<run>/async_jobs/<job_id>.json` / `SFCP_HOME/async_jobs/` |

### 3.5 グループ E: OpenClaw Director 自律ループ（claim / heartbeat / deliver / blocker）

| ツール名 | 必須引数 | 説明 | 動作 |
|---|---|---|---|
| `openclaw_next_task` | `run`, `worker_id` | 次に着手可能な未割当タスク（または期限切れリース）をクレーム（`pc_gpu`/`local_gpu` タスクは `slots.acquire` の `slot_acquire_fn` で PC スロット上限を強制）し、`task`・`stage`・`gates`・`context`（`style_bible`, `scene_table`, `blockers_md`）・`rules` をまとめて返す。任意引数: `role`, `resource`, `lease_s`, `auto_init` | `harness.orchestrator.claim_task` + `harness.slots` |
| `openclaw_heartbeat` | `run`, `task_id`, `worker_id` | 実行中タスクのリースを延長し、任意メモを記録。任意引数: `lease_s`, `note` | `harness.orchestrator.heartbeat_task` |
| `openclaw_deliver` | `run`, `task_id`, `worker_id`, `summary` | 渡された `artifacts` およびタスクが宣言した `outputs`（`run` 相対解決）の存在を確認して納品完了を記録（`slot_release_fn` でスロット解放）し、構造化 `<run>/deliveries/<task_id>/REPORT.md` を書き出す。任意引数: `artifacts`, `backup_blend`, `checks_result`, `actual_seconds`, `note` | `harness.orchestrator.complete_task` + `REPORT.md` 生成 |
| `openclaw_report_blocker` | `run`, `task_id`, `worker_id`, `reason` | エラー失敗（`error` 指定時は `fail_task` で同一正規化署名 2 回目にサーキットブレーカ作動 → `needs_person` + `HALTED`）または直接ブロッカー（`escalate=true` または `error` 省略時は `report_blocker`）を記録し、`<run>/BLOCKERS.md` へ構造化追記。任意引数: `error`, `max_same_error`, `evidence`, `escalate` | `harness.orchestrator.fail_task` / `report_blocker` + `BLOCKERS.md` 追記 |
| `director_brief_start` | `run`, `prompt` | ユーザーの作品指示（日本語/英語）から新規ランを開始し、`brief.yaml`・`style_bible.md`・`orchestrator_state.json`（`G0_idea`）・初期モック候補（`explore.start`）を生成する。相対 `run` 名は `SFCP_RUNS_DIR` 環境変数で解決。任意引数: `title`, `style`, `fps`, `res`, `duration_s`, `answers` | `harness.orchestrator` + `harness.explore` + `harness.feedback` |

### 3.6 グループ F: `.sfclip` / `.sfshot` UI ビューア & 既存互換 25 ツール（完全維持）

| カテゴリ | ツール名（変更なし） |
|---|---|
| UI ビューア | `storyboard`（`_meta.ui.resourceUri = ui://sfcp/viewer.html`）, `open_sfcp_file`（`_meta["com.google.antigravity/ui"].entrypoints` 拡張子 `[".sfclip", ".sfshot"]`） |
| 好み・素材 | `taste_brief`, `library_search`, `feedback_record` |
| 探索・生成 | `explore_start`, `explore_pick`, `explore_add_variants`, `explore_finalize` |
| 実行・管理 | `decompose`, `run_jobs`, `status`, `mounts`, `tune`, `lock_rough` |
| 参照動画ループ | `video_study`, `video_frames`, `video_track`, `features_write`, `restyle`, `finish_set`, `result` |
| 外部サービス・権限 | `video_generate`, `permissions`, `runtimes` |

---

## 4. プロトコルとエラー規約

- プロトコル: JSON-RPC 2.0 over stdio（1 行 1 メッセージ、`UTF-8`）
- `serverInfo`: `{"name": "sfcp-harness", "version": "0.2.0"}`
- ツールエラーはプロトコルエラーにせず、`{"content": [{"type": "text", "text": "..."}], "isError": true}` で返す（v1 互換）。
- `tools/call` 時は `REQUIRED` に定義された必須引数をチェックし、不足があれば明確な `ValueError("missing required arguments: ...")` を返す。
- 未知のメソッドは `-32601`、JSON パース失敗は `-32700`、未知の `resources/read` URI は `-32002`。

---

## 5. 設定・クライアント登録

- **NullClaw / OpenClaw**: `python -m harness nullclaw`（`harness/nullclaw.py`）で `~/.nullclaw/config.json` の `mcp_servers.sfcp` を安全にマージ更新（既存の API キー等を保持し、`.bak` を作成）。
- **Antigravity / Claude Code**: `plugin/.mcp.json`、`plugin/mcp_config.json`、`plugin/skills/sf-clip-director/SKILL.md` を参照。
- **推奨 `timeout_ms`**: 短時間ツール呼び出し向けに `600000` を維持しつつ、重処理は必ず `job_submit_async` + `job_poll` を使用する。

---

## 6. テスト観点（`tests/test_mcp_v2.py`）

1. `initialize` / `tools/list` / `resources/list` / `resources/read` で v1 25 ツール + v2 新規ツールすべてが発見できること。
2. `storyboard` および `open_sfcp_file` の `_meta`（UI resourceUri、`.sfclip`/`.sfshot` entrypoint）が完全に保持されていること。
3. `REQUIRED` に基づくスキーマ検証で、必須引数不足が `isError: true` で明確に弾かれること。
4. `orchestrator_gate_lock` / 人間ゲート遷移が非人間呼び出し（`agent`, `openclaw`, `critic` 等）を拒否し、`caller_role="human"` のみ通すこと。
5. `openclaw_next_task` → `openclaw_heartbeat` → `openclaw_deliver`（`REPORT.md` 生成）および `openclaw_report_blocker`（`BLOCKERS.md` 追記＋同一エラー2回でサーキットブレーカ）のライフサイクルが完結すること。
6. `job_submit_async` → `job_poll` が即座に `job_id` を返し、完了状態までポーリングできること。
7. `SFCP_SAFE_MODE=1` で許可ルート外・パストラバーサルが拒否されること。
8. `style_bible_read` / `style_bible_append` / `critic_review_record`（P1-P3 構造化）が動作すること。
