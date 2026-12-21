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
out("AI3D_SPEC", m.get("ai3d_spec"))
out("MESH_PROVIDER", m.get("mesh_provider"))
out("TEXTURE_MODE", m.get("texture_mode"))
out("RENDER_DEVICE", m.get("render_device"))
out("HOLLYWOOD_SCRIPT", m.get("hollywood_script"))
out("HOLLYWOOD_EXTRA_ARGS", m.get("hollywood_extra_args"))
out("AUDIO_PRESET", m.get("audio_preset"))
out("EXTRACT_CUTS", m.get("extract_cuts"))
out("FPS", m.get("fps"))
out("GRADE_ENABLED", "1" if m.get("grade_enabled", True) else "0")
out("AUDIO_ENABLED", "1" if m.get("audio_enabled", True) else "0")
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

install_blender_linux() {
  apt-get -qq update >/dev/null 2>&1; apt-get -qq install -y libxrender1 libxi6 libxkbcommon0 libsm6 libgl1 libxxf86vm1 libxfixes3 libegl1 >/dev/null 2>&1
  if [ ! -x /content/w/blender/blender ]; then
    V=$(wget -qO- https://download.blender.org/release/Blender5.3/ | grep -o 'blender-5\.3\.[0-9]*-linux-x64\.tar\.xz' | sort -V | tail -1)
    wget -q "https://download.blender.org/release/Blender5.3/${V:-blender-5.3.1-linux-x64.tar.xz}" -O /content/w/b.txz || { echo "PULL_FAIL blender download"; exit 1; }
    mkdir -p /content/w/blender && tar xf /content/w/b.txz --strip-components=1 -C /content/w/blender && rm /content/w/b.txz
  fi
  B=/content/w/blender/blender; "$B" --version | head -1; nvidia-smi --query-gpu=name --format=csv,noheader
}

case "${M_KIND:-render.beauty}" in
  ai3d.*)
    step ai3d
    install_blender_linux
    cd repo; O=/content/w/out; mkdir -p "$O"
    SPEC_PATH=${AI3D_SPEC:-step1_ai3d/sample_starship_turret.json}
    if [ ! -f "$SPEC_PATH" ] && [ -n "${DRIVE_IN:-}" ] && [ -f "$DRIVE_IN" ]; then
      SPEC_PATH="$DRIVE_IN"
    fi
    PROV=${MESH_PROVIDER:-hunyuan3d_colab}
    TMODE=${TEXTURE_MODE:-preserve_pbr}
    if [ -d /content/drive/MyDrive ]; then
      export SFCP_HF_CACHE=/content/drive/MyDrive/sfcp_colab/_cache/hf
    else
      export SFCP_HF_CACHE=/content/w/cache/hf
    fi
    mkdir -p "$SFCP_HF_CACHE"
    export HF_HOME="$SFCP_HF_CACHE"
    if [ "$PROV" = "hunyuan3d_colab" ]; then
      step hy3d_deps
      pip -q install trimesh pillow numpy jsonschema >/dev/null 2>&1 || true
    fi
    STAGE_NAME=${M_KIND#ai3d.}
    [ "$STAGE_NAME" = "pipeline" ] && STAGE_NAME=all
    python3 -m step1_ai3d.runner --spec "$SPEC_PATH" --provider "$PROV" --stage "$STAGE_NAME" --texture-mode "$TMODE" --out-root "$O/ai3d" --blender-bin "$B" || { echo "PULL_FAIL ai3d"; exit 1; }
    for f in $(find "$O/ai3d" -maxdepth 2 -type f \( -name '04_clean_model.glb' -o -name '04_final_render.png' -o -name 'ai3d_manifest.json' \)); do
      cp -f "$f" "$O/$(basename "$f")"
    done
    step drive
    if [ -n "${DRIVE_OUT:-}" ] && [ -d /content/drive/MyDrive ]; then
      mkdir -p "$DRIVE_OUT"
      for f in $(find "$O/ai3d" -maxdepth 2 -type f \( -name '*.glb' -o -name '*.blend' -o -name '*.png' -o -name '*.json' \)); do
        base=$(basename "$f")
        cp "$f" "$DRIVE_OUT/$base" && sha256sum "$DRIVE_OUT/$base" > "$DRIVE_OUT/$base.sha256"
      done
      echo "DRIVE_OK $DRIVE_OUT"
    fi
    echo "PULL_DONE $(date -u +%FT%TZ)"
    exit 0
    ;;
  render.hollywood)
    step hollywood
    install_blender_linux
    cd repo; O=/content/w/out; mkdir -p "$O/raw" "$O/deliver" "$O/preview"
    RES_ARG="${RES:-1280 536}"
    FR_ARG="${FRAMES:-1 108}"
    if [[ "${HOLLYWOOD_EXTRA_ARGS:-}" == *"--preview"* ]]; then
      step hollywood_preview
      rm -f "$O/preview"/*.png "$O/preview_10cuts.jpg"
      "$B" -b --factory-startup --python-exit-code 1 -P "${HOLLYWOOD_SCRIPT}" -- --out "$O/preview" --res "$RES_ARG" --frames "$FR_ARG" --samples "${SAMPLES:-24}" --preview || { echo "PULL_FAIL hollywood preview"; exit 1; }
      pip -q install pillow >/dev/null 2>&1 || true
      python3 - "$O/preview" "$O/preview_10cuts.jpg" <<'PYEOF'
import os, sys
from PIL import Image
pdir, out_jpg = sys.argv[1], sys.argv[2]
imgs = sorted(f for f in os.listdir(pdir) if f.lower().endswith(".png"))
if not imgs:
    raise SystemExit("NO_PREVIEW_PNGS")
cols, tw, th = 5, 480, 201
rows = (len(imgs) + cols - 1) // cols
sheet = Image.new("RGB", (cols * tw + (cols + 1) * 4, rows * th + (rows + 1) * 4), (0, 0, 0))
for i, fn in enumerate(imgs[:10]):
    im = Image.open(os.path.join(pdir, fn)).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
    r, c = divmod(i, cols)
    sheet.paste(im, (4 + c * (tw + 4), 4 + r * (th + 4)))
sheet.save(out_jpg, quality=92)
print("PREVIEW_SHEET_OK", out_jpg, len(imgs), "cuts")
PYEOF
      if [ -n "${DRIVE_OUT:-}" ] && [ -d /content/drive/MyDrive ]; then
        mkdir -p "$DRIVE_OUT" && cp -f "$O/preview_10cuts.jpg" "$DRIVE_OUT/preview_10cuts.jpg" && sha256sum "$DRIVE_OUT/preview_10cuts.jpg" > "$DRIVE_OUT/preview_10cuts.jpg.sha256"
        echo "DRIVE_OK $DRIVE_OUT/preview_10cuts.jpg"
      fi
      echo "PULL_DONE $(date -u +%FT%TZ)"
      exit 0
    fi
    if [ -n "${HOLLYWOOD_SCRIPT:-}" ] && [ -f "$HOLLYWOOD_SCRIPT" ]; then
      "$B" -b --factory-startup --python-exit-code 1 -P "$HOLLYWOOD_SCRIPT" -- --out "$O/raw" --res "$RES_ARG" --frames "$FR_ARG" --samples "${SAMPLES:-24}" ${HOLLYWOOD_EXTRA_ARGS:-} || { echo "PULL_FAIL hollywood render"; exit 1; }
    else
      SL=${SHOTLIST:-examples/chase_demo/shotlist_v4.json}; RES=${RES:-"1280 536"}; FR=${FRAMES:-"1 48"}
      "$B" -b --factory-startup -P step1_models/build_models.py -- "$O/models" --no-render --greebles 0.12
      "$B" -b --factory-startup -P stage1_motion/scene_from_shotlist.py -- "$SL" "$O/motion" --no-render
      "$B" -b "$O/motion/stage1_blocking.blend" -P step3_merge/merge.py -- "$O/models/models.blend" "$O/merge" --save-only --res $RES
      "$B" -b "$O/merge/merged.blend" -P step4_fx/effects.py -- "$O/fx" --save-only
      "$B" -b "$O/fx/fx.blend" -P step4_fx/anime_look.py -- "$O/raw" --res $RES --frames $FR
    fi
    GRADE_FLAG=""; [ "${GRADE_ENABLED:-1}" = "0" ] && GRADE_FLAG="--no-grade"
    AUDIO_FLAG=""; [ "${AUDIO_ENABLED:-1}" = "0" ] && AUDIO_FLAG="--no-audio"
    PRESET_NAME=${AUDIO_PRESET:-orbital_battle}
    XCUTS=${EXTRACT_CUTS:-0}
    pip -q install pillow numpy >/dev/null 2>&1 || true
    python3 -m step4_fx.hollywood_deliver --raw-dir "$O/raw" --out-dir "$O/deliver" --fps "${FPS:-24}" --preset "$PRESET_NAME" --extract-cuts "$XCUTS" $GRADE_FLAG $AUDIO_FLAG || { echo "PULL_FAIL hollywood deliver"; exit 1; }
    for f in "$O/deliver"/*.mp4 "$O/deliver"/*.jpg "$O/deliver"/*.wav "$O/deliver"/*.json "$O/deliver"/final_C*.png; do
      [ -f "$f" ] || continue
      cp -f "$f" "$O/$(basename "$f")"
    done
    step drive
    if [ -n "${DRIVE_OUT:-}" ] && [ -d /content/drive/MyDrive ]; then
      mkdir -p "$DRIVE_OUT"
      for f in "$O/deliver"/*.mp4 "$O/deliver"/*.jpg "$O/deliver"/*.wav "$O/deliver"/*.json "$O/deliver"/final_C*.png; do
        [ -f "$f" ] || continue
        base=$(basename "$f")
        cp -f "$f" "$DRIVE_OUT/$base" && sha256sum "$DRIVE_OUT/$base" > "$DRIVE_OUT/$base.sha256"
      done
      echo "DRIVE_OK $DRIVE_OUT"
    fi
    echo "PULL_DONE $(date -u +%FT%TZ)"
    exit 0
    ;;
esac

step apt
install_blender_linux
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
