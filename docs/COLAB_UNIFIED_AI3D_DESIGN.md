# Colab 統一実行アーキテクチャ設計（`sf-clip-pipeline-oss` × `step1_ai3d` × Hollywood Finishing）

## 1. 方針（ローカル Zero-Compute × Colab GPU 一本化）

ローカル PC は **薄い司令塔（OpenClaw + `sfcp` MCP + ゲート管理 + 証跡確認）** に徹し、Blender レンダリング・AI 3D メッシュ生成・リメッシュ/ベイク・アップスケール・ハリウッド仕上げといった重い処理はすべて **Google Colab GPU（L4 24GB / A100）** で実行します。

- `SFCP_NO_LOCAL_COMPUTE=1` を有効にすると、`LocalExecutor` は重いジョブ種別（`render.*` / `ai3d.*` / `upscale` / `fluid.bake`）をサブプロセス起動前に即座に拒否し、`colab` 実行へ強制誘導します。
- 既存の排他リース（`runtimes.lease_acquire`）・自動停止課金ガード（`stop_when_done=True`）・Google Drive 転送 / 8MB 分割 SHA-256 ダウンロードはそのまま流用します。

```text
[Local PC (Zero-Compute Controller)]
  OpenClaw ──► sfcp MCP (v0.3.0) ──► orchestrator (G0..G4)
     │  ※ SFCP_NO_LOCAL_COMPUTE=1 で重処理を遮断
     ▼  秘密情報を含まない <4 KB job_manifest.json を生成
[Google Drive (drive_root/sfcp_colab) / 8MB分割 colab get (SHA-256検証)]
     ▲                                        │
     │ .glb / .blend / .mp4 / timeline / json │ git clone + Blender 5.3 Linux キャッシュ
     └────────────────────────────────────────▼
[Google Colab GPU Worker (L4 / A100)]
  tools/colab_pull_job.sh (M_KIND dispatch)
   ├─ ai3d.blockout / detail / mesh / clean / pipeline  (python3 -m step1_ai3d.runner)
   ├─ render.hollywood                                   (Blender OPTIX/CUDA + step4_fx.hollywood_deliver)
   ├─ render.beauty                                      (既存 Anime/Realistic ルート)
   └─ upscale                                            (既存 step5_upscale)
```

## 2. 統合パイプライン（5ステージ）

| ステージ / Job kind | 実行モジュール | 入力 | 出力 | 備考 |
|---|---|---|---|---|
| `ai3d.blockout` | `step1_ai3d/stage1_blockout.py` | Spec JSON (`mecha_joint`, `starship_bridge`, `starship_turret`, `starship_nacelle` 等) | `01_blockout.blend`, `01_blockout*.png` | Blender `OPTIX` → `CUDA` → `CPU` 自動検出 |
| `ai3d.detail` | `step1_ai3d/stage2_detail.py` | `01_blockout.png` + Spec | `02_detail_concept*.png`, `02_part_*.png` | `harness.keys.get("gemini")` / 環境変数参照、モック時は stdlib フォールバック可 |
| `ai3d.mesh` | `step1_ai3d/stage3_mesh.py` | `02_detail_concept.png` + Spec | `03_generated_raw.glb` | 主力 `hunyuan3d_colab`（Colab GPU Python 直接実行・追加API課金なし）＋ `tripo` / `varco3d` / `hunyuan3d_comfy` / `mock` |
| `ai3d.clean` | `step1_ai3d/stage4_clean.py` | `03_generated_raw.glb` + Spec | `04_clean_model.glb`, `.blend`, wireframe, final render | `textureMode`: `preserve_pbr`（既定）/ `remesh_bake` / `clay_gunmetal` |
| `render.hollywood` | `step4_fx/hollywood_deliver.py` | 連番 PNG (+ 任意 Blender スクリプト) | `<name>.mp4`, `<name>_muted.mp4`, `battle_mix.wav`, `final_timeline_16.jpg`, `deliver_manifest.json` | PIL 高速グレーディング + 低域特化プロシージャル音響 + 有音/無音デュアル mux |

## 3. Stage 4 テクスチャ保持モード（PBR 上書き問題の解消）

