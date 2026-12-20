# 公開内容の一覧 (2026-12-20)

## 含めたもの
- ハーネスと各工程のコード: `main` に `feat/fleet`(654dea1)と PR15 のブランチ(cc0e8db)を統合したもの。pytest 132 件通過。
- 本編の作業ツリーで未コミットだった `step3_merge/merge.py` の変更、`assets/ships/`(仕様。.blend は `wip/turret_closeup/asset/` の新しい版のみ)、実行状態の写し `examples/fleet_bench/runs_fleet1.snapshot.json`。
- 場面表 `examples/fleet_bench/scene_table.json`、参考の書き起こし `examples/fleet_bench/reference/storyboard.json`(文字と数値のみ)。
- 各担当の作業 `wip/`: 砲塔と艦アセット(仕様、.blend 4 個、スクリプト)、5カット目の爆発(README、スクリプト)、背景と護衛艦(README、スクリプト)、2本目の完コピ(台本、WASTE、スクリプト、Colab 用スクリプト)、別ルート fleet_fable(場面表、スクリプト)、ハーネス実走修正(未統合パッチ)。
- 途中経過 `docs/progress/`: 自作レンダーの縮小版(動画 3 本、画像 9 枚、合計約 5 MB)。
- `docs/WASTE_LOG.md`、`wip/copy_8JKikIU1wto/WASTE.md`、`docs/HANDOFF_ANTIGRAVITY.md`。
- LICENSE(GPL-3.0)、NOTICE、`docs/CREDITS.md`。

## 除いたもの
- 認証情報: `keys.json` `grants.json` `.env` `sfcp.config.json`。全ブランチの全履歴と PR 本文を主要なキー形式の正規表現で走査し、検出なし(gitleaks は未導入のため自前の走査)。
- 個人情報: 過去コミットの作者メールアドレス、Windows のユーザー名、発注者の名前。公開側の履歴では置き換え済み。
- 作業ログ: `openclaw_ship_build_task*.txt`(公開側の履歴から削除)、各フォルダの `*.log`。
- 他人の参考動画、切り出したコマ、参考と並べた比較画像・比較動画・比較ページ(`ref_fleet/`、`ref_8JKikIU1wto/`、`compare_*.mp4`、`sheet_v0*.jpg`、`cmp3*.jpg` の参考列、`index.html`)。比較画像は自作側だけを切り出して `docs/progress/` に置いた。
- 大きなファイル: EXR 連番(約 2,000 枚)、流体キャッシュ(.vdb / .uni)、`runs/`(2 GB)、`assets/fx/`(1.3 GB)、`waveletNoiseTile.bin`(25 MB)、`pkg.tgz`、原寸の動画と PNG、`.blend1`。
- 音: 通し版動画の音声トラック。
- 中身を確認していない .blend: `cut05_explosion/*.blend`、`cut_bg_fleet/*.blend`、`copy_8JKikIU1wto/models/*.blend`、`fleet_fable/assets/*.blend`(スクリプトから作り直せる)。
