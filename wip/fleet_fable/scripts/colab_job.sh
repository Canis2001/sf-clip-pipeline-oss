#!/bin/bash
# runs ON Colab: all cuts of scene_table.json at full resolution -> out/frames.tar (DWAA EXR + proj.json)
set -u
cd /content/w
exec >> /content/w/job.log 2>&1
echo "FABLE_START $(date -u +%FT%TZ)"
cat pack.part* > pack.tgz && rm -rf ff && mkdir -p ff out && tar xzf pack.tgz -C ff || { echo FABLE_FAILED unpack; exit 1; }
apt-get -qq update >/dev/null 2>&1; apt-get -qq install -y libxrender1 libxi6 libxkbcommon0 libsm6 libgl1 libxxf86vm1 libxfixes3 libegl1 >/dev/null 2>&1
if [ ! -x blender/blender ]; then
  wget -q https://download.blender.org/release/Blender5.3/blender-5.3.1-linux-x64.tar.xz -O b.txz || { echo FABLE_FAILED blender download; exit 1; }
  mkdir -p blender && tar xf b.txz --strip-components=1 -C blender && rm b.txz
fi
blender/blender --version | head -1
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
export FLEET_ROOT=/content/w/ff FLEET_CODEC=DWAA
FAIL=0
for c in ${CUTS:-c12 c45 c6 c7 c8}; do
  echo "CUT $c $(date -u +%T)"
  blender/blender -b --factory-startup -P ff/scripts/build_cut.py -- $c > log_$c.txt 2>&1
  if grep -q "^DONE $c" log_$c.txt; then echo "CUT_OK $c $(ls ff/work/$c/*.exr | wc -l)"; else echo "CUT_FAIL $c"; tail -25 log_$c.txt; FAIL=1; fi
done
(cd ff/work && tar cf /content/w/out/frames.tar ${CUTS:-c12 c45 c6 c7 c8})
ls -la out/frames.tar
[ $FAIL = 0 ] && echo "FABLE_DONE $(date -u +%FT%TZ)" || echo "FABLE_FAILED $(date -u +%FT%TZ)"
