import subprocess
subprocess.Popen(['bash','-c','cd /content/w && nohup env RES=640x360 SAMPLES=16 bash job.sh > /dev/null 2>&1 &'])
print('JOB_LAUNCHED')