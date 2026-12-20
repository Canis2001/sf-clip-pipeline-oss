# 艦アセット v3.2 SPEC (Pure Blender 5.3 Procedural Geometry Nodes 版)

更新: 2026-12-20  作業フォルダ: `D:\ai_tmp\turret_closeup\`

## ファイル
- 黄B (戦艦): `asset\yellow_ship_asset.blend` / `asset\yellow_ship_gn.blend` (ルート: `YELLOW_SHIP_ROOT`)
  - 寸法: `L=159.0m W=102.0m H=60.5m H/L=0.381` (旧v2退避: `asset\bak_v2\`)
  - 砲塔ソケット(全5基クリア・干渉なし): `Y_t1 (0, 22.4, 8.0)`, `Y_t2 (0, 4.2, 8.0)`, `Y_t3 (0, -46.2, 8.0, facing=pi)`, `Y_tp-1 (-29.4, 2.8, 8.0, scale=0.7)`, `Y_tp1 (29.4, 2.8, 8.0, scale=0.7)`
- 青C (槍型巡洋艦): `asset\blue_ship_asset.blend` / `asset\blue_ship_gn.blend` (ルート: `BLUE_SHIP_ROOT`)
  - 寸法: `L=151.0m W=77.6m H=35.0m H/L=0.232` (側面厚み改善済み、`side h/w=0.214`)
  - 砲塔ソケット(クリア・干渉なし): `B_t1 (0, -42.0, 8.4, scale=0.7, facing=pi)`
- 損傷パーツ: `DAMAGE_PARTS` コレクション (非表示、差替可)
- 座標・単位: m単位、`+Z`上、艦首`+Y`、`hero unit 1.0 = 140 m` (`ROOT` scale `1/140`)。取り込み時はライト `key`/`rim`/`under` とカメラ `c` を削除。
- 色: `livery.py` と同値 (黄 226,172,58 / 炭 44,46,54 / 朱 214,70,38、青 46,96,186 / 灰 150,158,172 / シアン 70,220,255)。

## 生成パイプライン (Spaceship Generator 未使用・純 Blender 5.3 GN + Cycles PBR)
- `ship_gn_lib.py`: `GN_ArmorBelt`, `GN_EmissionStrips`, `GN_WindowRows`, `GN_Greebles` (Blender 5.3 `modifier.properties.inputs` 対応)、トライブレンドパネル材 + Shader Bevel + AO クレバス汚れ + `AgX - Punchy` + Glare。
- `build_ships_v3.py`: 黄B・青Cのシルエット＋段差テラス＋大型カウル付きエンジン＋GNモジュールの構築と `.blend` 保存。
- `render_turnarounds_v3.py`: 3カメラ(`34front`/`rear`/`side`)×3照明バリアント(`varA`/`varB`/`varC`)＋黒シルエット確認。GPU必須(RTX 5070 OPTIX)。
- `check_and_sheet_v3.py`: `sfcp-fleet/harness/compare.py` 準拠の `speckle` 指標(`<= 8.0`)・コントラスト・フレーミング計算＋コンタクトシート生成。

## 数値検証結果 (`out_v3\metrics_v3.json`, `varB` CinemaFill 勝利案)
- 黄B `varB`: `34front speckle=3.37 (PASS)`, `rear speckle=1.75 (PASS)`, `side speckle=5.01 (PASS)`, `clipped=False`
- 青C `varB`: `34front speckle=0.00 (PASS)`, `rear speckle=3.24 (PASS)`, `side speckle=1.17 (PASS)` (青Cは全9/9バリアント PASS), `clipped=False`
