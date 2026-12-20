#!/bin/bash
# WSL side: drive one Colab session "fable" through the shared controller. usage: colab_ctl.sh new|send|run|status|get|stop
CGI=/mnt/d/ai_tmp/sfcp-fleet/tools/colab_cgi.sh
export COLAB_SESSION=fable
W=/mnt/d/ai_tmp/fleet_fable/work/colab
case "$1" in
new) for g in L4 T4; do o=$(bash $CGI new $g 2>&1); echo "$o" | tail -4; echo "$o" | grep -q W_OK && { echo "GPU_OK $g"; exit 0; }; done; echo GPU_NONE; exit 1 ;;
send) for f in $W/pack.part* /mnt/d/ai_tmp/fleet_fable/scripts/colab_job.sh; do bash $CGI put "$f" || exit 1; done ;;
run) bash $CGI run colab_job.sh ;;
status) bash $CGI status ${2:-12} ;;
get) bash $CGI get out/frames.tar $W/frames.tar ;;
stop) bash $CGI stop ;;
esac
