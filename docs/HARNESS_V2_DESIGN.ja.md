# Harness v2 統合設計書（shots_v2 / 数値ゲート / カメラ語彙 / Blender 5.3 ルック）

> 状態: v2 確定設計・純 Python コア実装済み（`harness/camera_moves.py`, `harness/checks.py`, `harness/orchestrator.py`）  
> スキーマ: `schemas/shots_v2.schema.json`, `schemas/review_p1_p3.schema.json`, `schemas/orchestrator_state.schema.json`  
> 関連文書: [ORCHESTRATOR_SPEC.ja.md](ORCHESTRATOR_SPEC.ja.md)、`AIでBlenderを動かすハーネス設計と高精細CGI、AIのセンス.md`

## 1. 狙いと従来課題

従来のパイプラインには以下の分断とリスクがあった：
1. **SceneTable の二重化**:
   - `fleet_bench/scene_table.json`: 参照動画へのカメラフィット用（`cut`, `key`, `x`, `y`, `len_w`, `planet.centre/diameter_w`, `also`）
   - `fleet_fable/scene_table.json`: 画面空間配置用（`id`, `t0`, `t1`, `ships[].keys=[t,u,v,size_w,bx,by,bz,roll]`, `planet.keys`, `sun/rim`, `sky`, `beams`, `plate`）
2. **カメラ軌道の自由文・アドホック数値**: 速度スパイク・壁抜け・遮蔽・艦首の反転がレンダー後に初めて発覚していた。
3. **「センス」の外部化不足**: 構図（三分割）、主役コントラスト、艦首連続性、ファイアフライ（speckle）を事前数値ゲートで落としていなかった。
4. **自己評価バイアス**: 生成と同じ会話文脈での目視確認に頼っていた。

Harness v2 はこれらを **`shots_v2` 統合スキーマ＋CinemaTraj 型カメラ語彙＋レンダー前数値ゲート＋別コンテキスト P1〜P3 対比較** の 4 本柱で解消する。

---

## 2. 座標系規約（全ファイル共通）

| 座標系 | 定義 | 主な用途 |
| --- | --- | --- |
| `world` | 右手系、単位メートル、**`+Z` 上**、**`+Y` 艦首** | 3D 軌道、アセット、カメラ、交差・遮蔽判定 |
| `camera` | **`+X` 右**、**`+Y` 上**、**`+Z` 手前（カメラ側）** | `ships[].keys[].bow`（カメラ空間艦首ベクトル）、Blender `TRACK_NEGATIVE_Z / UP_Y` 整合 |
| `screen_norm` | **`[0, 1]`**、**左上原点**（`u` 右、`v` 下） | 三分割アンカー、画面境界、惑星エッジ `edge_norm` |

---

## 3. 統合 `shots_v2` スキーマ設計（`schemas/shots_v2.schema.json`）

`orchestrator.unify_scene_table()` が以下の 3 形式を無損失で `sfcp.shots/2` に変換する。

| 元形式 | 変換先フィールド |
| --- | --- |
| `fleet_fable/scene_table.json` | `shots[].id/t0/t1/label/light/sky/planet(edge_norm 自動算出)/ships(全艦 bow ベクトル・roll_deg・role)/beams/plate/camera_moves(drift)` |
| `fleet_bench/scene_table.json` | `shots[].id("S<cut>")/cut_number/subject/fit_reference(key,x,y,len_w,also)/planet(edge_norm 自動算出)` |
| `shots_v2`（ネイティブ） | そのままパススルー検証 |

### 主要要素
- **全艦 `bow` ベクトル**: `ships[].keys[]` はオブジェクト形式 `{t, u, v, size_w, bow: [x,y,z], roll_deg, world_pos, world_bow}` を標準とし、既存の 7〜8 要素タプル形式もスキーマ上 `oneOf` で互換受容する。
- **惑星エッジ `edge_norm`**: `{left, right, top, bottom, limb_anchor}` を明示し、画角チェックと地平線・リム構図検証で共通利用する。
- **スタイル・ルック情報**: `color_key`, `light`（`key_dir`, `key_power`, `key_color`, `rim_dir`, `rim_power`, `rim_color`, `fill_color`, `key_fill_ratio`）をショット単位で保持する。
- **レンダープロファイル参照**: `render_profile` で `profiles` 内の `preview` / `production` / `production_aces2` を切り替える。

---

## 4. CinemaTraj 型カメラ動き語彙（`harness/camera_moves.py`）

自由文ではなく、検証可能な 6 種の動き部品とパラメータ列で軌道を表現する。

