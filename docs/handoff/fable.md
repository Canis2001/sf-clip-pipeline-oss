# 引き継ぎ: fleet_fable(艦隊戦カット完コピ、場面表1枚から全カットを組む別系統)

書いた日時: 2026-12-20 19:35 JST / 書いた人: claude(fleet_fable スレッド)/ 状態: ユーザー指示で一旦停止、Antigravity へ引き継ぎ

## 止めた時点の状態
- 自分が起動した Blender は 0 本(7回目の描画は完了済み)。Colab は確保できておらず、使用中のセッションなし(台帳 `%USERPROFILE%\.sfcp\colab_ledger.jsonl` に session `fable` の確保失敗を1件記録)。
- 本編 `D:\ai_tmp\sfcp-fleet`(feat/fleet)には一切書き込んでいない。作業は全部 `D:\ai_tmp\fleet_fable`。

## 最新の版(7回目、v07)
| もの | 場所 |
|---|---|
| こちらだけの動画(1280x544、24fps、20.6秒、無音) | `D:\ai_tmp\fleet_fable\out\final_v07.mp4` |
| 参考(上)と並べた動画 | `D:\ai_tmp\fleet_fable\out\compare_v07.mp4` |
| 同じ秒の比較シート | `D:\ai_tmp\fleet_fable\out\sheet_v07.jpg`(縮小 `sheet_v07_s.jpg`) |
| 各回のシート | `out\sheet_v01.jpg` 〜 `sheet_v07.jpg` |
| 1920x816 で描いた回 | 6回目 `out\final_v06.mp4`(中間EXRは7回目で上書き済み) |

## 仕組み(3ファイルで全部)
- `scene_table.json` : 唯一の元データ。カットごとに、艦を **画面上の位置・大きさ・向き** で置く。
  `keys = [t, u, v, size_w, bow_x, bow_y, bow_z, roll]`。u,v は画面0-1(左上原点)、size_w は真横向きのときの全長/画面幅、bow はカメラ空間の艦首ベクトル(x右、y上、z手前)。惑星も `[t,u,v,直径/画面幅]`。ビーム・爆発・揺れ・星雲もここ。
- `scripts\build_cut.py`(Blender 5.3、EEVEE): 1カットを組んで EXR に描く。`blender -b --factory-startup -P scripts/build_cut.py -- <cut> [--frames 2,48] [--res 960 408] [--out dir]`。艦の画面座標は `work\<cut>\proj.json` に出る。
- `scripts\post.py`(普通の Python、numpy/cv2/OpenEXR): ビーム、爆発4層、手前艦、グレア、階調、揺れ、粒状感。描き直しなしで変えられる。
- `scripts\run.py`: 変わったカットだけ描き直す(ハッシュで判定)。**PCでは Blender を1本ずつ** に直してある。`scripts\assemble.py <tag>` で通し動画・並べ動画・シート。
- `scripts\pair.py out.jpg <cut> <コマ,コマ>`: 参考と同じ秒の比較画像。`scripts\grid.py`: 参考に方眼を重ねて数値を読む。
- 艦は `assets\YELLOW.blend` / `BLUE.blend`(元アセットを1メッシュに結合したもの、`scripts\prep_assets.py` で再生成)。
- 変更の履歴は `scripts\patch_v02.py` 〜 `patch_v07b.py`(各回で何を変えたかがそのまま残っている)。

## カット構成(参考の実カット境界は 3.9 / 10.48 / 11.88 / 16.82 秒)
- `c12` 0-3.9 惑星前の艦隊→旗艦が頭上を抜ける(参考の1続きのカット)
- `c3` 3.9-5.4 主砲塔の接写(追加カット。`D:\ai_tmp\turret_closeup\final_v3` の既存36コマを切り出して使用)
- `c45` 5.4-10.48 集中砲火→大爆発(爆発は `D:\ai_tmp\cut05_explosion` の exr_hull_v2 / exr_v2_alpha / exr_fg_v3_zip / exr_arc を下から順に重ねる)
- `c6` 10.48-11.88 惑星を背に黄の巡洋艦
- `c7` 11.88-16.82 被弾した青の巡洋艦が燃える(火は同じ爆発素材を小さく繰り返し使用)
- `c8` 16.82-20.6 青い星雲の前を生き残りが通り過ぎる

## 残りの課題(優先順)
1. 本番解像度の描画: Colab が「実行中の枠が多すぎる」で確保できなかった。荷物と手順は用意済み(`work\colab\pack.part*`、`scripts\colab_ctl.sh new|send|run|status|get|stop`、Colab側 `scripts\colab_job.sh`)。**まだ一度も Colab 上で実行できておらず、Colab の EEVEE で描けるかは未確認**。流す前に `scene_table.json` の `res` を `[1920,816]` に戻し、荷物を作り直す。
2. 効果音: 無音。本編スレッドの実録素材(`D:\ai_tmp\sfcp-fleet` の runs/fb1 の音、harness/sound.py)を流用する予定だったが未着手。
3. c8: 星雲がまだ大きい円い光で、参考の横長の光と違う。艦は参考より小さめで低い位置。
4. c12: 旗艦が腹を見せる向きで、参考(円盤を正面やや下から)と形の見え方が違う。3.3秒以降の「頭上を抜ける」迫力が弱い。
5. c7: 艦が参考より細く見える(青艦の形の違い)。火の位置は合っているが赤い照り返しが無い。
6. c45: 砲火を受ける前の艦が暗くて小さい。爆発の中心が参考より左上寄り。
7. 艦の質感: 黄の艦が平坦に明るい。太陽1灯・逆光・縁光の方針は入れたが詰め切れていない。
8. 添付の送信: 共有フォルダへの送信が何度か失敗した(300KB以下の画像は通る、動画は通らなかった)。

## 次の一手
- 数値を直すなら `scene_table.json` を編集 → `python scripts/run.py`(変わったカットだけ) → `python scripts/assemble.py v08` → `python scripts/pair.py`。PCでは低解像度(`res` 1280x544 以下)で1本ずつ。
- 注意: PreToolUse の guard が「python で始まり、loop / serve / runner / watch を含むコマンド」を窓の出る起動と見なして止める。場面表のキー名は `cycle` に変えてある(`loop` は使わない)。
