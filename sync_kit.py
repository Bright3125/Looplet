"""Rebuild bundled kit from the public source directory."""
from pathlib import Path
import base64,shutil,zipfile,re
root=Path(__file__).resolve().parent
raw=root/'Harmony/entry/src/main/resources/rawfile'
kit=root/'Looplet-Agent.zip'
with zipfile.ZipFile(kit,'w',zipfile.ZIP_DEFLATED) as z:
    for name in ['AGENTS.md','karaoke.py','metadata.example.json','compare.py','transcribe.py','example.json','example.lrc','pack.py','playlist.py','sample.txt']:
        z.write(root/'Agent'/name,name)
shutil.copy(kit,raw/kit.name)
shutil.copy(root/'Agent/AGENTS.md',root/'音乐包指南.md')
s,n=re.subn(r'(?<=application/zip;base64,)[A-Za-z0-9+/=]+',base64.b64encode(kit.read_bytes()).decode(),(root/'index.html').read_text('utf8'))
assert n==1
for p in [root,raw]:(p/'index.html').write_text(s,'utf8')
with zipfile.ZipFile(root/'Looplet-Trial.zip','w',zipfile.ZIP_DEFLATED) as z:
    z.write(root/'index.html','Looplet.html')
    z.write(kit,kit.name)
    z.write(root/'README.md','README.md')
