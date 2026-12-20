#!/bin/bash
# Runs ON Colab. Everything is pulled by Colab itself (the PC uplink is ~12 KB/s, 2026-12-20): the public repo by
# git clone, Blender from download.blender.org. Results go to Google Drive (DRIVE_OUT) and stay under /content/w/out.
# Accepts either a tiny JSON manifest (JOB_MANIFEST=/content/w/job_manifest.json) OR env vars:
#   REPO_URL  GIT_REF  SHOTLIST  FRAMES="1 1"  RES="960 540"  SAMPLES=64  DRIVE_OUT=/content/drive/MyDrive/sfcp_colab/<run>
set -u
mkdir -p /content/w && cd /content/w
LOG=/content/w/pull_job.log; exec > >(tee -a "$LOG") 2>&1
echo "PULL_START $(date -u +%FT%TZ)"
t0=$(date +%s); step() { echo "STEP $1 +$(( $(date +%s) - t0 ))s"; }

# Read optional JSON manifest (overrides env defaults; safe quoting via python3)
if [ -n "${JOB_MANIFEST:-}" ] && [ -f "$JOB_MANIFEST" ]; then
  echo "MANIFEST $JOB_MANIFEST"
  eval "$(python3 - "$JOB_MANIFEST" <<'PY'
import json, shlex, sys
m = json.load(open(sys.argv[1], encoding="utf-8"))
def out(k, v):
    if v not in (None, ""):
        print(f"{k}={shlex.quote(str(v))}")
out("M_JOB_ID", m.get("job_id"))
out("M_KIND", m.get("kind"))
out("REPO_URL", m.get("repo_url"))
out("GIT_REF", m.get("git_ref"))
out("SHOTLIST", m.get("shotlist"))
res = m.get("res")
if isinstance(res, list) and len(res) >= 2:
    out("RES", f"{int(res[0])} {int(res[1])}")
fr = m.get("frames")
if isinstance(fr, list) and len(fr) >= 2:
    out("FRAMES", f"{int(fr[0])} {int(fr[1])}")
out("SAMPLES", m.get("samples"))
out("SCALE", m.get("scale"))
out("OUT_NAME", m.get("out_name"))
out("DRIVE_IN", m.get("drive_in"))
out("DRIVE_OUT", m.get("drive_out"))
out("SRC_SHA256", m.get("src_sha256"))
PY
  )"
fi

