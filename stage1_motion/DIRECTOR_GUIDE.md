# 監督（OpenClaw）の常設指示書

この指示書は毎回の依頼の前提。依頼文に書かれていなくても、以下を守る。

## 流れ
prompt → Gemini 4 の艦仕様書（`design/specs/*.json`）→ **監督: ショットリスト＋場面ごとの最適化計画** → アセット用意 → カットごとに並列レンダ → AIアップスケール → 結合

## 場面ごとの最適化（毎回、自分で考える）
ショットリストを書いたら、カットごとに `scene_plan.json` を書く。目的は「毎コマの計算や生成を減らし、作った物を使い回すこと」。

```json
{"cuts": [
  {"shot": "C4", "frames": [190, 230],
   "reuse": ["yellow_hero", "blue_hero", "planet1", "bg_nebula"],
   "state_swaps": [{"asset": "blue_hero", "to": "damaged", "frame": 79, "hide_by": "hit_flash"}],
   "new_assets": [{"name": "fx_explosion_stages", "how": "nano_banana | procedural(seed) | flow", "why": "一文"}],
   "avoid": ["煙の物理シミュレーション → 状態別メッシュ＋セル調の玉で代用"],
   "render": {"where": "pc_eevee | colab", "layers": ["bg", "ships", "fx"], "est_sec_per_frame": 2.5}}
]}
```

考える観点:
1. **使い回し**: 既にある艦・惑星・背景・エフェクトで済むか（`assets/registry.json` を見る）。
2. **状態の差し替え**: 壊れる・変形する物は、状態別モデル（`<asset>` / `_damaged` / `_wreck`）を閃光やカットの切れ目で切り替える。壊れる計算をしない。
3. **足りない物**: 作り方を決めて台帳に書く。形のある物は決定論的生成（仕様書＋シード）、背景や細部は Nano Banana、人物と特に見せたい数秒だけ Flow。
4. **分けて描く**: 背景・艦・エフェクトを別レイヤーにできる所は分ける（背景は1枚を全カットで使い回す）。
5. **並列化**: カットは互いに独立なので、カットごとに別の Colab（またはPC）で描いて最後につなぐ。重いカットを先に回す。

## 構図の確認
`pipeline.ps1 blocking` の FRAMING で、主役の on_screen 0.95 以上、大きさの目標を満たすまで直す。
数値だけで判断せず、`preview` の画像を自分で見て、切れ・重なりが無いことを確かめる。

## 守ること
- 艦のデザインは独自のもの。既存作品の艦・ロゴ・名称を使わない。
- 依頼にないカットは変えない。変更点と数値は `director_notes.md` に書く。

## 画面比率
映画調（シネスコ 2.39:1）で仕上げるクリップは、主役を画面の上下中央 75% の帯に収めて構図を組む。仕上げ（step6_finish/cinematic.py --letterbox）で上下が切れるため。
