import subprocess,sys
r=subprocess.run([sys.executable,"-I",r"D:\ai_tmp\copy_8JKikIU1wto\scripts\bake.py",r"D:\ai_tmp\copy_8JKikIU1wto\bake.json"],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
print(r.stdout[-2000:],r.stderr[-3000:])
