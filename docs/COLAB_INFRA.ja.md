# Colab・PC GPU インフラ仕様書（`COLAB_INFRA.ja.md`）

更新日: 2026-12-20 / 担当: `colab-infra`

本ドキュメントは `harness/slots.py`、`harness/run.py`、`harness/executors.py`、`harness/runtimes.py`、`tools/colab_cgi.sh`、`tools/colab_pull_job.sh` における **PC GPU スロット調停・Colab 高速転送・共有ランタイム台帳/リース・Kaggle 拡張契約** をまとめたものです。

---

## 1. スロット調停と自動フォールバック（`slots.py` + `run.py`）

### 目的
2026-12-20 に複数スレッドの Blender 描画と AI 拡大（Real-ESRGAN）が同時実行され、PC が極端に重くなる問題が発生したため、**PC 全体の重い処理を既定で 1 枠に制限**する。

### 対象ジョブ（`slots.is_heavy_job(job)`）
- `render.beauty` / `render.layer`（および `render.*`）
- `upscale`
- `fluid.bake` / `scene.bake`（および名前に `bake` を含む kind）
- `args.heavy: true` が付いた任意ジョブ

### 調停フロー（`harness/run.py`）
1. `pc_heavy_limit = max(1, int(cfg_h.get("pc_heavy_limit", 1)))`
2. `local` で重いジョブを実行する前に `slots.acquire(jid, limit=pc_heavy_limit, wait=False)` を呼ぶ。
3. **枠が空いている場合**: そのまま PC で実行し、例外・クラッシュを含め **`finally:` で必ず `slots.release(slot)`** を呼ぶ。
4. **枠が使用中の場合**:
   - オーバーフロー条件を満たすジョブ（`ColabExecutor.KINDS = {"upscale", "render.beauty"}` かつ `grants.allowed("colab")` かつ Colab ルーティング有効または `overflow_to_colab=True`）は **Colab へオーバーフロー**する。
   - それ以外のジョブ（または `--executor local` 指定時）は `slots.acquire(..., wait=True, poll=slot_poll_s, timeout=slot_wait_timeout_s)` で待機し、終了後 `finally:` で解放する。
5. `gpucheck.probe_job`（3 枚試し描き）も `slots.slot_lease("gpu_probe:...", ...)` で保護する。

### `upscale` 自動フォールバック（`Colab -> PC GPU`）
- `upscale`（または `local -> colab` へオーバーフローしたジョブ）が Colab 上で失敗した場合（認証切れ・割当拒否・Drive 未マウント・アップロード失敗など）:
  - `upscale_fallback: true`（既定）かつ `--executor colab` 強制指定でなければ、Colab のセマフォを解放してから PC GPU スロットを待機取得し、`local` で自動再試行する。
  - `run_state.json` には `executor: "local"`, `fallback_from: "colab"`, `colab_note: "..."`, `attempts: [...]` を記録する。

---

## 2. Colab 転送アーキテクチャ（5.8MB ハング対策）

2026-12-20 の実測で、PC からの直接 `colab upload` は **5.8 MB が 9 分以上進まずタイムアウト**（1 MB 分割 `upbig` でも 15 分未完了）した。そのため、用途別の 3 経路を提供する。

