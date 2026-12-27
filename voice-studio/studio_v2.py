import os, io, threading, tempfile, subprocess
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, Response
import uvicorn

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(ROOT / ".model-cache"))
PROFILES = ROOT / ".private-voices"
PROFILES.mkdir(mode=0o700, exist_ok=True)
NAMES = ("Moji", "Anisa", "Thaminah", "Sammy", "Erzähler")
app = FastAPI()
lock = threading.Lock()
model = None

def profile(name):
    if name not in NAMES:
        raise HTTPException(400, "Unbekannte Stimme")
    return PROFILES / (name + ".wav")

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML

@app.get("/api/profile/{name}")
def get_profile(name: str):
    p = profile(name)
    if not p.exists():
        raise HTTPException(404, "Keine Aufnahme gespeichert")
    return Response(p.read_bytes(), media_type="audio/wav", headers={"Cache-Control":"no-store"})

@app.delete("/api/profile/{name}")
def delete_profile(name: str):
    with lock:
        profile(name).unlink(missing_ok=True)
    return {"ok": True}

@app.post("/api/profile/{name}")
def save_profile(name: str, audio: UploadFile = File(...)):
    p = profile(name)
    data = audio.file.read(20 * 1024 * 1024 + 1)
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(400, "Maximal 20 MB")
    import wave
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d)/"input", Path(d)/"output.wav"
        src.write_bytes(data)
        try:
            subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(src),"-t","31","-ac","1","-ar","24000","-c:a","pcm_s16le",str(dst)],check=True,timeout=60,capture_output=True)
            with wave.open(str(dst)) as w:
                duration = w.getnframes()/w.getframerate()
            if not 3 <= duration <= 30:
                raise HTTPException(400,"Bitte 3 bis 30 Sekunden aufnehmen")
        except (subprocess.SubprocessError, OSError, wave.Error):
            raise HTTPException(400,"Audio konnte nicht gelesen werden. Bitte M4A, MP3 oder WAV versuchen.")
        with lock:
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(dst.read_bytes())
            tmp.chmod(0o600)
            tmp.replace(p)
    return {"ok":True}

@app.post("/api/generate")
def generate(name: str = Form(...), text: str = Form(...), cfg: float = Form(.5), emotion: float = Form(.5)):
    global model
    p = profile(name)
    if not 1 <= len(text.strip()) <= 400 or not .2 <= cfg <= .8 or not .2 <= emotion <= .9:
        raise HTTPException(400,"Ungültiger Text oder Einstellungen")
    with lock:
        if not p.exists():
            raise HTTPException(400,"Zuerst Referenz speichern")
        try:
            import torch, torchaudio
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS
            torch.set_num_threads(2)
            if model is None:
                model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
            with torch.inference_mode():
                wav = model.generate(text.strip(),language_id="de",audio_prompt_path=str(p),cfg_weight=cfg,exaggeration=emotion)
            if not torch.isfinite(wav).all() or wav.numel() < model.sr//4:
                raise ValueError("Ungültiges Audio")
            with tempfile.TemporaryDirectory() as d:
                out = Path(d)/"result.wav"
                torchaudio.save(str(out),wav.cpu(),model.sr)
                return Response(out.read_bytes(),media_type="audio/wav",headers={"Cache-Control":"no-store"})
        except Exception as e:
            raise HTTPException(500,"Generierung fehlgeschlagen: "+str(e))

