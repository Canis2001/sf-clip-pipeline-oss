# Orchestrator 仕様書（Harness v2）

> 状態: v2 確定仕様・純 Python コア実装済み（`harness/orchestrator.py`、スキーマ `schemas/orchestrator_state.schema.json`）  
> 関連文書: [HARNESS_V2_DESIGN.ja.md](HARNESS_V2_DESIGN.ja.md)、[DESIGN.ja.md](DESIGN.ja.md)、`D:\ai_tmp\sfcp-fleet\docs\PRODUCTION_PLAN.ja.md`

## 1. 役割の核心（1行定義）

**Orchestrator は「工程の関門・台帳・資源調停・差分再計算・停止条件を決定的に管理する指揮基盤」であり、絵作りやコード生成や主観批評そのものは行わない。**

LLM（Director/OpenClaw、Critic、Worker）や Blender は差し替え可能な実行役であり、すべての状態遷移・依存関係・人間承認ロック・サーキットブレーカーは `harness/orchestrator.py` が単一真実源（Single Source of Truth）として強制する。

---

## 2. 責務境界マトリクス（Orchestrator DOES vs DOES NOT）

| 責務項目 | Orchestrator（機械） | Director / OpenClaw | Worker / Blender | Critic（別コンテキスト） | Human（人） |
| --- | :---: | :---: | :---: | :---: | :---: |
| 状態遷移・関門ロック強制 | **DOES** | DOES NOT（申請のみ） | DOES NOT | DOES NOT | 承認入力 |
| 依存関係解決・DAG 差分再計算 | **DOES** | DOES NOT | DOES NOT | DOES NOT | DOES NOT |
| タスクリース（claim / heartbeat / recovery） | **DOES** | claim して実行 | claim して実行 | claim して批評 | DOES NOT |
| 計算資源・スロット調停（`slots.py` 連携） | **DOES** | DOES NOT | 枠取得後に実行 | DOES NOT | 上限変更 |
| レンダー前数値チェックの強制遮断 | **DOES**（`checks.py` 呼出） | 修正パッチ作成 | 結果報告 | 数値結果を参照 | 例外承認 |
| 別コンテキスト批評のスケジューリング（P1/P2/P3） | **DOES** | P1 のみ修正 | P1 修正を再描画 | **DOES**（対比較＋P1〜P3 出力） | 議論が割れた時 |
| 同一エラー2回サーキットブレーカー | **DOES** | 1回目の修正のみ | エラー全文返却 | DOES NOT | 解除・判断 |
| 企画意図・ショット構成・カメラ部品選択 | DOES NOT | **DOES** | DOES NOT | DOES NOT | 最終承認 |
| `.blend` 構築・GN 配置・レンダリング | DOES NOT | 呼び出し | **DOES** | DOES NOT | DOES NOT |
| 審美判断・スタイル合意・最終 GO / NO-GO | DOES NOT | 案提示 | DOES NOT | 補助（対比較） | **DOES（排他）** |

---

## 3. 状態機械（G0 → G1 → G2 → G3 → RENDER → G4 → DONE / HALTED）

```mermaid
flowchart LR
  G0[G0_idea<br/>brief.yaml / style_bible.md] -->|人間ロック| G1[G1_motion<br/>shots_v2.json / rough_lock.json]
  G1 -->|人間ロック| G2[G2_look<br/>look.json / Heroトーナメント]
  G2 -->|人間ロック| G3[G3_plan<br/>production_plan.json / 予算]
  G3 -->|全関門locked + 数値チェックPASS| R[RENDER<br/>PC GPU / Colab]
  R -->|全render task done| G4[G4_delivery<br/>edit/final.mp4]
  G4 -->|人間ロック| DONE[DONE]
  R -.->|同一エラー2回| H[HALTED<br/>needs_person]
  G2 -.->|成果物変更/予算超過| G2
```

### 各関門の成果物と解放条件

| 関門 / ステージ | 必須成果物 | 通過条件 | 通過前に許可される作業 |
| --- | --- | --- | --- |
| `G0_idea` | `brief.yaml`, `style_bible.md` | 人間が `gate_lock` | 企画・参照収集・探索 |
| `G1_motion` | `shots_v2.json`, `rough_lock.json` | 構造検証＋人間ロック | rough 系（軌道・棒絵コンテ） |
| `G2_look` | `look/look.json`, `preview/` | Hero 4案トーナメント＋数値チェック＋人間ロック | プレビュー描画・ルック検証 |
| `G3_plan` | `production_plan.json` | 予算・資源割当見積りの人間ロック | 見積り再計算のみ |
| `RENDER` | 各カット本番 EXR / 拡大 / 合成 | `G0`〜`G3` が**すべて `locked`** かつ事前数値チェック PASS | 本番描画・アップスケール |
| `G4_delivery` | `edit/final.mp4` | 出力実在＋通し確認後の人間ロック | 最終書き出し・検査 |
| `HALTED` | `circuit_breakers[]` | 人間による原因解消と再投入 | 停止（他スレッド資源は奪わない） |