| モード | 設定値 | 送信物 | 適した用途 |
|---|---|---|---|
| **Drive ステージング** | `transfer_mode: "drive"` | 小さい `step5_upscale` tarball と参照パスのみ。実データは `G:\マイドライブ\sfcp_colab\` 経由 | `upscale`（1 MB 超の動画） |
| **リモート pull/clone** | `transfer_mode: "pull"` | 極小 `job_manifest.json`（4 KB 未満）＋ `colab_pull_job.sh` のみ。Colab 側が repo を `git clone` し Blender 5.3 を直接取得 | `render.beauty`（`.blend` / メディア送信ゼロ） |
| **直接アップロード** | `transfer_mode: "direct"` | 小さいファイル（既定上限 `1,048,576` B = 1 MB） | 1 MB 以下の試験ペイロード |
| **自動選択（既定）** | `transfer_mode: "auto"` | `render.beauty` で `pull_repo_url` 設定時は `pull`、`upscale` で 1 MB 超かつ `drive_root` 存在時は `drive`、それ以外は `direct` | 通常運用 |

### 整合性検証・即時失敗
- `stage_to_drive()` は `.tmp` → `os.replace()` の原子書き込み＋ `*.manifest.json`（bytes / SHA-256）を保存する。
- `collect_from_drive()` は `.sha256` サイドカーと実ファイルハッシュを照合し、不一致時は `SHA256_MISMATCH` で即失敗する。
- Colab 側で Google Drive が `/content/drive/MyDrive` に未マウントの場合、`colab_cgi.sh upvideo_drive` は `DRIVE_NOT_MOUNTED` を即返し、長いタイムアウト待ちをしない。
- `direct` モードは `strict_direct_limit: true` 設定時に 1 MB 超の直接アップロードを拒否する。

---

## 3. 共有ランタイム規律・台帳・キュー/リース（`runtimes.py`）

### 台帳の二重管理（既存互換＋スレッド間共有）
- `SFCP_HOME/runtimes.jsonl`: ハーネスアプリ／CLI 用履歴（既存形式維持）
- `SFCP_HOME/colab_ledger.jsonl`（既定 `%USERPROFILE%\.sfcp\colab_ledger.jsonl`）: 全スレッド共通台帳
  - 形式: `{"time", "action", "session", "gpu", "ok", "by", "pid", "note"}`
  - `key` / `token` / `secret` / `password` / `api_key` に該当する追加フィールドは記録前に自動除外する。

### 乗っ取り・誤停止の禁止（絶対規則）
- `is_owned_by_other(session, owner, pid)` はアクティブなリースと `colab_ledger.jsonl` を確認し、他スレッド／他プロセスの所有セッションであれば `True` を返す。
- `colab_start()` / `ColabExecutor.ensure()` は他スレッド所有セッションへの乗っ取りを拒否し、`refused` を台帳記録する。
- `colab_stop()` は `force=True` でない限り他スレッド所有セッションの停止を拒否し、`stop_refused` を台帳記録する。
- `release_all(only_owned=True)`（既定）は他スレッド所有セッション（例: `copy8j` や他担当 `cgi`）をスキップする。
- `ColabExecutor.close()` は `self.owned_session == True`（自インスタンスが `new` で作成したセッション）のみ停止する。

### キュー／リース API
- 保存先: `SFCP_HOME/runtime_leases/`（原子ロックファイル方式）
- リース: `lease_acquire` / `lease_renew` / `lease_release`（`lease_id` 一致確認）/ `lease_status` / `runtime_lease`（コンテキストマネージャ）
- キュー: `enqueue_runtime_job`（`priority` 昇順・FIFO）/ `queue_status` / `dequeue_runtime_job` / `cancel_runtime_job`

---

## 4. Kaggle Executor スタブ／設定コントラクト（`executors.py`）

- `EXECUTORS["kaggle"] = KaggleExecutor`（対象: `upscale`, `render.beauty`, `fluid.bake`）
- **秘密情報は git にもログにも一切保存しない**。
- `kaggle_readiness(cfg)` はキーの中身を読まずに、`~/.kaggle/kaggle.json`（または `KAGGLE_CONFIG_DIR/kaggle.json`）の有無、環境変数 `KAGGLE_USERNAME` / `KAGGLE_KEY` の非空有無、`kaggle` CLI の有無のみを返す。
- 未設定時は具体的な配置手順を含むエラーメッセージを返して安全に `failed` 終了する。
- 設定キー（`sfcp.config.json -> harness.kaggle`）:
  - `enabled`（既定 `false`）
  - `config_path`, `username_env`, `key_env`
  - `accelerator`（既定 `"gpuT4x2"`）
  - `dataset_slug`, `kernel_slug`, `timeout_s`, `cli`

---

## 5. 他モジュール向けインターフェース契約

### `harness.slots`
- `is_heavy_job(job) -> bool`
- `holders() -> list[dict]`
- `status(limit=1) -> {"limit", "in_use", "free", "holders"}`
- `acquire(job, limit=1, wait=False, poll=2.0, timeout=None, owner=None, meta=None) -> str | None`
- `release(slot) -> bool`
- `slot_lease(...)`（コンテキストマネージャ）

### `harness.runtimes`
- `ledger_path() -> str`
- `record_ledger(action, session, gpu=None, ok=True, by=None, note="", **extra) -> dict`
- `ledger_history(n=50) -> list[dict]`
- `session_owner(session, service="colab") -> dict | None`
- `is_owned_by_other(session, owner=None, pid=None, service="colab") -> tuple[bool, str]`
- `lease_acquire / lease_renew / lease_release / lease_status / runtime_lease`
- `enqueue_runtime_job / dequeue_runtime_job / queue_status / cancel_runtime_job`
- `colab_start / colab_stop / release_all(only_owned=True)`

### `harness.executors`
- `resolve_transfer_mode(job, cfg=None, src_path=None) -> "drive" | "pull" | "direct"`
- `stage_to_drive(local_path, run_name, job_id, cfg=None) -> dict`
- `collect_from_drive(out_dir_pc, filename, local_dst, expected_sha256=None) -> dict`
- `build_pull_manifest(run, job, ctx, cfg=None, src_sha256=None, drive_in=None, drive_out=None) -> dict`
- `kaggle_readiness(cfg=None) -> dict`
- `EXECUTORS = {"dry", "local", "colab", "kaggle", "openclaw"}`
