from flask import Flask, request, send_file, render_template_string
import subprocess, sys, tempfile, pathlib, io
app = Flask(__name__)
voices = {'moji':'de_DE-thorsten-medium','anisa':'de_DE-eva_k-x_low'}
@app.get('/')
def home():
    return render_template_string("""<!doctype html><html lang="de"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Moji Voice Studio</title><style>body{background:#10141c;color:#eee;font:18px system-ui;max-width:680px;margin:40px auto;padding:20px}textarea,select,button,audio{display:block;width:100%;box-sizing:border-box;margin:16px 0;padding:12px;border-radius:12px}button{background:#b8e4d4;border:0;font:inherit}textarea{min-height:140px}a{color:#b8e4d4}</style><h1>Moji Voice Studio</h1><p>Lokale KI-Stimmen · Piper</p><textarea id="t">Hallo Anisa, ich bin wieder zu Hause!</textarea><select id="v"><option value="moji">Moji – männlich</option><option value="anisa">Anisa – weiblich</option></select><label>Geschwindigkeit <input id="s" type="range" min=".7" max="1.3" step=".1" value="1"></label><button id="b">Stimme generieren</button><p id="status"></p><audio id="a" controls></audio><a id="d" hidden download="stimme.wav">WAV speichern</a><script>let url; b.onclick=async()=>{b.disabled=true;status.textContent='';document.getElementById('status').textContent='Generiere…';try{let r=await fetch('/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t.value,voice:v.value,speed:Number(s.value)})});if(!r.ok)throw Error(await r.text());if(url)URL.revokeObjectURL(url);url=URL.createObjectURL(await r.blob());a.src=url;d.href=url;d.hidden=false;document.getElementById('status').textContent='Fertig';}catch(e){document.getElementById('status').textContent=e.message;}finally{b.disabled=false;}};</script></html>""")
@app.post('/speak')
def speak():
    data=request.get_json(silent=True) or {}
    text=data.get('text','')
    voice=data.get('voice')
    if not isinstance(text,str) or not text.strip() or len(text)>3000 or voice not in voices:
        return 'Ungültige Eingabe',400
    try: speed=max(.7,min(1.3,float(data.get('speed',1))))
    except (ValueError,TypeError): return 'Ungültiges Tempo',400
    with tempfile.TemporaryDirectory() as tmp:
        out=pathlib.Path(tmp)/'voice.wav'
        model=pathlib.Path(__file__).parent/'voices'/(voices[voice]+'.onnx')
        try:
            subprocess.run([sys.executable,'-m','piper','-m',str(model),'-f',str(out),'--length-scale',str(1/speed)],input=text+'\n',text=True,check=True,timeout=120)
            return send_file(io.BytesIO(out.read_bytes()),mimetype='audio/wav',download_name='stimme.wav')
        except (subprocess.SubprocessError,OSError): return 'Piper konnte die Stimme nicht erzeugen.',500
if __name__=='__main__':
    app.run(host='0.0.0.0',port=7860,debug=False)