HTML = """<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Moji Voice Studio 2</title><style>
*{box-sizing:border-box}body{background:#10141b;color:#edf1f7;font:17px system-ui;margin:0}main{max-width:760px;margin:auto;padding:24px}section{background:#1b222d;border:1px solid #354052;border-radius:16px;padding:20px;margin:16px 0}label{display:block;margin:12px 0}button,select,textarea,input{font:inherit}button,select,textarea{border:1px solid #566479;border-radius:10px;padding:12px;background:#283344;color:white}button{margin:6px 4px 6px 0;cursor:pointer}button:disabled{opacity:.5}textarea,select,audio{width:100%}textarea{min-height:110px}input[type=range]{width:100%}#go{background:#236e57;width:100%}a{color:#9edac9}#status{white-space:pre-wrap;overflow-wrap:anywhere}
</style><main><h1>Moji Voice Studio 2.0</h1><p>Chatterbox · Deutsch · Private Referenzen</p><section><label>Charakter<select id="name"><option>Moji</option><option>Anisa</option><option>Thaminah</option><option>Sammy</option><option>Erzähler</option></select></label><p>Nur eigene oder ausdrücklich freigegebene Aufnahmen verwenden.</p><label>Sprachmemo auswählen (M4A, WAV, MP3)<input id="file" type="file" accept="audio/*,.m4a,.wav,.mp3,.aac,.mp4"></label><button id="save">Referenz speichern / ersetzen</button><button id="clear">Auswahl leeren</button><button id="del">Gespeicherte Referenz löschen</button><audio id="ref" controls preload="none"></audio><p id="refstatus"></p></section><section><label>Dialog<textarea id="dialog" maxlength="400">Hey Anisa, ich habe eine Überraschung für dich.</textarea></label><label>CFG <output id="cv">0.5</output><input id="cfg" type="range" min=".2" max=".8" step=".05" value=".5"></label><label>Ausdruck <output id="ev">0.5</output><input id="emotion" type="range" min=".2" max=".9" step=".05" value=".5"></label><button id="go">Stimme generieren</button><p id="status" role="status"></p><audio id="result" controls></audio><p><a id="download" hidden download="moji-stimme.wav">WAV herunterladen</a></p></section></main><script>
const el=id=>document.getElementById(id); const url=()=>'/api/profile/'+encodeURIComponent(el('name').value); let busy=false, resultUrl=null;
function status(s){el('status').textContent=s}
async function request(u,options){const r=await fetch(u,options);if(!r.ok){let msg='Serverfehler '+r.status;try{msg=(await r.json()).detail||msg}catch{}throw Error(msg)}return r}
async function refresh(){const u=url();el('ref').removeAttribute('src');el('ref').load();el('refstatus').textContent='Prüfe Referenz…';try{await request(u,{cache:'no-store'});if(u!==url())return;el('ref').src=u+'?t='+Date.now();el('refstatus').textContent='Referenz gespeichert'}catch(e){if(u===url())el('refstatus').textContent=e.message}}
async function run(fn){if(busy)return;busy=true;document.querySelectorAll('button,select,input,textarea').forEach(x=>x.disabled=true);try{await fn()}catch(e){status(e.message)}finally{busy=false;document.querySelectorAll('button,select,input,textarea').forEach(x=>x.disabled=false)}}
el('name').onchange=()=>{el('file').value='';refresh()};
el('clear').onclick=()=>{el('file').value='';status('Dateiauswahl geleert')};
el('save').onclick=()=>run(async()=>{const f=el('file').files[0];if(!f)throw Error('Bitte zuerst eine Datei auswählen');const data=new FormData();data.append('audio',f);status('Speichere Aufnahme…');await request(url(),{method:'POST',body:data});el('file').value='';await refresh();status('Aufnahme gespeichert')});
el('del').onclick=()=>{if(confirm('Gespeicherte Referenz wirklich löschen?'))run(async()=>{await request(url(),{method:'DELETE'});await refresh();status('Referenz gelöscht')})};
el('cfg').oninput=()=>el('cv').value=el('cfg').value;el('emotion').oninput=()=>el('ev').value=el('emotion').value;
el('go').onclick=()=>run(async()=>{status('Generiere Stimme. Auf CPU kann das mehrere Minuten dauern.');const data=new FormData();for(const [k,id] of [['name','name'],['text','dialog'],['cfg','cfg'],['emotion','emotion']])data.append(k,el(id).value);const r=await request('/api/generate',{method:'POST',body:data});if(resultUrl)URL.revokeObjectURL(resultUrl);resultUrl=URL.createObjectURL(await r.blob());el('result').src=resultUrl;el('download').href=resultUrl;el('download').download=el('name').value+'.wav';el('download').hidden=false;status('Fertig. Hörprobe abspielen oder herunterladen.')});refresh();
</script></html>"""

if __name__ == "__main__":
    uvicorn.run(app,host="0.0.0.0",port=7862)