---

## 4. 不変条件（Invariants）

### 4.1 人間専用関門ロック（Human-Only Gate Lock）
- `gate_lock()` は `caller_type` が `"human"` または `"human-via-assistant"` 以外の呼び出しを**必ず `GateLockError` で拒否**し、`audit_log` に `gate_lock_denied` を記録する。
- `"agent"` / `"openclaw"` / `"subagent"` / `"orchestrator"` / `"critic"` はいかなる場合も関門を通過させられない。
- `"human-via-assistant"` の場合は、人の承認発言の引用（非空の `quote`）を必須とする。
- `can_start_render()` は `G0_idea`, `G1_motion`, `G2_look`, `G3_plan` の4関門すべてが `"locked"` の時のみ `(True, "ok")` を返す。

### 4.2 成果物実在確認
- `complete_task()` は `outputs_exist_ok=False` の場合を必ず拒否する。AI の自己申告テキストだけでは完了にしない。
- 所有者（`owner`）が設定されているタスクは、その所有者以外からの `heartbeat_task` / `complete_task` を拒否する。

### 4.3 別コンテキスト批評と P1 限定リトライ
- `schedule_critic_outcome()` および `checks.build_p1_p3_report()` は、`critic_context_id` と `generator_context_id` がともに指定されていて同一である場合にエラーを発生させる（自作案への自己バイアス遮断）。
- 批評結果は `schemas/review_p1_p3.schema.json` に準拠し、`P1`（必須修正）/ `P2`（改善推奨）/ `P3`（軽微）に分類する。
- **P1 が 0 件なら即 `PASS`**（P2/P3 のみで再レンダーしない）。
- P1 が 1 件以上かつ `p1_retries < max_p1_retries`（既定 3）なら `RETRY_P1`、上限到達時は `ESCALATE_HUMAN` にする。

### 4.4 同一エラー2回サーキットブレーカー
- `fail_task()` はエラー文からタイムスタンプ・絶対パス・行番号・16進アドレス・数値を正規化して 12 文字の SHA-256 署名（`normalize_error_sig`）を算出する。
- **1回目**: `status = "ready"` に戻し、1回だけ自動修正を許可する。
- **2回目（同一署名）**: サーキットブレーカーを作動させ、`state["circuit_breakers"]` へ記録、`task.status = "needs_person"`、`state.stage = "HALTED"` として人にエスカレートする。

---

## 5. DAG 差分再計算（Fingerprint Diff-Recompute）

- `compute_task_fingerprints()` は各タスクについて `[kind, gate, outputs, resource]`・入力ファイルダイジェスト・上流依存タスクの指紋を推移的に SHA-256 ハッシュ化する。
- `diff_recompute()` は更新後のタスク定義と既存状態を比較し：
  - 指紋不変の `done` タスク → `kept`（再計算しない）
  - 指紋変化の `done` タスクおよびその下流依存 → `waiting`（`_refresh_readiness()` で再実行待ち）
  - 新規タスク → `added`
- これにより「テロップだけ変更→最終編集のみ」「S1 のカメラ変更→S1 以降のみ」を保証する。

---

## 6. 資源・スロット調停（`slots.py` 連携）

- PC の重い処理（Blender 本番描画・AI アップスケール・流体ベイク）は `@colab-infra` が管理する `harness/slots.py` のマシン横断ロック（既定 `pc_heavy_limit = 1`）に従う。
- `orchestrator.claim_task()` は `slot_acquire_fn` コールバックを受け取り、`resource in ("pc_gpu", "local_gpu")` のタスクに対して空き枠がある時のみ claim を成立させる（`None` が返ればスキップして別資源タスクを優先）。
- 枠が埋まっている場合、Colab 適格ジョブは `run.py` / `executors.py` 側のオーバーフロー経路へ回す。
- 解放は必ず `try/finally` で `slots.release()` を呼ぶ。他スレッドが所有する Colab セッションには触れない。

---

## 7. ハートビート・リース・再開復旧

- 状態の保存は `save_state()` により `O_EXCL` サイドカーロック（`.lock`）＋一時ファイル書き込み＋`os.replace` の原子的更新を行う。
- `claim_task()` は `lease_s`（既定 600 秒、Colab/長時間タスクは 1800 秒推奨）の `lease_until` を設定する。
- ワーカーは作業中 `heartbeat_task()` でリースを延長する。
- `recover_stale_leases()` は `lease_until < now` の `claimed` / `running` タスクを回収し、`attempts < max_attempts`（既定 3）なら `ready` へ戻す。上限到達時は `needs_person` に遷移させる。
- 起動し直しても `load_state()` → `recover_stale_leases()` で途中地点から安全に再開できる。
