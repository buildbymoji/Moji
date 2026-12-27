import os
from pathlib import Path
import tempfile
import threading
import shutil
import gradio as gr
import torch
import torchaudio
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(ROOT / ".model-cache"))
torch.set_num_threads(2)
PROFILES = ROOT / ".private-voices"
PROFILES.mkdir(mode=0o700, exist_ok=True)
LINES = {
    "Sammy": "Bruder, er hat gesagt, wir machen lockeres Sparring!",
    "Moji": "Anisa, komm mal her. Ich habe eine kleine Überraschung für dich.",
    "Anisa": "Moji, hast du Canelo schon wieder auf meinem Bücherregal schlafen lassen?",
    "Thaminah": "Warte kurz! Ich habe meine Skincare vergessen!",
    "Erzähler": "Manchmal sind es die kleinsten Momente, die unser Leben verändern."
}
model = None
lock = threading.Lock()

def select(name):
    p = PROFILES / (name + ".wav")
    return LINES[name], str(p) if p.exists() else None

def generate(name, text, reference, cfg, emotion):
    global model
    if not text.strip() or len(text) > 400:
        raise gr.Error("Bitte 1 bis 400 Zeichen eingeben.")
    if not reference:
        raise gr.Error("Bitte eine natürliche deutsche Referenzaufnahme mit Nutzungsrecht hochladen.")
    with lock:
        audio, sr = torchaudio.load(reference)
        if not 3 <= audio.shape[-1] / sr <= 30:
            raise gr.Error("Referenz bitte 3 bis 30 Sekunden lang.")
        if not torch.isfinite(audio).all() or audio.abs().max() < 0.001:
            raise gr.Error("Ungültige oder stumme Referenz.")
        p = PROFILES / (name + ".wav")
        torchaudio.save(str(p), audio.mean(dim=0, keepdim=True), sr)
        if model is None:
            model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
        with torch.inference_mode():
            wav = model.generate(text.strip(), language_id="de", audio_prompt_path=str(p), cfg_weight=cfg, exaggeration=emotion)
        if not torch.isfinite(wav).all() or wav.numel() < model.sr // 4:
            raise gr.Error("Ungültiges Ergebnis. Bitte erneut versuchen.")
        out = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        out.close()
        torchaudio.save(out.name, wav.cpu(), model.sr)
        return out.name

with gr.Blocks(title="Moji Voice Studio") as app:
    gr.Markdown("# Moji Voice Studio\nNatürliche deutsche Referenzen verwenden. Nur eigene oder freigegebene Aufnahmen hochladen. Keine fertigen Stimmen enthalten.")
    name = gr.Dropdown(list(LINES), value="Moji", label="Charakter")
    text = gr.Textbox(value=LINES["Moji"], label="Dialog", lines=3)
    ref = gr.Audio(type="filepath", label="Deutsche Referenzaufnahme (3–30 Sekunden)")
    cfg = gr.Slider(0.2, 0.8, value=0.5, step=0.05, label="CFG")
    emotion = gr.Slider(0.2, 0.9, value=0.5, step=0.05, label="Ausdruck (experimentell)")
    btn = gr.Button("Hörprobe erzeugen", variant="primary")
    result = gr.Audio(label="Ergebnis", type="filepath")
    name.change(select, name, [text, ref])
    btn.click(generate, [name, text, ref, cfg, emotion], result, concurrency_limit=1)
app.queue(default_concurrency_limit=1).launch(server_name="0.0.0.0", server_port=7861, share=False)
