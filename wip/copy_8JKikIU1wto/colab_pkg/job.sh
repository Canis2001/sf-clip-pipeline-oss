#!/bin/bash
# Colab 側: Blender 取得 → 全フレームを焼く → Cycles GPU で描く → mp4
cd /content/w; exec >> job.log 2>&1
echo "JOB_START $(date)"
tar xzf pkg.tgz
if [ ! -x blender/blender ]; then
  wget -q https://download.blender.org/release/Blender5.3/blender-5.3.1-linux-x64.tar.xz -O b.tar.xz && tar xJf b.tar.xz && mv blender-5.3.1-linux-x64 blender && rm b.tar.xz
  apt-get -qq install -y libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libxkbcommon0 libsm6 > /dev/null 2>&1
fi
echo "BLENDER $(blender/blender --version | head -1)"
python3 scripts/bake_all.py bake_all.json 24 ${T0:-0} ${T1:-257}
mkdir -p frames
MODELS=/content/w/models ENGINE=CYCLES SAMPLES=${SAMPLES:-24} blender/blender -b --factory-startup -P scripts/render_cmp.py -- bake_all.json frames all ${RES:-960x540} | grep -E "RENDERED|CYCLES|Error|rror" | awk 'NR%24==1 || /CYCLES|rror/'
echo "RENDER_DONE $(ls frames | wc -l) $(date)"
ffmpeg -loglevel error -y -framerate 24 -start_number 0 -i frames/f%05d.jpg -c:v libx264 -crf 26 -pix_fmt yuv420p copy_full.mp4
echo "MP4_DONE $(ls -la copy_full.mp4) $(date)"
