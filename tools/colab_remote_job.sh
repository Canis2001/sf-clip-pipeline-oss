#!/bin/bash
# Runs ON the Colab GPU machine (started in the background by colab_cgi.sh start).
# Rebuilds the whole scene from the small scripts + shot list, renders it, AI-upscales it, encodes mp4.
# env: RES="1920 1080"  SAMPLES=128  FRAMES="" (e.g. "1 240")  SCALE=2  DEVICE=OPTIX
set -u
cd /content/w
LOG=/content/w/job.log; exec > >(tee -a "$LOG") 2>&1
echo "JOB_START $(date -u +%FT%TZ)"
tar xzf code.tgz
apt-get -qq update >/dev/null 2>&1; apt-get -qq install -y libxrender1 libxi6 libxkbcommon0 libsm6 libgl1 libxxf86vm1 libxfixes3 libegl1 ffmpeg >/dev/null 2>&1
if [ ! -x blender/blender ]; then
  URL=https://download.blender.org/release/Blender5.3/blender-5.3.1-linux-x64.tar.xz
  wget -q "$URL" -O b.txz || { V=$(wget -qO- https://download.blender.org/release/Blender5.3/ | grep -o 'blender-5\.3\.[0-9]*-linux-x64\.tar\.xz' | sort -V | tail -1); wget -q "https://download.blender.org/release/Blender5.3/$V" -O b.txz; }
  mkdir -p blender && tar xf b.txz --strip-components=1 -C blender && rm b.txz
fi
B=/content/w/blender/blender; $B --version | head -1
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
RES=${RES:-"1920 1080"}; SAMPLES=${SAMPLES:-128}; SCALE=${SCALE:-2}; DEVICE=${DEVICE:-OPTIX}; FR=""
[ -n "${FRAMES:-}" ] && FR="--frames $FRAMES"
step() { echo "STEP $1 $(date -u +%T)"; }
LOOK=${LOOK:-anime}; G=1.0; [ "$LOOK" = anime ] && G=0.12
step 1_models;  $B -b --factory-startup -P step1_models/build_models.py -- out/models --no-render --greebles $G | grep -E "MODELS_SAVED|Error|Traceback"
step 2_motion;  $B -b --factory-startup -P stage1_motion/scene_from_shotlist.py -- shotlist.json out/motion --no-render | grep -E "STAGE1_DONE|FRAMING|Error|Traceback"
step 3_merge;   $B -b out/motion/stage1_blocking.blend -P step3_merge/merge.py -- out/models/models.blend out/merge --save-only --device $DEVICE | grep -E "MERGE_SAVED|Error|Traceback"
if [ "$LOOK" = anime ]; then
  step 4_fx;    $B -b out/merge/merged.blend -P step4_fx/effects.py -- out/fx --save-only | grep -E "FX_|Error|Traceback"
  step 4b_look; $B -b out/fx/fx.blend -P step4_fx/anime_look.py -- out/fx --res $RES --samples 16 $FR | grep -E "ANIME_|Error|Traceback"
else
  step 4_fx;    $B -b out/merge/merged.blend -P step4_fx/effects.py -- out/fx --res $RES --samples $SAMPLES --device $DEVICE $FR | grep -E "DEVICES|FX_|Error|Traceback"
fi
ls out/fx/frames | wc -l
ffmpeg -y -framerate 24 -pattern_type glob -i 'out/fx/frames/*.png' -c:v libx264 -crf 17 -pix_fmt yuv420p out/fx_1080p.mp4 >/dev/null 2>&1 && echo "MP4 out/fx_1080p.mp4"
step 5_upscale; pip -q install spandrel >/dev/null 2>&1; python step5_upscale/upscale.py out/fx/frames out/up --scale $SCALE
ffmpeg -y -i out/up/upscaled.mp4 -vf scale=1280:-2 -c:v libx264 -crf 23 out/up_preview_720p.mp4 >/dev/null 2>&1
ls -la out/*.mp4 out/up/*.mp4 2>/dev/null
echo "JOB_DONE $(date -u +%FT%TZ)"
