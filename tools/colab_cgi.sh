#!/bin/bash
# Colab controller for the external-GPU render, built on the Google Colab CLI
# (https://github.com/googlecolab/google-colab-cli, `pip install google-colab-cli`; Linux/macOS only, so on Windows run it in WSL:
#   pipeline.ps1 colab ...   or   wsl bash "$(wslpath -a <repo>/tools/colab_cgi.sh)" <cmd> ...)
# env: COLAB_CLI (default: colab on PATH, else ~/.local/bin/colab)  COLAB_SESSION (default cgi)
# cmds:
#   new [GPU]                 start session "cgi" (GPU: T4|L4|A100|H100, default L4) and make /content/w
#   send <shotlist.json>      pack code + shot list (tiny) and upload with the remote job script
#   start [RES] [SAMPLES] [FRAMES] [SCALE]   run tools/colab_remote_job.sh in the background on Colab
#                             e.g. start "1920 1080" 128 "" 2     or a test: start "1280 720" 32 "1 48" 2
#   status                    last lines of /content/w/job.log
#   get <remote> <local>      download one file (e.g. out/up_preview_720p.mp4)
#   upvideo <mp4> [SCALE]     upload a rendered clip (e.g. local EEVEE anime render) and AI-upscale it -> /content/w/vup/upscaled.mp4
#   stop                      end the session (stops GPU billing)
set -u
TMPF=$(mktemp --suffix=.py 2>/dev/null || mktemp); trap 'rm -f "$TMPF"' EXIT
C=${COLAB_CLI:-$(command -v colab || echo "$HOME/.local/bin/colab")}; S=${COLAB_SESSION:-cgi}
R=$(cd "$(dirname "$0")/.." && pwd)   # repo root, wherever it is checked out
ex() {  # run a small python snippet remotely with retries (exec has a hard timeout)
  printf "%s\n" "$1" > "$TMPF"
  for i in 1 2 3 4; do o=$(timeout 200 $C exec -s $S --timeout 150 -f "$TMPF" 2>&1)
    echo "$o" | grep -qE "colab_cli/|Connection was lost|socket is already closed" && { sleep 15; continue; }
    echo "$o" | grep -v '^\[colab\]'; return 0; done; echo EXEC_FAILED; return 1; }
up() { for i in 1 2 3; do o=$($C upload -s $S "$1" "/content/w/$(basename "$1")" 2>&1)
    echo "$o" | grep -q Uploaded && { echo "UP_OK $(basename "$1")"; return 0; }; echo "retry $i: $(echo "$o" | tail -2)"; sleep 5; done; echo UP_FAIL; return 1; }
case "${1:-}" in
new) timeout 300 $C new -s $S --gpu "${2:-L4}" 2>&1 | tail -3
     ex "import os,subprocess; os.makedirs('/content/w', exist_ok=True); print('W_OK', subprocess.run(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],capture_output=True,text=True).stdout.strip())" ;;
send) T=$(mktemp -d); cp "$2" "$T/shotlist.json"
     tar czf "$T/code.tgz" -C "$R" lib step1_models stage1_motion step3_merge step4_fx step5_upscale -C "$T" shotlist.json
     cp "$R/tools/colab_remote_job.sh" "$T/job.sh"; ls -la "$T/code.tgz"; up "$T/code.tgz" && up "$T/job.sh" ;;
start) ex "import subprocess,os
env=dict(os.environ, RES='''${2:-1920 1080}''', SAMPLES='${3:-128}', FRAMES='''${4:-}''', SCALE='${5:-2}')
subprocess.Popen(['bash','-c','nohup bash /content/w/job.sh > /dev/null 2>&1 &'], env=env, cwd='/content/w')
print('JOB_LAUNCHED')" ;;
upvideo) up "$2" || exit 1; ex "import subprocess
cmd = \"cd /content/w && rm -rf vin vup && mkdir -p vin && ffmpeg -loglevel error -i $(basename "$2") vin/%04d.png && pip -q install spandrel && python step5_upscale/upscale.py vin vup --scale ${3:-2} >> job.log 2>&1 && echo VIDEO_UP_DONE >> job.log\"
subprocess.Popen([\"bash\", \"-c\", \"nohup bash -c \x27\" + cmd + \"\x27 >> /content/w/job.log 2>&1 &\"])
print(\"UPVIDEO_LAUNCHED\")" ;;
status) ex "import subprocess; print(subprocess.run('tail -n ${2:-25} /content/w/job.log; ls /content/w/out/fx/frames 2>/dev/null | wc -l', shell=True, capture_output=True, text=True).stdout)" ;;
get) for i in 1 2 3; do $C download -s $S "/content/w/$2" "$3" 2>&1 | grep -q Downloaded && { echo "DL_OK $2 -> $3"; exit 0; }; echo "dl retry $i"; sleep 5; done; echo DL_FAIL ;;
stop) $C sessions 2>&1 | grep -qw "$S" && $C stop -s $S 2>&1 | tail -3 || echo "no session $S (not stopping anything)" ;;   # `colab sessions` lists sessions; `colab ls` lists files
*) sed -n 2,16p "$0" ;;
esac
