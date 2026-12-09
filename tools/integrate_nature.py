"""Put picked nature clips into the opening act. Usage: python3 -I tools/integrate_nature.py <nature dir> <picks.json>
picks.json: [{"slot": "s003", "src": "N1/n02", "dur": 2.0}, ...]. Writes media/ files, media-ext.json and tools/nature-writes.json."""
import hashlib, json, os, shutil, subprocess, sys, tempfile
FF = os.environ.get("FFMPEG", "ffmpeg")
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N, picks = sys.argv[1], json.load(open(sys.argv[2]))
ext = json.load(open(os.path.join(R, "tools", "media-ext.json")))
mans = {g: {e["id"]: e for e in json.load(open(os.path.join(N, g, "manifest.json")))} for g in os.listdir(N) if os.path.isfile(os.path.join(N, g, "manifest.json"))}
COUNTRIES = {"France", "Italy", "Austria", "Spain", "Portugal", "Greece", "Croatia", "Slovenia", "Slovakia", "Poland", "Romania", "Bulgaria", "Germany", "Ireland", "Finland", "Sweden", "Ukraine", "Czechia", "Czech Republic", "Scotland", "UK", "United Kingdom", "Norway", "Iceland", "Switzerland", "Netherlands", "Belgium", "Denmark", "Estonia", "Latvia", "Lithuania", "Hungary", "Malta", "Cyprus"}
def put_media(path):
    data = open(path, "rb").read(); i = hashlib.sha256(data).hexdigest()[:32]; x = os.path.splitext(path)[1]
    shutil.copyfile(path, os.path.join(R, "media", i + x)); ext[i] = x; return i
writes = []
for pk in picks:
    g, cid = pk["src"].split("/"); m = mans[g][cid]
    vid = put_media(os.path.join(N, g, m["file"]))
    vfrom = float(pk.get("vfrom") or 0)
    if vfrom:  # poster from the frame the shot opens on
        tmp = os.path.join(tempfile.mkdtemp(), cid + ".webp")
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", str(vfrom), "-i", os.path.join(N, g, m["file"]), "-frames:v", "1", "-c:v", "libwebp", "-quality", "82", tmp], check=True)
        img = put_media(tmp)
    else:
        img = put_media(os.path.join(N, g, m["poster"]))
    loc = ", ".join(p.strip() for p in (m.get("location") or "").split(",") if p.strip() and p.strip() not in COUNTRIES)
    site = {"pexels": "Pexels", "pixabay": "Pixabay", "mixkit": "Mixkit", "coverr": "Coverr"}.get(m.get("source", ""), m.get("source", ""))
    writes.append({"op": "update", "path": "shots/" + pk["slot"], "data": {
        "imageId": img, "videoId": vid, "vfrom": vfrom, "source": "footage", "grain": False, "dur": pk["dur"], "status": "review", "deleted": False,
        "where": loc or m.get("what", "")[:60], "pic": m.get("what", ""), "credit": f"{m.get('author', '')}, {m.get('license', '')}, {site}",
        "sourceUrl": m.get("pageUrl", ""), "sourceHint": "Pro stock footage (Pexels, Pixabay, Mixkit), free licence",
        "claudeNote": pk.get("note") or ("Cinema-grade footage: " + (m.get("why") or m.get("what", "")))[:220],
        "updatedAt": "2026-12-09T02:00:00Z"}})
json.dump(ext, open(os.path.join(R, "tools", "media-ext.json"), "w"), indent=0)
shutil.copyfile(os.path.join(R, "tools", "media-ext.json"), os.path.join(R, "media-ext.json"))
json.dump({"writes": writes}, open(os.path.join(R, "tools", "nature-writes.json"), "w"), ensure_ascii=False, indent=1)
print(len(writes), "writes")
