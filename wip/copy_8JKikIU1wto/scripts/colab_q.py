import subprocess,sys
r=subprocess.run(["wsl","bash","-lc"," ".join(sys.argv[1:])],capture_output=True,text=True,timeout=600,creationflags=subprocess.CREATE_NO_WINDOW)
print(r.stdout[-4000:]); print(r.stderr[-2000:])
