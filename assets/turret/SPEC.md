# 黄色戦艦用 砲塔アセット 仕様
ファイル: D:\ai_tmp\turret_closeup\asset\turret_yellow_asset.blend (コレクション TURRET_ASSET、ルート TURRET_ROOT)
単位: m, +Z上, 砲塔の正面=ローカル+Y。艦のスケールへは TURRET_ROOT の scale で合わせる(砲塔ハウス幅7.0m、バルベット径約9.2m、砲身は旋回軸から+Y方向へ約13.5m)。
色: 黄=(226,172,58) 炭色=(44,46,54) 差し色=(214,70,38) (livery.py の yellow と同値)。材質はCycles用Principled。艦本編のトゥーン材へは差し替えて使う。
動かす所: turret_yaw.rotation_euler[2]=旋回 / gun_pivot.rotation_euler[0]=仰角(+で上) / recoil.location[1]=反動(後ろへ負)
砲口: mpt-0.85, mpt0.85 (子にビーム・砲口ライト、f24以降のキーあり。本編で使うなら削除か付け替え)
注意: ライト・カメラ・ワールドは含まない。ファイルの中のアニメキーは1-36コマ用なので、取り込み後に必要なら消す。
