# shotlist.json の書き方（監督用）

単位：距離は Blender の 1 単位（だいたい 1 m のつもり）、時間は秒。座標は Z が上、Y が前方向の絶対座標。

- `fps`, `duration_s`, `resolution` … 24 / 10 / [1280, 720] が基本
- `actors` … 登場物。`shape` は `ship` か `planet`。`size` は全長（惑星は直径）。`color` は RGB 0〜1。`bank` は旋回時の傾きの強さ（ship のみ）。惑星は `pos` で固定位置。
- `paths` … 動き。
  - `{"type": "keys", "keys": [[秒, [x,y,z]], ...]}` … 通過点を滑らかに結ぶ。カットの前後も少し余裕を持たせる（負の秒や duration 以降も可）。
  - `{"type": "pursuit", "target": "blue", "lag_s": 1.6, "offset": [x,y,z], "orbit": {"radius": 45, "period_s": 5, "phase_deg": 0}}` … target の lag_s 秒前の位置を追う。orbit があると追跡軸のまわりを螺旋状に旋回する。
- `fire` … 砲撃。`t` 発射時刻、`from` 撃つ艦、`to` 狙う艦、`miss` 着弾のずれ [x,y,z]（0 で命中）、`dur` ビームの表示秒（既定 0.35）、`width` 太さ。
- `shots` … カット。`start`〜`end` 秒、`camera` は次のどれか。
  - `chase` … `target` の艦に付いて飛ぶ。`offset` = [横, 前(+)/後(-), 上]（艦の向き基準）。
  - `orbit` … `target` のまわりを回る。`radius`, `height`, `start_deg`, `deg_per_s`。
  - `fixed` … `pos` 固定。
  - `dolly` … `from` から `to` へ移動。
  - `over_shoulder` … 攻撃側 `attacker` の肩越しに `target` を見る。焦点距離は毎コマ自動で、両艦が画面中央80%に入る。
  - `follow` … `target` の向きに合わせて付いて飛ぶ（位置は平滑化しないので速い艦にも遅れない）。`with` の艦も画面に入れる。
  - `baked` … ハーネスが上の2つを毎コマの数値にしたもの（手で書かない）。
  - `keys` … 位置・注視点・焦点距離を時刻ごとに打つカメラ（x(t)）。
- カメラ群（任意）: `"cameras": {"camera1": {...}, "camera2": {...}}` で名前つきのカメラを並べ、各カメラは自分の時計で動き続ける。
  `shots` の `"camera": "camera2"` は「その間は camera2 の映像に切り替える」という切替表になる（docs/HARNESS.md）。
  - `shots` を `"auto"` にすると、緊張度（砲撃・接近）に応じた長さのカットを自動で割る。
  - 共通：`look_at`（艦名、艦名のリストなら中間点、座標も可）、`lens`（mm、小さいほど広角）、`shake`（揺れ）。

## 出力（-Out のフォルダ）
- `review.mp4` … 灰色仮形状のプレビュー動画
- `review_contact.jpg` … 1秒ごとの静止画一覧
- `framing_report.json` … カットごとに各艦が映っている割合 `on_screen`（0〜1）と平均の大きさ `size_avg`（画面の高さに対する割合）
- `motion_log.json` … 全フレームの艦とカメラの位置
- `stage1_blocking.blend` … Blender で開けるシーン
