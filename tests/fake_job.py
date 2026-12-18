"""Stand-in for Blender/upscale in tests: creates the file a job promises.
usage: fake_job.py <out> [frames W H | src]"""
import os
import shutil
import subprocess
import sys

out = sys.argv[1]
if out.endswith("frames"):
    n, w, h = sys.argv[2:5]
    os.makedirs(out, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size={w}x{h}:rate=24",
                    "-frames:v", n, "-start_number", "1", os.path.join(out, "%04d.png")], check=True)
elif len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copy(sys.argv[2], out)
else:
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w").write("fake\n")
print("FAKE_OK", out)