1. **`preserve_pbr`（既定）**: スケール正規化・接地・`shade_smooth_by_angle` のみ適用し、元 GLB の UV と PBR マテリアルをそのまま保持。ポリゴン削減が必要な場合のみ `remesh.decimateRatio`（`< 1.0`）で UV 保持 `DECIMATE` を適用。マテリアルが無い場合のみフォールバックのガンメタルを割り当て。
2. **`remesh_bake`**: リメッシュ前に高解像度メッシュを `AI3D_HighResSource` として複製。リメッシュ後に Smart UV Project を実行し、ソースにマテリアルがあれば Cycles `DIFFUSE`（Color パスのみ、`selected_to_active=True`）で新規画像テクスチャへベイクして接続。
3. **`clay_gunmetal`**: 従来の均一サテン・ガンメタルを割り当て（シルエット検証・クレイ確認用）。

## 4. `harness/providers.py` の新 capability: `mesh`

| マウント / kind | 課金/実行 | 必要な鍵 / 権限 |
|---|---|---|
| `hunyuan3d_colab`（既定） | Colab GPU 直接実行（追加API課金なし） | `grant("colab")` |
| `tripo_mesh` | 外部 REST API | `harness.keys("tripo")` / `TRIPO_API_KEY` |
| `varco_mesh` | 外部 REST API | `harness.keys("varco")` / `VARCO_API_KEY` |
| `mock_mesh` | ゼロ依存テスト用 | なし |

## 5. 秘密情報境界・転送戦略

- `build_pull_manifest()` は生成時に再帰的サニタイザ `_strip_secrets()` を通し、`api_key` / `token` / `secret` / `password` / `credential` に一致するキーをすべて除外します。マニフェストサイズは `< 4 KB` を保証します。
- API キー（`GEMINI_API_KEY`、`TRIPO_API_KEY`、`VARCO_API_KEY`）は `job_manifest.json`・git・ログ・報告書に一切書きません。Colab 側で必要な場合はセッション実行時の環境変数または Colab Secrets を利用します。
- 大容量出力（`.glb` / `.blend` / `.mp4`）は Google Drive マウント時は `DRIVE_OUT` + `.sha256` サイドカー経由で回収し、未マウント時は既存の `colab_cgi.sh get`（8MB 分割・SHA-256 照合）へフォールバックします。
- HuggingFace モデルウェイトは `SFCP_HF_CACHE`（Drive マウント時は `/content/drive/MyDrive/sfcp_colab/_cache/hf`、未マウント時は `/content/w/cache/hf`）でキャッシュし、再ダウンロードを抑止します。

## 6. OpenClaw MCP 拡張（`v0.3.0`）

- `colab_guard_status`: `SFCP_NO_LOCAL_COMPUTE` 状態、Colab CLI・Drive・`mesh` プロバイダの準備状況を軽量に返却。
- `ai3d_colab_submit`: `<run>/ai3d/<job_id>/spec.json` と秘密情報なしプルマニフェストを生成し、`ColabExecutor` 経由で投入（`dry_run=True` 対応）。
- `colab_hollywood_submit`: `render.hollywood` ジョブのプルマニフェストを生成し、`ColabExecutor` 経由で投入（`dry_run=True` 対応）。
- `harness/openclaw_setup.py` は既定で `SFCP_NO_LOCAL_COMPUTE=1` を MCP 登録環境変数へ付与します（`--allow-local-compute` で解除可能）。

## 7. CI 互換性と段階的検証計画

- **Phase 1（本変更）**: コード統合・PBR 保持・OPTIX 自動検出・`SFCP_NO_LOCAL_COMPUTE=1`・Hollywood 仕上げ昇格・MCP v0.3.0・`unittest` 単体テスト（ローカル GPU / Blender 不要、CI 緑）。
- **Phase 2（次ステップ）**: Colab CLI ログイン確認後、Colab L4/A100 上でオリジナル艦艇パーツ 1 点（`starship_turret_001`）の実 E2E 検証。
- **Phase 3**: Colab のみで `render.hollywood` 1 クリップを生成し、OpenClaw MCP から Drive/SHA-256 回収までを実証。
