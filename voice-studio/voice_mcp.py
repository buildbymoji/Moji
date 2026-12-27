"""Local MCP server. Keep stdio private; do not expose an unauthenticated port."""
import json, os, sys, subprocess, uuid, threading
from pathlib import Path
from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parent
PROFILES = ROOT / ".private-voices"
OUTPUT = ROOT / ".private-output"
OUTPUT.mkdir(mode=0o700, exist_ok=True)
NAMES = ("Moji", "Anisa", "Thaminah", "Sammy", "Erzähler")
mcp = FastMCP("Moji Voice Studio")
lock = threading.Lock()
jobs = {}

@mcp.tool()
def list_voices() -> dict:
    """List saved voice profiles without exposing reference audio."""
    return {n: (PROFILES / (n+".wav")).is_file() for n in NAMES}

@mcp.tool()
def diagnose() -> dict:
    """Check local studio reachability and available disk space."""
    import shutil, urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:7862/openapi.json", timeout=5) as r:
            reachable = r.status == 200
    except Exception:
        reachable = False
    return {"studio_reachable":reachable,"free_disk_bytes":shutil.disk_usage(ROOT).free,"voices":list_voices()}

@mcp.tool()
def generate_voice(name: str, text: str) -> dict:
    """Start a German voice generation job using an authorized saved profile."""
    if name not in NAMES or not 1 <= len(text.strip()) <= 400:
        raise ValueError("Invalid name or text length")
    if not (PROFILES / (name+".wav")).is_file():
        raise ValueError("No saved reference")
    with lock:
        if any(v["status"]=="running" for v in jobs.values()):
            raise ValueError("Another generation is running")
        job = uuid.uuid4().hex
        jobs[job] = {"status":"running"}
    def work():
        out = OUTPUT / (job+".wav")
        try:
            import urllib.request, urllib.parse
            data = urllib.parse.urlencode({"name":name,"text":text,"cfg":.5,"emotion":.5}).encode()
            req = urllib.request.Request("http://127.0.0.1:7862/api/generate",data=data)
            with urllib.request.urlopen(req,timeout=600) as r:
                audio = r.read(50*1024*1024+1)
            if len(audio)>50*1024*1024 or audio[:4]!=b"RIFF":
                raise ValueError("Invalid WAV response")
            out.write_bytes(audio)
            out.chmod(0o600)
            result={"status":"done","file":str(out)}
        except Exception as e:
            result={"status":"error","message":str(e)}
        with lock:
            jobs[job]=result
    threading.Thread(target=work,daemon=True).start()
    return {"job_id":job,"status":"running"}

@mcp.tool()
def generation_status(job_id: str) -> dict:
    """Check a job without blocking the MCP client."""
    with lock:
        return jobs.get(job_id,{"status":"unknown"})

if __name__ == "__main__":
    mcp.run(transport="stdio")