| move | 主なパラメータ | 挙動 |
| --- | --- | --- |
| `static_hold` | `pos`（任意）, `target` | 位置固定で注視点を維持 |
| `orbit` | `center`/`target`, `radius_m`, `height_m`（スカラー or `[h0,h1]`）, `deg_from`, `deg_to` | 円軌道旋回 |
| `dolly` | `start_pos`/`end_pos` または `distance_m: [d0, d1]` | 前後移動（接近・後退） |
| `crane` | `pos`, `height_m: [h0, h1]`, `distance_m`（任意） | 上下クレーン移動 |
| `pan` | `pos`, `yaw_from_deg`/`yaw_to_deg`, `pitch_from_deg`/`pitch_to_deg`, `look_dist_m` | 固定点での首振り |
| `track_follow` | `target`, `offset` | 移動する主役を一定オフセットで追従 |

- イージング: `linear`, `in_out`（既定・smoothstep）, `ease_in`, `ease_out`。
- 事前検証: `validate_camera_moves()`（未定義語彙、時間逆転、重複、ギャップ警告、負の半径/レンズ）。
- 速度スパイク検証: `check_velocity_spikes()`（フレーム間速度・加速度の急変検知）。
- Blender 連携: `apply_to_blender()` は `bpy` を遅延 import する（ユニットテストは Blender 不要）。

---

## 5. レンダー前・プレビュー数値チェック（`harness/checks.py`）

重い GPU レンダーの前に、純 Python で以下を決定的に検証する。

| チェック関数 | 計測内容 | 既定の重大度 |
| --- | --- | --- |
| `check_rule_of_thirds` | 主役 `(u, v)` と指定三分割アンカーの距離 | `P2` |
| `check_framing_bounds` | 安全マージン・画面外はみ出し・主役サイズ下限/上限 | 画面外/極端サイズ=`P1`, 軽微クリップ=`P2` |
| `check_bow_vector_continuity` | ゼロベクトル・時刻逆転・キー間の急反転（>45°） | `P1` |
| `check_luminance_contrast` | 主役対背景の輝度差・コントラスト比（配列版あり） | 比<1.35=`P1`, 他=`P2` |
| `check_occlusion_intersection` | 球-球交差（めり込み）＋線分-球遮蔽（Blender BVH 注入フック `raycast_fn` 付き） | `P1` |
| `check_speckle` | 輝度サンプルまたは統計値からのファイアフライ率 | 閾値3倍超=`P1`, 他=`P2` |
| `run_pre_render_checks` | ショット全体を一括検査し、`review_p1_p3` レポートを生成 | 統合判定 |

---

## 6. Blender 5.3 プロファイル（Preview vs Production）

`orchestrator.DEFAULT_PROFILES` に標準プロファイルを定義する。

| 項目 | `preview` | `production` | `production_aces2` |
| --- | --- | --- | --- |
| エンジン | `BLENDER_EEVEE_NEXT` | `CYCLES` | `CYCLES` |
| サンプル数 | `64`（PhotoFlow 準拠） | `1024` | `1024` |
| Noise Threshold | `0.05` | `0.005` | `0.005` |
| 1フレーム上限時間 | 任意 | `60.0s` | `60.0s` |
| デノイザー | OIDN (`RGB_ALBEDO`, `FAST`) | OIDN (`RGB_ALBEDO_NORMAL`, `ACCURATE`) | OIDN (`RGB_ALBEDO_NORMAL`, `ACCURATE`) |
| Light Tree / Persistent Data | ON / ON | ON / ON | ON / ON |
| モーションブラー | OFF | ON (`shutter=0.5`) | ON (`shutter=0.5`) |
| View Transform | `AgX` (`AgX - Punchy`) | `AgX` (`AgX - Punchy`) | `ACES 2.0` (`None`) |
| 出力形式 | `PNG` 8bit | `OPEN_EXR_MULTILAYER` 16bit | `OPEN_EXR_MULTILAYER` 16bit |
| Compositor Glare | `BLOOM` (`threshold=1.2`, `mix=-0.3`) | `BLOOM` (`threshold=1.0`, `mix=-0.25`) | `BLOOM` (`threshold=1.0`, `mix=-0.25`) |
| Lens Distortion | OFF | ON (`dispersion=0.008`) | ON (`dispersion=0.008`) |
| ASC CDL | 共通グレード（全ショット統一でちらつき防止） | 共通グレード（warm key/cool shadow） | ニュートラル基準 |

---

## 7. 他モジュールとの連携契約

- `@openclaw-mcp`（`harness/mcp_server.py`）: `orchestrator`, `checks`, `camera_moves` を遅延 import し、MCP ツールへ接続。
- `@colab-infra`（`harness/slots.py`, `run.py`, `executors.py`, `runtimes.py`）: `orchestrator.claim_task(..., slot_acquire_fn=...)` でマシン横断 GPU スロット制約を共有。
- `@verifier`: `review_p1_p3.schema.json` 形式でブラインド A/B 対比較と `P1/P2/P3` 修正計画を返却。
