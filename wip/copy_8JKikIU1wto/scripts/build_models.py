import subprocess,sys
B=r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
S=r"D:\ai_tmp\sf-clip-pipeline\step1_models\build_from_spec.py"
D=r"D:\ai_tmp\sf-clip-pipeline\design\specs"
O=r"D:\ai_tmp\copy_8JKikIU1wto\models"
for i,(spec,name) in enumerate([("yellow_battleship_g4.json","carrier_hero")]):
    args=[B,"-b","--factory-startup","-P",S,"--",D+"\\"+spec,O,"--as",name]

    r=subprocess.run(args,capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
    print(name,r.returncode); print(r.stdout[-1500:]); print(r.stderr[-1500:])
