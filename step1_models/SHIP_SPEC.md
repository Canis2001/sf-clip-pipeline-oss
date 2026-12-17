# 艦の設計仕様書（ship spec）形式

Gemini 4 が書き、`build_from_spec.py` が Blender で組み立てる JSON。同じ仕様書からは常に同じ艦ができる（決定論的）。
デザインは独自のもの。既存作品の艦・ロゴ・名称は使わない。

## 座標と単位
- 艦の全長を 1.0 とした正規化単位。艦首が +Y、上が +Z、右舷が +X。中心は全長の中点（艦尾 y=-0.5、艦首 y=+0.5）。
- 実寸は `length_m` に書く（例 180 m）。図面の寸法はすべて `length_m` を掛ければメートル。
- `mirror: true` の部品は左右対称に2つ作る（id に `_L`（-X側）と `_R` が付く）。

## 形式
```json
{
  "name": "blue_cruiser", "length_m": 180, "concept": "一文で役割と形の特徴",
  "palette": {"paint": [52, 98, 178], "trim": [120, 124, 130], "glow": [64, 140, 255]},
  "parts": [
    {"id": "hull", "type": "loft", "mat": "paint", "greeble": true,
     "stations": [[-0.5, 0.07, -0.05, 0.05, 0.4], [0.5, 0.005, -0.004, 0.004, 0.2]]},
    {"id": "wing", "type": "wing", "mirror": true, "mat": "paint", "z": 0.0, "thickness": 0.012,
     "planform": [[0.06, -0.35], [0.42, -0.48], [0.42, -0.40], [0.06, 0.0]]},
    {"id": "fin", "type": "box", "mirror": true, "mat": "paint", "pos": [0.40, -0.45, 0.03], "size": [0.006, 0.08, 0.06], "rot_deg": [0, 0, 0]},
    {"id": "canopy", "type": "cyl", "mat": "window", "pos": [0, 0.08, 0.05], "r": 0.03, "r2": 0.012, "depth": 0.1, "axis": "Y"},
    {"id": "aft_turret", "type": "turret", "pos": [0, -0.3, 0.055], "scale": 0.7, "barrels": 2, "facing": "aft"},
    {"id": "main_engines", "type": "engine", "r": 0.035, "depth": 0.1, "spots": [[0, -0.5, 0.02], [-0.045, -0.5, -0.02]]}
  ],
  "greebles": {"count": 350, "seed": 9},
  "damage": {
    "breach_points": [[0.05, -0.1, 0.05], [-0.06, 0.1, 0.04]],
    "lose_on_damage": ["antenna"],
    "detach_on_wreck": ["wing_L", "fin_L"]
  },
  "views_note": "三面図（上・横・正面）で読める寸法の根拠を短く"
}
```

## 部品の種類
| type | 意味 | 必須キー |
|---|---|---|
| loft | 八角形断面をつないだ胴体。`stations` = [y, 半幅, 下端z, 上端z, 面取り0-0.5] を艦尾→艦首の順 | stations |
| wing | 平面形（x,y の多角形、右舷側で書く）を厚み `thickness` で押し出した翼・板 | planform, z, thickness |
| box | 直方体（面取り付き）。`size` は全幅・全長・全高 | pos, size |
| cyl | 円柱/円錐台。`axis` X/Y/Z、`r2` で先細り | pos, r, depth |
| turret | 砲塔（台座＋砲身）。`facing` fore/aft | pos, scale, barrels |
| engine | 噴射口と光る面。`spots` は噴射口中心 | spots, r |

`mat`: paint / trim / dark / window。`greeble: true` の部品には細かい機械部品を自動で散らす。

## 状態（使い回すアセット）
`build_from_spec.py` は1つの仕様書から3つの状態を作る。名前は `--as`（例 `blue_hero`）を頭に付ける。
- `<as>`: 無傷
- `<as>_damaged`: `breach_points` がへこんで焦げ、`lose_on_damage` の部品が無い
- `<as>_wreck`: さらに `detach_on_wreck` の部品が外れた状態。外れた部品は `<as>_wd_<id>` として別に置かれ、爆発で飛ばせる
`effects.py` が被弾の閃光の瞬間に表示を切り替える（毎回の破壊計算をしない）。
