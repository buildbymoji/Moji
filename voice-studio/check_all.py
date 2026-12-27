import json, shutil, subprocess, sys, time, urllib.request, urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def log(s): print(s,flush=True)
def get(url,timeout=5):
    with urllib.request.urlopen(url,timeout=timeout) as r: return r.read()
base="http://127.0.0.1:7862"
log("Disk free: %.2f GB"%(shutil.disk_usage(ROOT).free/1e9))
for p in ("/proc/meminfo","/sys/fs/cgroup/memory.events"):
    try: log(Path(p).read_text()[:350])
    except OSError: pass
ref=ROOT/".private-voices/Moji.wav"
if not ref.is_file(): sys.exit("Moji reference missing")
log("Moji reference present")
try:
    get(base+"/openapi.json")
except Exception:
    log("Server not responding; checking port before starting")
    import socket
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1",7862))==0:
            sys.exit("Port occupied but unresponsive; inspect existing server terminal")
    logfile=open(ROOT/"studio-diagnostic.log","a")
    subprocess.Popen([sys.executable,"-u",str(ROOT/"studio_v2.py")],cwd=ROOT,stdout=logfile,stderr=logfile,start_new_session=True)
    for i in range(30):
        time.sleep(2)
        try:
            get(base+"/openapi.json")
            break
        except Exception: pass
    else: sys.exit("Server failed to start; see studio-diagnostic.log")
log("Server reachable")
try:
    import voice_mcp
    log(str(voice_mcp.diagnose()))
except Exception as e: log("MCP import/diagnostic: "+str(e))
log("Testing short sentence. Allow up to 10 minutes.")
data=urllib.parse.urlencode({"name":"Moji","text":"Hallo, ich bin Moji.","cfg":.5,"emotion":.5}).encode()
try:
    with urllib.request.urlopen(urllib.request.Request(base+"/api/generate",data=data),timeout=600) as r:
        audio=r.read(50*1024*1024+1)
    if audio[:4]!=b"RIFF" or len(audio)>50*1024*1024: raise ValueError("Invalid WAV")
    out=ROOT/".private-output"
    out.mkdir(mode=0o700,exist_ok=True)
    p=out/"diagnostic.wav"
    p.write_bytes(audio); p.chmod(0o600)
    log("SUCCESS: "+str(p))
except Exception as e:
    log("Generation failed: "+repr(e))
    try: log(Path("/sys/fs/cgroup/memory.events").read_text())
    except OSError: pass
    sys.exit(1)
