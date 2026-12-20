#!/bin/bash
# Colab controller for the external-GPU render, built on the Google Colab CLI
# (https://github.com/googlecolab/google-colab-cli, `pip install google-colab-cli`; Linux/macOS only, so on Windows run it in WSL:
#   pipeline.ps1 colab ...   or   wsl bash "$(wslpath -a <repo>/tools/colab_cgi.sh)" <cmd> ...)
# env: COLAB_CLI (default: colab on PATH, else ~/.local/bin/colab)  COLAB_SESSION (default cgi)
# cmds:
#   new [GPU]                               start session "cgi" (GPU: T4|L4|A100|H100, default L4) and make /content/w
#   send <shotlist.json>                    pack code + shot list (tiny) and upload with the remote job script
#   start [RES] [SAMPLES] [FRAMES] [SCALE]  run tools/colab_remote_job.sh in the background on Colab
#   pull_send <job_manifest.json>           upload only a tiny JSON manifest (<4 KB) + colab_pull_job.sh (no .blend/media)
#   pull_start [manifest_path]              run tools/colab_pull_job.sh in the background on Colab
#   upvideo <mp4> [SCALE]                   upload a rendered clip and AI-upscale it -> /content/w/vup/upscaled.mp4
#   upvideo_drive <drive_src> [SCALE] [drive_out]
#                                           AI-upscale a clip staged on Google Drive (zero multi-MB colab upload)
#   status [LINES]                          last lines of /content/w/job.log (and pull_job.log)
#   get <remote> <local>                    download one file (8 MB parts, sha256 verified)
#   stop                                    end the session (stops GPU billing)
set -u
TMPF=$(mktemp --suffix=.py 2>/dev/null || mktemp); trap 'rm -f "$TMPF"' EXIT
C=${COLAB_CLI:-$(command -v colab || echo "$HOME/.local/bin/colab")}; S=${COLAB_SESSION:-cgi}
R=$(cd "$(dirname "$0")/.." && pwd)   # repo root, wherever it is checked out
ex() {  # run a small python snippet remotely with retries (exec has a hard timeout)
  printf "%s\n" "$1" > "$TMPF"
  for i in 1 2 3 4; do o=$(timeout 200 $C exec -s $S --timeout 150 -f "$TMPF" 2>&1)
    echo "$o" | grep -qE "colab_cli/|Connection was lost|socket is already closed" && { sleep 15; continue; }
    echo "$o" | grep -v '^\[colab\]'; return 0; done; echo EXEC_FAILED; return 1; }
up() { for i in 1 2 3; do o=$(timeout ${UP_TIMEOUT:-240} $C upload -s $S "$1" "/content/w/$(basename "$1")" 2>&1)  # a 5.8 MB upload hung >9 min (2026-12-20)
    echo "$o" | grep -q Uploaded && { echo "UP_OK $(basename "$1")"; return 0; }; echo "retry $i: $(echo "$o" | tail -2)"; sleep 5; done; echo UP_FAIL; return 1; }
upbig() {  # one 5.8 MB `colab upload` hung for >9 min (2026-12-20): send 1 MB parts (each with its own timeout and
  # retries), join them on Colab and check sha256, so a stalled part costs one retry instead of the whole clip
  local f="$1" T n want got; T=$(mktemp -d); split -b ${PART:-1M} -d -a 3 "$f" "$T/part"; n=$(ls "$T" | wc -l)
  want=$(sha256sum "$f" | cut -c1-64)
  for p in "$T"/part*; do up "$p" >/dev/null || { echo "UP_FAIL $(basename "$p")"; return 1; }; done
  got=$(ex "import subprocess; print(subprocess.run('cd /content/w && cat part??? > $(basename "$f") && rm -f part??? && sha256sum $(basename "$f")', shell=True, capture_output=True, text=True).stdout)" | grep -oE '^[0-9a-f]{64}')
  [ "$got" = "$want" ] && echo "UP_OK $(basename "$f") ($n parts, sha256 ok)" || { echo "UP_FAIL sha256 ($got vs $want)"; return 1; }; }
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
pull_send) # tiny JSON manifest (<4 KB) + pull script only; no .blend or media uploaded from PC
     T=$(mktemp -d); cp "$2" "$T/job_manifest.json"; cp "$R/tools/colab_pull_job.sh" "$T/colab_pull_job.sh"
     up "$T/job_manifest.json" && up "$T/colab_pull_job.sh" ;;
pull_start) ex "import subprocess,os
env=dict(os.environ, JOB_MANIFEST='''${2:-/content/w/job_manifest.json}''')
subprocess.Popen(['bash','-c','nohup bash /content/w/colab_pull_job.sh > /dev/null 2>&1 &'], env=env, cwd='/content/w')
print('PULL_LAUNCHED')" ;;
upvideo) # the upscaler goes up with every clip: a new session has no code (it used to wait 4 h for a file that was not there)
     T=$(mktemp -d); tar czf "$T/up_code.tgz" -C "$R" step5_upscale || { echo "UP_FAIL pack"; exit 1; }
     up "$T/up_code.tgz" || exit 1; upbig "$2" || exit 1; ex "import subprocess
