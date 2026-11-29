"""Clip Campaigns autopilot.

For every active campaign in clipcamp/campaigns.json:
  1. find the creator's newest long video / stream VOD that we haven't clipped yet
  2. score every moment: live-chat spikes (if it was a stream) + audio loudness
  3. cut the best moments (starting a bit BEFORE the spike, because chat reacts late)
  4. make 9:16 clips with word-by-word captions
  5. send each clip to Telegram with the campaign's required caption/tags

Nothing is posted anywhere – you post the clip yourself and submit it to the campaign.
"""
import json, os, re, subprocess, sys, time, math, logging, random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state"; STATE.mkdir(exist_ok=True)
WORK = Path("/tmp/clipcamp"); WORK.mkdir(exist_ok=True)
log = logging.getLogger("clipcamp"); logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
env = lambda k, d="": os.environ.get(k, d) or d

HYPE = re.compile(r"(lmao|lmfao|lol|omg|omfg|wtf|clip|w+\b|no way|kekw|pog|😂|🤣|💀|🔥|bhai|haha|hahaha|bro|crazy|insane)", re.I)


def sh(*a, **kw):
    log.info("$ %s", " ".join(map(str, a))[:200])
    return subprocess.run([str(x) for x in a], check=True, **kw)


# ---------------------------------------------------------------- telegram
def tg(method, **kw):
    import requests
    tok = env("CLIPS_TELEGRAM_BOT_TOKEN") or env("PROMO_TELEGRAM_BOT_TOKEN") or env("TELEGRAM_BOT_TOKEN")
    if not tok:
        log.warning("no telegram token"); return {}
    for i in range(3):
        try:
            r = requests.post(f"https://api.telegram.org/bot{tok}/{method}", timeout=300, **kw)
            return r.json()
        except Exception as e:
            log.warning("telegram %s: %s", method, e); time.sleep(5)
    return {}


def chat_id():
    return env("CLIPS_TELEGRAM_CHAT_ID") or env("PROMO_TELEGRAM_CHAT_ID") or env("TELEGRAM_CHAT_ID")


# ---------------------------------------------------------------- yt-dlp helpers
def ytdl_base():
    a = ["yt-dlp", "--no-warnings", "--extractor-args", "youtube:player_client=web_safari,web,android"]
    ck = Path("/tmp/cookies.txt")
    if env("YT_COOKIES"):
        ck.write_text(env("YT_COOKIES")); a += ["--cookies", str(ck)]
    return a


def latest_videos(src, n=6):
    """Return newest videos (id, title, duration, was_live) from a channel/playlist/video URL."""
    url = src.rstrip("/")
    if re.search(r"(youtube\.com/(@|channel/|c/|user/))", url) and not re.search(r"/(videos|streams|live)$", url):
        urls = [url + "/streams", url + "/videos"]
    else:
        urls = [url]
    out = []
    for u in urls:
        try:
            r = subprocess.run(ytdl_base() + ["--flat-playlist", "--playlist-end", str(n), "-J", u],
                               capture_output=True, text=True, timeout=180)
            j = json.loads(r.stdout or "{}") or {}
            if not j.get("entries"):
                log.warning("list %s → rc %s: %s", u, r.returncode, (r.stderr or "")[-400:])
        except Exception as e:
            log.warning("list %s: %s", u, e); continue
        ents = j.get("entries") or ([j] if j.get("id") else [])
        for e in ents:
            if not e or not e.get("id"):
                continue
            out.append({"id": e["id"], "title": e.get("title") or "", "duration": e.get("duration") or 0,
                        "live": u.endswith("/streams") or "twitch.tv" in u or e.get("live_status") in ("was_live", "post_live"),
                        "url": e.get("url") or f"https://www.youtube.com/watch?v={e['id']}"})
    seen, res = set(), []
    for v in out:
        if v["id"] not in seen:
            seen.add(v["id"]); res.append(v)
    return res


