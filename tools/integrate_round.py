"""Add or update shots from a picks file. Usage: FFMPEG=... python3 -I tools/integrate_round.py <picks.json> <live-state.json>
Each pick: {"sid", "src": "<folder>/<id>" (manifest dir + id), "dur", "vfrom"?, "new": {"n", "like": "<sibling sid>"}?, "data": {...extra fields}}."""
import hashlib, json, os, shutil, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = os.environ.get("FFMPEG", "ffmpeg")
picks, live = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))["docs"]
ext = json.load(open(os.path.join(R, "tools", "media-ext.json")))
mans = {}
def man(folder):
    if folder not in mans: mans[folder] = {e["id"]: e for e in json.load(open(os.path.join(folder, "manifest.json")))}
    return mans[folder]
def put_media(path):
    data = open(path, "rb").read(); i = hashlib.sha256(data).hexdigest()[:32]; x = os.path.splitext(path)[1]
    shutil.copyfile(path, os.path.join(R, "media", i + x)); ext[i] = x; return i
SITE = {"pexels": "Pexels", "pixabay": "Pixabay", "mixkit": "Mixkit", "coverr": "Coverr", "commons": "Wikimedia Commons"}
writes = []
for pk in picks:
    folder, cid = pk["src"].rsplit("/", 1); m = man(folder)[cid]
    vfrom = float(pk.get("vfrom") or 0)
    d = {"dur": pk["dur"], "status": "review", "deleted": False, "updatedAt": "2026-12-09T07:00:00Z"}
    if m.get("type") == "video":
        vf = os.path.join(folder, m["file"]); d["videoId"] = put_media(vf); d["vfrom"] = vfrom
        if vfrom:
            tmp = os.path.join(tempfile.mkdtemp(), cid + ".webp")
            subprocess.run([FF, "-y", "-loglevel", "error", "-ss", str(vfrom), "-i", vf, "-frames:v", "1", "-c:v", "libwebp", "-quality", "82", tmp], check=True)
            d["imageId"] = put_media(tmp)
        else:
            d["imageId"] = put_media(os.path.join(folder, m["poster"]))
    else:
        d["imageId"] = put_media(os.path.join(folder, m.get("file") or m["poster"])); d["videoId"] = {"__delete__": True}; d["vfrom"] = {"__delete__": True}
    src = str(m.get("source", "")).lower()
    site = next((v for k, v in SITE.items() if k in src or k in str(m.get("pageUrl", ""))), m.get("source", ""))
    lic = m.get("license", "").split(" (")[0]
    d["credit"] = f"{m.get('author', '')}, {lic}, {site}"; d["sourceUrl"] = m.get("pageUrl", "")
    d["pic"] = m.get("what", "")
    d.update(pk.get("data", {}))
    path = "shots/" + pk["sid"]
    if pk.get("new"):
        base = live["shots/" + pk["new"]["like"]]["data"]
        doc = {k: base.get(k) for k in ("act", "actN", "actTitle", "band", "strand") if base.get(k) is not None}
        doc.update({"kind": "cap", "n": pk["new"]["n"], "createdAt": "2026-12-09T07:00:00Z", "tags": []})
        doc.update({k: v for k, v in d.items() if not (isinstance(v, dict) and v.get("__delete__"))})
        writes.append({"op": "set", "path": path, "data": doc})
    else:
        writes.append({"op": "update", "path": path, "data": d, "if_version": live[path]["v"]})
json.dump(ext, open(os.path.join(R, "tools", "media-ext.json"), "w"), indent=0)
shutil.copyfile(os.path.join(R, "tools", "media-ext.json"), os.path.join(R, "media-ext.json"))
json.dump({"writes": writes}, open(os.path.join(R, "tools", "round-writes.json"), "w"), ensure_ascii=False, indent=1)
print(len(writes), "writes")