step clone
REPO_URL=${REPO_URL:-https://github.com/Canis2001/sf-clip-pipeline-oss}
rm -rf repo && git clone -q --depth 1 "$REPO_URL" repo || { echo "PULL_FAIL clone"; exit 1; }
if [ -n "${GIT_REF:-}" ]; then
  (cd repo && git fetch -q --depth 1 origin "$GIT_REF" && git checkout -q FETCH_HEAD) || { echo "PULL_FAIL git_ref $GIT_REF"; exit 1; }
fi

if [ "${M_KIND:-render.beauty}" = "upscale" ]; then
  step upscale
  cd repo; O=/content/w/out; mkdir -p "$O" vin vup
  if [ -z "${DRIVE_IN:-}" ] || [ ! -f "$DRIVE_IN" ]; then
    echo "DRIVE_NOT_MOUNTED or missing DRIVE_IN: ${DRIVE_IN:-}"
    echo "PULL_FAIL missing drive input"
    exit 1
  fi
  if [ -n "${SRC_SHA256:-}" ]; then
    got=$(sha256sum "$DRIVE_IN" | cut -c1-64)
    [ "$got" = "$SRC_SHA256" ] || { echo "SHA256_MISMATCH ($got vs $SRC_SHA256)"; echo "PULL_FAIL sha256"; exit 1; }
  fi
  ffmpeg -y -loglevel error -i "$DRIVE_IN" vin/%04d.png || { echo "PULL_FAIL ffmpeg unpack"; exit 1; }
  pip -q install spandrel >/dev/null 2>&1 || { echo "PULL_FAIL pip spandrel"; exit 1; }
  python3 step5_upscale/upscale.py vin vup --scale "${SCALE:-2}" || { echo "PULL_FAIL upscale"; exit 1; }
  OUT_NAME=${OUT_NAME:-upscaled.mp4}
  cp vup/upscaled.mp4 "$O/$OUT_NAME" || { echo "PULL_FAIL copy output"; exit 1; }
  if [ -n "${DRIVE_OUT:-}" ] && [ -d /content/drive/MyDrive ]; then
    mkdir -p "$DRIVE_OUT" && cp "$O/$OUT_NAME" "$DRIVE_OUT/$OUT_NAME" && sha256sum "$DRIVE_OUT/$OUT_NAME" > "$DRIVE_OUT/$OUT_NAME.sha256" || { echo "PULL_FAIL drive write"; exit 1; }
    echo "DRIVE_OK $DRIVE_OUT/$OUT_NAME"
  fi
  echo "PULL_DONE $(date -u +%FT%TZ)"
  exit 0
fi

step apt
apt-get -qq update >/dev/null 2>&1; apt-get -qq install -y libxrender1 libxi6 libxkbcommon0 libsm6 libgl1 libxxf86vm1 libxfixes3 libegl1 >/dev/null 2>&1
step blender
if [ ! -x blender/blender ]; then
  V=$(wget -qO- https://download.blender.org/release/Blender5.3/ | grep -o 'blender-5\.3\.[0-9]*-linux-x64\.tar\.xz' | sort -V | tail -1)
  wget -q "https://download.blender.org/release/Blender5.3/${V:-blender-5.3.1-linux-x64.tar.xz}" -O b.txz || { echo "PULL_FAIL blender download"; exit 1; }
  mkdir -p blender && tar xf b.txz --strip-components=1 -C blender && rm b.txz
fi
B=/content/w/blender/blender; $B --version | head -1; nvidia-smi --query-gpu=name --format=csv,noheader
cd repo; O=/content/w/out; mkdir -p $O
SL=${SHOTLIST:-examples/chase_demo/shotlist_v4.json}; RES=${RES:-"960 540"}; FR=${FRAMES:-"1 1"}
step models; $B -b --factory-startup -P step1_models/build_models.py -- $O/models --no-render --greebles 0.12 2>&1 | grep -E "MODELS_SAVED|Error|Traceback"
step motion; $B -b --factory-startup -P stage1_motion/scene_from_shotlist.py -- "$SL" $O/motion --no-render 2>&1 | grep -E "STAGE1_DONE|Error|Traceback"
step merge;  $B -b $O/motion/stage1_blocking.blend -P step3_merge/merge.py -- $O/models/models.blend $O/merge --save-only --res $RES 2>&1 | grep -E "MERGE_SAVED|Error|Traceback"
step fx;     $B -b $O/merge/merged.blend -P step4_fx/effects.py -- $O/fx --save-only 2>&1 | grep -E "FX_|Error|Traceback"
step render; $B -b $O/fx/fx.blend -P step4_fx/anime_look.py -- $O/look --res $RES --frames $FR 2>&1 | grep -E "Saved:|ANIME_|Error|Traceback"
n=$(ls $O/look/frames/*.png 2>/dev/null | wc -l); echo "FRAMES $n"
[ "$n" -gt 0 ] || { echo "PULL_FAIL no frames"; exit 1; }
step drive
if [ -n "${DRIVE_OUT:-}" ] && [ -d /content/drive/MyDrive ]; then
  mkdir -p "$DRIVE_OUT" && cp $O/look/frames/*.png "$DRIVE_OUT"/ && sha256sum "$DRIVE_OUT"/*.png > "$DRIVE_OUT/frames.sha256" && echo "DRIVE_OK $DRIVE_OUT $(ls "$DRIVE_OUT"/*.png | wc -l) files"
else
  echo "DRIVE_SKIP (no /content/drive/MyDrive)"
fi
echo "PULL_DONE $(date -u +%FT%TZ)"