cmd = \"cd /content/w && echo VIDEO_UP_START >> job.log && tar xzf up_code.tgz && rm -rf vin vup && mkdir -p vin && ffmpeg -loglevel error -i $(basename "$2") vin/%04d.png && pip -q install spandrel && python step5_upscale/upscale.py vin vup --scale ${3:-2} >> job.log 2>&1 && echo VIDEO_UP_DONE >> job.log || echo VIDEO_UP_FAIL >> job.log\"
subprocess.Popen([\"bash\", \"-c\", \"nohup bash -c \x27\" + cmd + \"\x27 >> /content/w/job.log 2>&1 &\"])
print(\"UPVIDEO_LAUNCHED\")" ;;
upvideo_drive) # Drive-staged upscale: only tiny step5_upscale tarball uploaded; media read/written on /content/drive/MyDrive
     T=$(mktemp -d); tar czf "$T/up_code.tgz" -C "$R" step5_upscale || { echo "UP_FAIL pack"; exit 1; }
     up "$T/up_code.tgz" || exit 1
     SRC_B64=$(printf '%s' "$2" | base64 | tr -d '\n')
     SCALE_B64=$(printf '%s' "${3:-2}" | base64 | tr -d '\n')
     DOUT_B64=$(printf '%s' "${4:-}" | base64 | tr -d '\n')
     ex "import base64, os, shlex, subprocess
src = base64.b64decode('$SRC_B64').decode('utf-8')
scale = base64.b64decode('$SCALE_B64').decode('utf-8')
dout = base64.b64decode('$DOUT_B64').decode('utf-8')
if not os.path.isdir('/content/drive/MyDrive'):
    print('DRIVE_NOT_MOUNTED')
elif not os.path.isfile(src):
    print('VIDEO_UP_FAIL missing drive input: ' + src)
else:
    if dout:
        os.makedirs(dout, exist_ok=True)
        copy_step = f\" && cp vup/upscaled.mp4 {shlex.quote(dout + '/upscaled.mp4')} && sha256sum {shlex.quote(dout + '/upscaled.mp4')} > {shlex.quote(dout + '/upscaled.mp4.sha256')}\"
    else:
        copy_step = ''
    cmd = f\"cd /content/w && echo VIDEO_UP_START >> job.log && tar xzf up_code.tgz && rm -rf vin vup && mkdir -p vin vup && ffmpeg -loglevel error -i {shlex.quote(src)} vin/%04d.png && pip -q install spandrel && python step5_upscale/upscale.py vin vup --scale {shlex.quote(scale)} >> job.log 2>&1{copy_step} && echo VIDEO_UP_DONE >> job.log || echo VIDEO_UP_FAIL >> job.log\"
    subprocess.Popen(['bash', '-c', 'nohup bash -c ' + shlex.quote(cmd) + ' >> /content/w/job.log 2>&1 &'])
    print('UPVIDEO_LAUNCHED')" ;;
put) up "$2" ;;   # upload one file to /content/w/<name>
run) ex "import subprocess; subprocess.Popen(['bash','-c','nohup bash /content/w/$2 > /dev/null 2>&1 &'], cwd='/content/w'); print('RUN_LAUNCHED $2')" ;;
status) ex "import subprocess; print(subprocess.run('tail -n ${2:-25} /content/w/job.log 2>/dev/null; tail -n ${2:-25} /content/w/pull_job.log 2>/dev/null; ls /content/w/out/fx/frames 2>/dev/null | wc -l', shell=True, capture_output=True, text=True).stdout)" ;;
get) # downloads can stop short with a "Downloaded" message (24.9 of 32.8 MB, 2026-12-17): split into 8 MB parts, check sha256
  P=/content/w/_parts; ex "import subprocess; print(subprocess.run('rm -rf $P && mkdir -p $P && split -b 8M -d /content/w/$2 $P/p && ls $P && sha256sum /content/w/$2', shell=True, capture_output=True, text=True).stdout)" > /tmp/cgi_parts.txt
  want=$(grep -oE '^[0-9a-f]{64}' /tmp/cgi_parts.txt); T=$(mktemp -d)
  for p in $(grep -E '^p[0-9]+$' /tmp/cgi_parts.txt); do
    for i in 1 2 3 4; do $C download -s $S "$P/$p" "$T/$p" >/dev/null 2>&1; r=$(ex "import os; print(os.path.getsize('$P/$p'))" | grep -oE '^[0-9]+$'); [ "$(stat -c %s "$T/$p" 2>/dev/null)" = "$r" ] && break; echo "part $p retry $i"; sleep 5; done
  done
  cat $(ls -d "$T"/p* | sort) > "$3"; got=$(sha256sum "$3" | cut -c1-64)
  [ -n "$want" ] && [ "$got" = "$want" ] && echo "DL_OK $2 -> $3 (sha256 ok)" || echo "DL_FAIL sha256 mismatch ($got vs $want)" ;;
stop) $C sessions 2>&1 | grep -qw "$S" && $C stop -s $S 2>&1 | tail -3 || echo "no session $S (not stopping anything)" ;;   # `colab sessions` lists sessions; `colab ls` lists files
*) sed -n 2,18p "$0" ;;
esac
