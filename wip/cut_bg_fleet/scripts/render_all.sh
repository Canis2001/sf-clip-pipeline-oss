#!/bin/bash
# usage: render_all.sh <shot> <f0> <f1>   -> out/<shot>/{bg,fleet}/####.exr
B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
cd /d/ai_tmp/cut_bg_fleet
for L in BG FLEET; do
  d=out/$1/$(echo $L | tr A-Z a-z); mkdir -p $d
  "$B" -b scenes/$1.blend -P scripts/render.py -- $L D:/ai_tmp/cut_bg_fleet/$d $2 $3 960 540 > inspect/final_$1_$L.log 2>&1
done
echo DONE $1 >> inspect/final_done.txt
