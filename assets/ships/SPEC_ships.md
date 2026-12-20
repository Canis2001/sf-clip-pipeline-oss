# 艦アセット SPEC (yellow_ship_asset.blend / blue_ship_asset.blend)
場所: D:\ai_tmp\turret_closeup\asset\
単位m・+Z上・艦首+Y・全長140m。本編 hero_lib の1.0=140m に対応(砲塔ハウス0.05=7m)。本編へ入れる時は ROOT(YELLOW_SHIP_ROOT/BLUE_SHIP_ROOT)の scale を 1/140 にする。
色は livery.py と同値: 黄(226,172,58)/炭(44,46,54)/朱(214,70,38)、青(46,96,186)/灰(150,158,172)/シアン(70,220,255)。
砲塔: TURRET_ASSET コレクションの実体(レイヤーから除外済み)を collection instance で置いている。艦ごとに別に回すなら Instance を実体化(Make Instances Real)すること。配置は hero_lib と同じ座標。
含まないもの: トゥーン材(Cyclesの写実材で作成)、爆発・損傷。プレビュー用の光 key / rim とカメラ c は取り込み時に削除。
質感: パネル線は3方向投影のブリック材(UV不要)。

公開リポジトリには .blend を `wip/turret_closeup/asset/` に 1 組だけ置いています(同じ艦の新しい版)。