def get_info(url):
    r = subprocess.run(ytdl_base() + ["-J", "--skip-download", url], capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def get_chat(url, d):
    """Download YouTube live-chat replay (only exists for past streams). Returns list of (seconds, text)."""
    try:
        subprocess.run(ytdl_base() + ["--skip-download", "--write-subs", "--sub-langs", "live_chat",
                                      "-o", str(d / "chat"), url], capture_output=True, text=True, timeout=1500)
    except Exception as e:
        log.warning("chat: %s", e)
    if "twitch.tv" in url:
        try:
            subprocess.run(ytdl_base() + ["--skip-download", "--write-subs", "--sub-langs", "rechat", "-o", str(d / "chat"), url],
                           capture_output=True, text=True, timeout=1800)
        except Exception as e:
            log.warning("twitch chat: %s", e)
        msgs = []
        for f in d.glob("chat*.rechat.*"):
            try:
                data = json.loads(f.read_text(errors="ignore"))
                items = data if isinstance(data, list) else data.get("comments", [])
                for it in items:
                    t = it.get("content_offset_seconds") or it.get("contentOffsetSeconds") or 0
                    m = it.get("message", {})
                    txt = m.get("body") or " ".join(fr.get("text", "") for fr in (m.get("fragments") or []))
                    msgs.append((float(t), txt or ""))
            except Exception as e:
                log.warning("rechat parse: %s", e)
        log.info("twitch chat messages: %d", len(msgs))
        return msgs
    f = next(iter(d.glob("chat*.live_chat.json")), None)
    msgs = []
    if not f:
        return msgs
    for line in f.read_text(errors="ignore").splitlines():
        try:
            j = json.loads(line)
            act = j["replayChatItemAction"]
            ms = int(act.get("videoOffsetTimeMsec", 0))
            for a in act["actions"]:
                it = a.get("addChatItemAction", {}).get("item", {})
                r = it.get("liveChatTextMessageRenderer") or it.get("liveChatPaidMessageRenderer")
                if not r:
                    continue
                txt = "".join(x.get("text", "") or (x.get("emoji", {}).get("shortcuts", [""])[0]) for x in r.get("message", {}).get("runs", []))
                msgs.append((ms / 1000, txt))
        except Exception:
            continue
    log.info("chat messages: %d", len(msgs))
    return msgs


def get_audio(url, d):
    sh(*ytdl_base(), "-f", "bestaudio/best", "-x", "--audio-format", "wav", "--postprocessor-args", "ffmpeg:-ac 1 -ar 8000",
       "-o", str(d / "audio.%(ext)s"), url)
    return d / "audio.wav"


# ---------------------------------------------------------------- scoring
def loudness(wav):
    import numpy as np, soundfile as sf
    x, sr = sf.read(str(wav), dtype="float32")
    if x.ndim > 1: x = x.mean(1)
    n = len(x) // sr
    r = np.array([math.sqrt(float((x[i*sr:(i+1)*sr] ** 2).mean()) + 1e-9) for i in range(n)])
    return r


def best_moments(dur, chat, loud, k=6, clip_len=(28, 50), pre=22):
    """Score per second, pick top non-overlapping peaks. Window starts `pre` s before the peak (chat reacts late)."""
    import numpy as np
    n = int(dur)
    score = np.zeros(n)
    if len(loud):
        L = np.interp(np.arange(n), np.arange(len(loud)), loud)
        base = np.convolve(L, np.ones(120) / 120, "same") + 1e-6
        score += np.clip((L / base) - 1, 0, 4)                      # louder than the last 2 minutes
    if chat:
        c = np.zeros(n)
        for t, txt in chat:
            if 0 <= t < n:
                c[int(t)] += 1 + 2 * len(HYPE.findall(txt))
        c10 = np.convolve(c, np.ones(10), "same")
        cb = np.convolve(c10, np.ones(600) / 600, "same") + 1
        score += 3 * np.clip(c10 / cb - 1, 0, 8)                     # chat explodes vs the last 10 minutes
    sm = np.convolve(score, np.ones(8) / 8, "same")
    sm[: 60] = 0; sm[-30:] = 0                                       # skip intros / outros
    picks = []
    order = np.argsort(-sm)
    for p in order:
        if sm[p] <= 0 or len(picks) >= k:
            break
        if any(abs(p - q) < 90 for q, _ in picks):
            continue
        picks.append((int(p), float(sm[p])))
    out = []
    for p, s in sorted(picks):
        a = max(0, p - pre); b = min(n, p + random.randint(clip_len[0], clip_len[1]) - pre)
        if b - a >= 15:
            out.append({"start": a, "end": b, "peak": p, "score": round(s, 2)})
    return out


# ---------------------------------------------------------------- cutting + captions
def cut_section(url, a, b, d, i):
    out = d / f"raw{i}.mp4"
    sh(*ytdl_base(), "-f", "bv*[height<=1080]+ba/b[height<=1080]/b", "--merge-output-format", "mp4",
       "--download-sections", f"*{a}-{b}", "--force-keyframes-at-cuts", "-o", str(out), url)
    if not out.exists():
        cand = sorted(d.glob(f"raw{i}*"))
        out = cand[0] if cand else out
    return out


_WM = None
def whisper():
    global _WM
    if _WM is None:
        from faster_whisper import WhisperModel
        _WM = WhisperModel(env("CLIP_WHISPER", "small"), device="cpu", compute_type="int8")
    return _WM


def words_of(media, lang=None):
    segs, info = whisper().transcribe(str(media), word_timestamps=True, language=lang or None, vad_filter=True)
    w = []
    for s in segs:
        for x in (s.words or []):
            t = x.word.strip()
            if t:
                w.append((x.start, x.end, t))
    return w, info.language


def ass_time(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def make_ass(words, path, style):
    hi = style.get("highlight", "&H0000D7FF")   # BGR: yellow
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{style.get('font','Montserrat Black')},{style.get('size',78)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,7,3,2,60,60,{style.get('marginv',560)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    grp = []
    def flush():
        if not grp: return
        for j, (s, e, t) in enumerate(grp):
            e2 = grp[j + 1][0] if j + 1 < len(grp) else e + .15
            txt = " ".join((f"{{\\c{hi}}}{w.upper()}{{\\c&H00FFFFFF&}}" if k == j else w.upper()) for k, (_, _, w) in enumerate(grp))
            lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e2)},Cap,,0,0,0,,{{\\fad(40,0)}}{txt}")
    for wd in words:
        grp.append(wd)
        if len(grp) >= 3 or re.search(r"[.?!,]$", wd[2]):
            flush(); grp = []
    flush()
    Path(path).write_text(head + "\n".join(lines), encoding="utf-8")


def render(raw, ass, out, layout, hook=None, cam=None):
    """9:16. 'split' = streamer facecam on top + gameplay below (needs cam=[x,y,w,h] fractions);
    'blur' = blurred fill + full 16:9 in the middle; 'crop' = centre crop."""
    if layout == "split" and cam:
        x, y, w, h = cam
        vf = (f"split[a][b];[a]crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale=1080:760:force_original_aspect_ratio=increase,crop=1080:760[top];"
              f"[b]scale=-2:1160,crop=1080:1160[bot];[top][bot]vstack,drawbox=x=0:y=756:w=1080:h=8:color=white@0.9:t=fill")
    elif layout == "crop":
        vf = "scale=-2:1920,crop=1080:1920"
    else:
        vf = ("split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2,eq=brightness=-0.08[bg];"
              "[b]scale=1240:-2,crop=1080:ih[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2-60")
    vf += f",subtitles={ass}"
    if hook:
        hk = hook.replace("'", "’").replace(":", "\\:")
        vf += (f",drawbox=x=60:y=250:w=960:h=170:color=white@0.95:t=fill:enable='lt(t,3.2)',"
               f"drawtext=text='{hk}':fontcolor=black:fontsize=58:x=(w-text_w)/2:y=305:font='Montserrat Black':enable='lt(t,3.2)'")
    sh("ffmpeg", "-y", "-v", "error", "-i", raw, "-filter_complex", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
       "-c:a", "aac", "-b:a", "160k", "-af", "loudnorm=I=-14:TP=-1", "-r", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out)


def hook_from(words):
    txt = " ".join(w for _, _, w in words[:9]).strip()
    txt = re.sub(r"\s+", " ", txt)
    return (txt[:34] + "…") if len(txt) > 35 else txt


# ---------------------------------------------------------------- main
def main():
    camps = json.loads((ROOT / "campaigns.json").read_text())
    hist_f = STATE / "history.json"
    hist = json.loads(hist_f.read_text()) if hist_f.exists() else {"done": {}, "clips": []}
    only = env("CLIP_CAMPAIGN"); url_override = env("CLIP_URL"); per = int(env("CLIP_COUNT", "0") or 0)
    sent_total = 0
    for c in camps:
        if not c.get("active", True) or (only and only.lower() not in c["name"].lower()):
            continue
        name = c["name"]; done = set(hist["done"].get(name, []))
        try:
            vids = [{"id": "manual", "url": url_override, "title": "", "duration": 0, "live": True}] if url_override else \
                   [v for v in latest_videos(c["source"]) if v["id"] not in done and (v["duration"] or 9999) >= c.get("min_minutes", 15) * 60]
        except Exception as e:
            log.warning("%s: %s", name, e); vids = []
        if not vids:
            log.info("%s: nothing new", name); continue
        v = vids[0]
        d = WORK / re.sub(r"\W", "_", name) / v["id"]; d.mkdir(parents=True, exist_ok=True)
        try:
            info = get_info(v["url"]); dur = info.get("duration") or 0; title = info.get("title") or v["title"]
            log.info("%s → %s (%ds)", name, title, dur)
            chat = get_chat(v["url"], d) if info.get("was_live") or info.get("live_status") in ("was_live", "post_live") or v["live"] else []
            loud = loudness(get_audio(v["url"], d))
            moms = best_moments(dur or len(loud), chat, loud, k=per or c.get("clips_per_video", 5))
            log.info("moments: %s", moms)
            for i, m in enumerate(moms):
                raw = cut_section(v["url"], m["start"], m["end"], d, i)
                words, lang = words_of(raw, c.get("language"))
                ass = d / f"c{i}.ass"; make_ass(words, ass, c.get("style", {}))
                out = Path("/tmp/clipcamp_out") / f"{re.sub(chr(92)+'W','_',name)}_{v['id']}_clip{i+1}.mp4"; out.parent.mkdir(exist_ok=True)
                render(raw, ass, out, c.get("layout", "blur"), hook_from(words) if c.get("hook_text", False) else None, c.get("facecam"))
                hh, mm, ss = m["start"] // 3600, m["start"] % 3600 // 60, m["start"] % 60
                cap = (c.get("caption_template") or "{hook} 🔥\n\n{tags}").format(hook=hook_from(words), tags=" ".join(c.get("tags", [])),
                                                                                    mention=c.get("mention", ""), creator=c.get("creator", ""))
                info_txt = (f"🎬 {name}  ·  clip {i+1}/{len(moms)}\n💵 {c.get('rate','?')}  ·  score {m['score']}\n"
                            f"📺 {title[:80]}  @ {hh}:{mm:02d}:{ss:02d}\n\n"
                            f"👇 Caption to paste:\n{cap}\n\n"
                            f"✅ Post it, then submit the link in the campaign within 30 min.")
                with open(out, "rb") as f:
                    r = tg("sendVideo", data={"chat_id": chat_id(), "caption": info_txt[:1020], "supports_streaming": "true"}, files={"video": f})
                if not r.get("ok"):
                    log.warning("sendVideo: %s", r)
                hist["clips"].append({"campaign": name, "video": v["id"], "start": m["start"], "end": m["end"], "t": int(time.time())})
                sent_total += 1
            if v["id"] != "manual":
                hist["done"].setdefault(name, []).append(v["id"])
        except Exception as e:
            log.exception("%s failed", name)
            tg("sendMessage", data={"chat_id": chat_id(), "text": f"⚠️ Clip campaigns: {name} failed on {v.get('url')}\n{str(e)[-500:]}"})
        hist_f.write_text(json.dumps(hist, indent=1))
    if not sent_total:
        log.info("no clips this run")
    return sent_total


if __name__ == "__main__":
    main()
