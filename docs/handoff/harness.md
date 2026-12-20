# ハーネス 引き継ぎ (2026-12-20 19:30 JST / Claude → Antigravity)

## 置き場
- リポジトリ: Canis2001/sf-clip-pipeline、ブランチ `claude/harness-gpu-colab-fix`(PR15 `claude/project-thread-z4036m` の cc0e8db の上に4コミット、最新 5d65700)。未マージで、PR はまだありません。
- 作業ツリー: `D:\ai_tmp\sfcp_pr15`(git worktree)。`sfcp.config.json` は git 管理外の手元設定で、upscale_python と routing.upscale=local を入れてあります。
- 試験 run: `D:\ai_tmp\sfcp_pr15\runs\demo`(参考動画 `D:\ai_tmp\ref_fleet\fleet_ref_hq.mp4` → 6カット・44ジョブ)。完成動画は `runs/demo/edit/final.mp4`(21秒、1920x1080、AI拡大済み)。
- 記録: `runs/demo/_log/`
  - `timing.jsonl`:工程ごとの時間と GPU
  - `time_table.png`:工程時間表
  - `upscale_compare.png`、`ink_compare.png`、`render_gpu_sheet.png`:比較画像
  - `step.py`:MCP ツールを1つ呼んで時間を測る道具
- 本編の `feat/fleet` と `D:\ai_tmp\sfcp-fleet` には触っていません。

## 入った機能(テスト全69本 緑)
1. 輪郭線を GPU の反転ハルに変更しました(`step4_fx/anime_look.py --ink hull` が既定。`--ink freestyle` で旧方式)。描画は12.5分から91秒になりました。
2. feat/fleet の gpucheck を移植しました(`harness/gpucheck.py`)。
   - 描画の前に3枚試し描きし、予算超えか Freestyle なら止めます。
   - 描画中と AI 拡大中も監視し、`gpu_log.jsonl` に記録します。
3. `run_jobs` を直しました。
   - `only` が何にも当たらないときはエラーにします(以前は「44/44 完了」と出て何も走りませんでした)。
   - 依存が未完了のジョブは blocked にします。
   - 集計に ran と skipped を足しました。
4. Colab 実行を直しました(`harness/executors.py` と `tools/colab_cgi.sh`)。
   - セッション有無は `colab sessions` 1回で判定し、無ければすぐ作ります。
   - 立ち上がらなければ、その run の残りもすぐ失敗にします。
   - upscale.py は毎回送ってから実行します。
   - 待ちはエラー行が出た時点で止め、上限は「180秒+フレーム数×2秒」です。
   - アップロードに時間切れを付けました。
   - WSL はログインシェル(`bash -l`)で動かします。
   - セッション一覧の読み取りは CLI 0.8 の行形式(`[name] host | Hardware: ...`)に対応しました。
5. AI 拡大を PC の GPU で動かせるようにしました。設定は `upscale_python`(環境変数 `SFCP_UPSCALE_PYTHON`)で、`C:\Users\Public\cgi_recon\.venv_up`(torch 2.11 cu128 + spandrel)を使います。Real-ESRGAN x2 の6本で226秒です。
6. Windows の ffmpeg で文字焼き込みが落ちる件を直しました(`harness/video.py` でフォントを明示)。

## 作りかけ(未完)
- **PC 全体の重い処理の上限**:`harness/slots.py` はできていますが、run.py にまだ組み込んでいません。設計は次のとおりです。
  - render.beauty と upscale の前に `slots.acquire(job, limit=harness.pc_heavy_limit(既定1))` で枠を取ります。
  - 枠が取れなければ、Colab でできるジョブは Colab に回します。
  - 終わったら `release` します。
- **upscale の自動切替(Colab 優先、だめなら PC GPU)**:未着手です。ColabExecutor の失敗を受けて LocalExecutor でやり直す経路を run.py の work() に入れる案です。
- **Colab 共有ランタイムの列**:未着手です。
  - 新規割り当ては全スレッドで拒否されていました(precondition failed)。
  - 生きていたのは "cgi"(T4)でしたが、私の転送試験の後片付けで停止してしまいました(10:1x 頃)。
  - 19:30 時点で生きているのは別スレッドの `copy8j`(T4)だけです。他スレッドの描画中のため、止めていません。
- **Colab への転送**:未解決です。
  - `colab upload` 1回で 5.8MB が9分以上進みませんでした。
  - 1MB 分割(`upbig`)にしても15分で終わりませんでした。
  - 次の候補は Drive 経由です。PC には G:\マイドライブ があります。Colab 側の Drive マウントの認証が課題です。
- **Kaggle**:PC に kaggle.json も KAGGLE_* の環境変数も、kaggle CLI もありませんでした(中身は見ていません。有無だけ確認しました)。使うにはユーザーのキーが必要です。
- **自動の分担・受け渡し・差分再計算・再開**(コーディネーター依頼の1〜5):未着手です。production_plan、ダッシュボード(claim/heartbeat)、gpucheck、ランタイム台帳を土台にする指示です。

## 見た目で残っている問題(result のコンタクトシート)
- 爆発カット S2・S3 が白い塊のまま動きません。爆発チームの `D:\ai_tmp\cut05_explosion` にある4層EXRを重ねる予定でした(未着手)。
- テロップが小さすぎます。小型機の艦影も小さいです。
- 自動カット分割は既定のしきい値0.32だと取りこぼし、0.2 だと妥当でした。
- 惑星は cut に `with` を書かないと出ません。

## 次の一手(順に)
1. slots を run.py に組み込み、upscale を「Colab → PC GPU」の自動切替にする(テストは `tests/test_run_fixes.py` の FakeColab を流用)。
2. Colab への転送を Drive 経由にする。または転送しない形(Colab 側で clone して描く `tools/colab_remote_job.sh` 型)にする。
3. 爆発EXRの重ね、テロップと小型機の大きさ。
4. コーディネーター依頼の自動分担・受け渡し・再開。

## 後片付けの状態
- Colab:このスレッドが作ったセッションは0、台帳上も開いたままのものは0です。別スレッドの `copy8j` は残しています。
- ハーネスのアプリ(127.0.0.1:8770)は、ジョブ ID dd99f499 を停止済みです。
- キーはファイルにもログにも書いていません。
