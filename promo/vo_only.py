"""Voice only: reads promo/vo_request.txt, makes the ElevenLabs Viraj voice (gaps removed, 1.15x), saves to promo/vo_out/."""
import json
from pathlib import Path
from promo.make import make_voice_el

HERE = Path(__file__).resolve().parent
text = (HERE / "vo_request.txt").read_text().strip()
out = HERE / "vo_out"; out.mkdir(exist_ok=True)
W, dur, left = make_voice_el([{"text": text}], out)
(out / "words.json").write_text(json.dumps(W, ensure_ascii=False, indent=0))
for f in ("raw.mp3", "raw.wav", "tight.wav"):
    (out / f).unlink(missing_ok=True)
print("voice ok", round(dur, 2), "s, credits left:", left)
