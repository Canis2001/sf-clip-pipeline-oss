import subprocess,sys
B=r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
r=subprocess.run([B,"-b","--factory-startup","-P",sys.argv[1],"--"]+sys.argv[2:],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
print("RC",r.returncode); print("\n".join(l for l in r.stdout.splitlines() if not l.strip().startswith(("Fra:","00:")) )[-6000:]); print(r.stderr[-3000:])
