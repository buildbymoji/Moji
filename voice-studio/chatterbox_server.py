import os, io, base64, threading
from pathlib import Path
import torch
import torchaudio
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.utilities.types import Audio
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

mcp = FastMCP("Moji Chatterbox", host="127.0.0.1", port=7861)
model = None
lock = threading.Lock()
@mcp.tool()
def generate_speech(text: str, language: str = "de", character: str = "sammy", exaggeration: float = 0.5) -> Audio:
    """Generate speech locally. Character references must be authorized recordings."""
    global model
    if not text.strip() or len(text)>1000:
        raise ValueError("Text must contain 1–1000 characters")
    if character not in ("sammy","moji","anisa","default"):
        raise ValueError("Unknown character")
    with lock:
        if model is None:
            model = ChatterboxMultilingualTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")
        ref = Path(__file__).parent / "references" / (character+".wav")
        kwargs = {"language_id":language,"exaggeration":max(0.0,min(1.0,exaggeration))}
        if ref.is_file():
            kwargs["audio_prompt_path"]=str(ref)
        wav = model.generate(text, **kwargs)
        buf=io.BytesIO()
        torchaudio.save(buf,wav.cpu(),model.sr,format="wav")
        return Audio(data=buf.getvalue(),format="wav")
if __name__=="__main__":
    mcp.run(transport="streamable-http")
