import subprocess,time
out=[]
for i in range(10):
    out.append(subprocess.run('nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader',shell=True,capture_output=True,text=True).stdout.strip()); time.sleep(1)
print(out); print(subprocess.run('nproc; ls /content/w/frames | wc -l; ls -la --time-style=+%T /content/w/frames | tail -4',shell=True,capture_output=True,text=True).stdout)
