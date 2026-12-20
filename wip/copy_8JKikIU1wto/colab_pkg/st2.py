import subprocess
print(subprocess.run('grep -E "CYCLES|BLENDER|Traceback|Error:" /content/w/job.log | grep -v EGL | head; ls /content/w/frames | wc -l; ls /content/w/frames | tail -2; date; nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader; top -bn1 | head -12 | tail -5', shell=True, capture_output=True, text=True).stdout)
