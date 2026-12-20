# 艦(黄B・青C)作り直し 引き継ぎ (Claude -> Antigravity)
更新: 2026-12-20  作業フォルダ: D:\ai_tmp\turret_closeup  (本編 sfcp-fleet は読むだけ・未変更)

## 状況
- Blender は停止済み(自分が起動した分は無し)。GPU は空き。
- ユーザー評価: 旧設計の艦は「ダサい」。細部でなくシルエットから作り直し、黄=案B(前に張り出した砲座つき双胴)、青=案C(槍の艦首)で組み直し済み。まだ「格好いい」とは確認されていない。

## ファイル(すべて D:\ai_tmp\turret_closeup)
| 物 | パス |
|---|---|
| 砲塔(黄、写実・詳細) | asset\turret_yellow_asset.blend (TURRET_ASSET / TURRET_ROOT) |
| 黄B 艦 | asset\yellow_ship_asset.blend ; GNグリーブル入り asset\yellow_ship_gn.blend |
| 青C 艦 | asset\blue_ship_asset.blend ; asset\blue_ship_gn.blend |
| 仕様 | asset\SPEC_ships.md, asset\SPEC.md(砲塔) |
| 生成スクリプト | build_turret.py(砲塔と砲塔ショット), export_asset.py(砲塔アセット出力), build_ships2.py(今の艦 v2。build_ships.py の材質・補助関数を exec で再利用), gn_greebles.py(ジオメトリノードのグリーブル), hero_render2.py(太陽1灯+透過+グロー), silhouettes.py(3案比較) |
| 比較・確認画像 | sil_both.jpg(シルエット3案×2), hero_contact3.jpg, gn_contact1_s.jpg, gn_contact2.jpg, ships_contact*.jpg |
| 砲塔ドアップ動画(1080p,36コマ) | turret_v3_1080p.mp4 |

実行例: `"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --python build_ships2.py -- yellow render` (青は blue)。続けて `gn_greebles.py -- yellow`、`hero_render2.py -- yellow`(背景は透過、D:\ai_tmp\cut_bg_fleet\out\S1\bg の EXR を ffmpeg で重ねる)。
注意: build_ships2.py は build_ships.py をファイルから読み込む。build_ships.py の box() は origin を位置に置く版(回転が効く)に修正済み。

## 寸法・座標(本編 hero_lib と合わせた)
m単位、+Z上、艦首+Y、全長約140m(hero の1.0=140m。ROOT の scale を 1/140 にすると hero 単位)。砲塔ハウス幅7m。
黄の砲塔位置: (0,22.4)(0,4.2)(0,-46.2 後ろ向き)、ポッド(±29.4,2.8)は0.7倍。青: (0,-42)に0.7倍、後ろ向き。
色は livery.py と同値(黄 226,172,58 / 炭 44,46,54 / 朱 214,70,38、青 46,96,186 / 灰 150,158,172 / シアン 70,220,255)。

## ジオメトリノード
gn_greebles.py が上向き面(法線Z>0.8)に Distribute Points on Faces → Instance on Points(箱、ランダム寸法、法線に合わせる)→ Realize を GN_Greebles オブジェクトとして追加。黄≈265個、青≈33個。動作確認済み。

## 未達・残り課題
1. Spaceship Generator は未導入(PCに無い)。ダウンロードにユーザーの許可が必要で、チャット上は許可が取れていない。入れるなら公式配布元からユーザー確認のうえ。
2. 艦の質感がまだ平らで、作例のような段差・発光ラインが足りない。黄の後部エンジンのグローは強め(Emission 8、Glare 弱めた版は gn_contact2.jpg)。
3. 背景の惑星は背景チームの EXR(暗い緑)を重ねただけ。作例は明るい青い惑星の逆光。カット別のカメラ合わせは未対応(各カットのカメラは本編の runs/fb1/work 側)。
4. 青Cは側面から見ると細すぎる。3案比較で他案(黄A/C、青A/B)も残してある。
5. 本編への取り込み(.blend→hero_lib の船体差し替え、トゥーン材への置換)は未着手。本編スレッドの作業。
6. 砲塔ドアップは完成(最低ラインとの指示)。本編の黄い艦に砲塔を実際に載せたカットは未作成。

## 次の一手
- 黄B・青Cの外観を作例(ref_194-238s.jpg など)に近づける: 面の段差(terrace)、発光ライン、エンジン塊の大型化、艦橋の窓列。
- 3カメラ(斜め前・後方・側面)で目視確認、ユーザーに画像で見せて採否をもらう。
- 採用後に SPEC_ships.md を更新し、本編スレッドへ取り込みを渡す。
