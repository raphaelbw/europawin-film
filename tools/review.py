"""Build /review/film-v5/: every clip of the v5 cut plus alternatives, with Keep / Delete and a box to say more.
Usage: FFMPEG=... python3 -I tools/review5.py <state.json> <film.mp4> <timing.json> <media dir>
Decisions live in the shared store, collection review-film5 (GET /api/state?collection=review-film5)."""
import html, json, os, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = os.environ.get("FFMPEG", "ffmpeg")
state, film, timing, media = sys.argv[1:5]
docs = json.load(open(state))["docs"]; tim = json.load(open(timing))["timing"]
NAME = os.environ.get("REVIEW", "film-v5"); OUT = os.path.join(R, "review", NAME); os.makedirs(os.path.join(OUT, "img"), exist_ok=True)
ACTS = [("Our land", 0, 110), ("What we did", 111, 499), ("We still do", 500, 600), ("What if", 601, 639), ("The ask", 640, 999)]

def poster_from_film(sid, t):
    p = os.path.join(OUT, "img", sid + ".jpg")
    subprocess.run([FF, "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", film, "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "4", p], check=True)
    return "img/" + sid + ".jpg"

def poster_from_media(sid, mid):
    src = None
    for x in (".webp", ".jpg", ".png", ".mp4"):
        if os.path.exists(os.path.join(media, mid + x)): src = os.path.join(media, mid + x); break
    if not src: return None
    p = os.path.join(OUT, "img", sid + ".jpg")
    pre = ["-ss", "1.5"] if src.endswith(".mp4") else []
    subprocess.run([FF, "-y", "-loglevel", "error"] + pre + ["-i", src, "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "4", p], check=True)
    return "img/" + sid + ".jpg"

clips = []
for r in tim:
    s = docs["shots/" + r["sid"]]["data"]
    clips.append({
        "sid": r["sid"], "n": s.get("n"), "start": r["start"], "dur": r["dur"], "style": r["style"],
        "img": poster_from_film(r["sid"], r["start"] + min(r["dur"] * 0.55, r["dur"] - 0.1)),
        "what": s.get("pic") or "", "label": s.get("label", s.get("where") or "") if r["style"] == "framed" else "",
        "vo": [{"sub": v.get("sub") or v.get("text"), "text": v.get("text"), "lang": v.get("lang", "en"), "media": v.get("media")} for v in s.get("vo5") or []],
        "credit": s.get("credit") or "", "src": s.get("sourceUrl") or "", "generated": s.get("source") == "generate",
    })
# alternatives: clips that are not in the cut but could come back
ALT = json.loads(os.environ.get("ALT", '["s013", "s021", "s026", "s040", "s041", "s042c", "s042e", "s048f", "s048g", "s058"]'))
alts = []
for sid in ALT:
    d = docs.get("shots/" + sid)
    if not d: continue
    s = d["data"]; img = poster_from_media(sid, s.get("imageId") or s.get("videoId") or "")
    if img: alts.append({"sid": sid, "img": img, "what": s.get("pic") or "", "label": s.get("where") or "", "credit": s.get("credit") or "", "src": s.get("sourceUrl") or ""})
notes = json.load(open(os.environ["NOTES"])) if os.environ.get("NOTES") else {}
for c in clips: c["note"] = notes.get(c["sid"])
data = {"clips": clips, "alts": alts, "acts": ACTS}
open(os.path.join(OUT, "clips.json"), "w").write(json.dumps(data, ensure_ascii=False, indent=1))
tpl = open(os.path.join(R, "tools", "review-template.html")).read()
tpl = tpl.replace("__COL__", os.environ.get("COL", "review-film5")).replace("__NAME__", NAME).replace("__TITLE__", os.environ.get("TITLE", "Built together, v5"))
open(os.path.join(OUT, "index.html"), "w").write(tpl.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")))
print(len(clips), "clips,", len(alts), "alternatives")
