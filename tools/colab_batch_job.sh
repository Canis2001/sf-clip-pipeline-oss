#!/bin/bash
# Runs ON the Colab GPU machine (tools/colab_batch.py starts it): the run's render jobs, each exactly as locally
# (same fx.blend, same script arguments), then packs every job's frames into out/frames.tgz.
set -u
cd /content/w
LOG=/content/w/job.log; exec > >(tee -a "$LOG") 2>&1
echo "BATCH_START $(date -u +%FT%TZ)"
tar xzf batch.tgz
apt-get -qq update >/dev/null 2>&1; apt-get -qq install -y libxrender1 libxi6 libxkbcommon0 libsm6 libgl1 libxxf86vm1 libxfixes3 libegl1 ffmpeg >/dev/null 2>&1
if [ ! -x blender/blender ]; then
  URL=https://download.blender.org/release/Blender5.3/blender-5.3.1-linux-x64.tar.xz
  wget -q "$URL" -O b.txz || { V=$(wget -qO- https://download.blender.org/release/Blender5.3/ | grep -o 'blender-5\.3\.[0-9]*-linux-x64\.tar\.xz' | sort -V | tail -1); wget -q "https://download.blender.org/release/Blender5.3/$V" -O b.txz; }
  mkdir -p blender && tar xf b.txz --strip-components=1 -C blender && rm b.txz
fi
B=/content/w/blender/blender; $B --version | head -1
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
mkdir -p out frames
python3 - <<'EOF' > jobs.sh
import json, shlex
for j in json.load(open("batch_jobs.json")):
    key = j["id"].replace(":", "_").replace("#", "_")
    a = " ".join(shlex.quote(x) for x in j["args"])
    print(f'echo "JOB {j["id"]} $(date -u +%T)"; /content/w/blender/blender -b {shlex.quote(j["blend"])} -P {shlex.quote(j["script"])} -- {a} > logs/{key}.log 2>&1; '
          f'grep -E "CULL|_FRAMES_DONE|Error|Traceback|PLANET" logs/{key}.log | tail -8; '
          f'mkdir -p frames/{key} && cp {shlex.quote(j["args"][0])}/frames/*.png frames/{key}/ && echo "JOB_OK {j["id"]} $(ls frames/{key} | wc -l)" '
          f'|| {{ echo "JOB_FAIL {j["id"]}"; tail -30 logs/{key}.log; }}')
EOF
mkdir -p logs
bash jobs.sh
cp job.log logs/ 2>/dev/null
tar czf out/frames.tgz frames logs
if grep -q JOB_FAIL job.log; then echo "BATCH_FAILED $(date -u +%FT%TZ)"; else echo "BATCH_DONE $(date -u +%FT%TZ) $(du -h out/frames.tgz | cut -f1)"; fi
