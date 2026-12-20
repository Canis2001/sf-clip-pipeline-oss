import ssl,sys,os,certifi,subprocess
pem=r"D:\ai_tmp\copy_8JKikIU1wto\scripts\ca.pem"
with open(pem,'w') as out:
    out.write(open(certifi.where()).read())
    for store in ("ROOT","CA"):
        for der,enc,trust in ssl.enum_certificates(store):
            if enc=="x509_asn": out.write(ssl.DER_cert_to_PEM_cert(der))
env=dict(os.environ,SSL_CERT_FILE=pem,REQUESTS_CA_BUNDLE=pem)
r=subprocess.run(["yt-dlp","--compat-options","no-certifi","--extractor-args","youtube:player_client=tv,web_safari,android_vr","-f","bv*[height<=1080]+ba/b","--merge-output-format","mp4","-o",r"D:\ai_tmp\ref_8JKikIU1wto\ref.%(ext)s","--write-info-json","https://www.youtube.com/watch?v=8JKikIU1wto"],env=env,capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
print(r.stdout[-1500:]);print(r.stderr[-1500:])
