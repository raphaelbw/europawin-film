"""Render the EuropaWin film "Built together", v5 grammar (Raphaël, 2026-12-12).

python3 -I film5.py <state.json> <media dir> <out.mp4> [--only sid,sid]

Benchmarks: the Andrenam mission film and CX2 "The Mission" (both by Slide Studio), YC launch films, a16z "It's Time to Build".
- 16:9 frame (2.39:1 in v5 was too thin on phones), 24 fps, one cinematic grade, straight cuts on the beat, no zoom on footage or archive.
- Opens straight on landscape footage. No title cards: a voice-over carries the story, with small subtitles.
- The past plays on a smaller vintage screen on black (Raphaël, 2026-12-12: "a screen with corner, the shade in the
  screen, the rest black, vintage like the other videos"): rounded corners, the shade inside the screen, faded blacks,
  warm tone, grain, a light flicker and gate weave; a small place and year label above it. Modern footage and paintings run full frame.
- Ends on the brand gradient with the logo.

Shot fields used (docs shots/<id>): n, kind, style (full | framed | end), imageId, videoId, vfrom, speed, dur,
grain, label (place and year above a framed screen; falls back to where; empty = none), cropY (0..1 vertical crop for full frame), push (slow push-in, paintings only),
vo5: [{media, at, text, sub}] voice lines that start in this shot (at = seconds into the shot).
film/settings: musicChosen, musicStart5.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FF = os.environ.get("FFMPEG") or os.path.join(os.path.dirname(HERE), "ff/node_modules/ffmpeg-static/ffmpeg")
W, H, FPS = 1920, 1080, 24   # 16:9 since v6 (Raphaël, 2026-12-12: 2.39:1 was too thin on phones)
NAVY = (0, 15, 46); WHITE = (255, 255, 255)
F = lambda name, size: ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
CODE_VERSION = "v6"  # segments unchanged in v7/v8; audio is not cached
# one cinematic grade for modern footage: a touch of contrast, cooler shadows, warmer highlights, light vignette
GRADE = "eq=contrast=1.06:saturation=0.92,colorbalance=rs=-0.025:bs=0.035:rh=0.03:gh=0.01:bh=-0.025,vignette=PI/7"
GRADE_ARCHIVE = "eq=contrast=1.04"
SKY_STOPS = [(-0.6872, (0, 94, 230)), (0.1754, (209, 226, 245)), (0.5361, (250, 248, 242)), (0.7818, (250, 241, 210)), (1.6714, (253, 199, 30))]
INSET_W, INSET_H = 0.60, 0.78   # largest share of the frame the archive screen may take
RADIUS = 26
# vintage screen: faded blacks, a warm cast, the shade inside the screen, a light flicker
VINTAGE = ("curves=all='0/0.06 0.5/0.52 1/0.94',colorchannelmixer=rr=0.94:rg=0.06:gr=0.03:gg=0.92:gb=0.05:bg=0.04:bb=0.86,"
           "eq=eval=frame:contrast=1.06:saturation=0.78:brightness='0.012*sin(t*31)+0.01*(random(1)-0.5)'")  # no shade inside the screen (Raphaël, v5 review: "reduce the shadow or remove it")

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0: raise SystemExit("ffmpeg failed: " + " ".join(cmd)[:500] + "\n" + r.stderr[-1800:])
    return r

def probe(path):
    r = subprocess.run([FF, "-i", path], capture_output=True, text=True).stderr
    import re
    m = re.search(r"Video: .*?(\d{2,5})x(\d{2,5})", r); d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
    wh = (int(m.group(1)), int(m.group(2))) if m else None
    dur = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0
    return wh, dur

def count_frames(path):
    import re
    out = subprocess.run([FF, "-i", path, "-map", "0:v", "-c", "copy", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"frame=\s*(\d+)", out); return int(m[-1]) if m else 0

def media_path(media, i):
    for x in (".mp4", ".webp", ".jpg", ".png", ".m4a", ".wav"):
        p = os.path.join(media, i + x)
        if os.path.exists(p): return p
    return None

def sky(k=1.0):
    v = 0.5 + (np.arange(H) / H - 0.5) / k
    pos = [p for p, _ in SKY_STOPS]; cols = np.array([c for _, c in SKY_STOPS], float)
    rgb = np.stack([np.interp(v, pos, cols[:, j]) for j in range(3)], 1)
    return Image.fromarray(np.repeat(rgb[:, None, :], W, 1).astype(np.uint8), "RGB").convert("RGBA")

def ease(x):
    x = min(1.0, max(0.0, x)); return 1 - (1 - x) ** 3

# ---- beat grid (same as render.py) ----
def beat_grid(src):
    sr, hop, win = 22050, 512, 2048
    raw = subprocess.run([FF, "-loglevel", "error", "-i", src, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::hop] * np.hanning(win)
    flux = np.maximum(0, np.diff(np.log1p(np.abs(np.fft.rfft(frames, axis=1)) * 10), axis=0)).sum(axis=1)
    flux = (flux - flux.mean()) / (flux.std() + 1e-9); fr = sr / hop
    ac = np.correlate(flux, flux, mode="full")[len(flux) - 1:]; lags = np.arange(len(ac)) / fr
    period = np.argmax(ac * ((lags > 60 / 180) & (lags < 60 / 60))) / fr
    best, off0 = -1, 0.0
    for off in np.arange(0, period, 1 / fr):
        idx = (np.arange(off, len(flux) / fr, period) * fr).astype(int); idx = idx[idx < len(flux)]
        if flux[idx].sum() > best: best, off0 = flux[idx].sum(), off
    return [float(b) for b in np.arange(off0, len(x) / sr, period)], float(period)

LOOPS = {"001ae68b0e2996c6003c0192010bfb69": (64.203, 98.383)}  # score id -> (A, B): B jumps back to A

def plan(shots, beats):
    """Cut times: each cut snaps to the nearest beat (within 0.3 s). A voice line may run on over the next cuts."""
    out, t = [], 0.0
    for n, sid, s in shots:
        dur = float(s.get("dur") or 2.0); want = t + dur
        if s.get("vo5"):  # a shot that carries a voice line never ends before the line's planned room: round up to the next beat
            cands = [b for b in beats if want - 0.02 <= b <= want + 0.56]
        else:
            cands = [b for b in beats if b >= t + min(0.4, dur * 0.7) and abs(b - want) <= 0.3]
        end = min(cands, key=lambda b: abs(b - want)) if cands else want
        f0, f1 = int(round(t * FPS)), int(round(end * FPS))
        out.append((f0, max(1, f1 - f0))); t = f1 / FPS
    return out

# ---- segments ----
def seg_full(s, media, out, nf):
    vid = media_path(media, s.get("videoId") or "") if s.get("videoId") else None
    img = media_path(media, s.get("imageId") or "") if s.get("imageId") else None
    cy = float(s.get("cropY", 0.5)); grain = ",noise=alls=10:allf=t" if s.get("grain") else ""
    crop = f"crop={W}:{H}:(iw-{W})/2:(ih-{H})*{cy:.3f}"
    if vid:
        speed = float(s.get("speed") or 1.0)
        pre = "setpts=PTS-STARTPTS" + (f",setpts=PTS/{speed}" if speed != 1.0 else "")
        cmd = [FF, "-y", "-loglevel", "error", "-ss", str(float(s.get("vfrom") or 0)), "-i", vid, "-frames:v", str(nf), "-an",
               "-vf", f"{pre},tpad=stop_mode=clone:stop_duration=30,fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,{crop},{GRADE}{grain}"]
    else:
        if s.get("push"):  # slow push-in, paintings only
            z = f"1+0.045*on/{nf}"
            vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase:flags=lanczos,crop={W*2}:{H*2}:(iw-{W*2})/2:(ih-{H*2})*{cy:.3f},"
                  f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},{GRADE}{grain}")
        else:
            vf = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,{crop},{GRADE}{grain}"
        cmd = [FF, "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-i", img, "-frames:v", str(nf), "-an", "-vf", vf]
    run(cmd + ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(FPS), out])

def framed_layout(aspect):
    bw, bh = W * INSET_W, H * INSET_H
    w, h = (bw, bw / aspect) if bw / aspect <= bh else (bh * aspect, bh)
    w, h = int(round(w / 2) * 2), int(round(h / 2) * 2)
    x, y = (W - w) // 2, (H - h) // 2 - 16
    return w, h, x, y

def framed_bg(label, w, h, x, y):
    """Black, with the small place label above the screen."""
    img = Image.new("RGBA", (W, H), (4, 4, 6, 255))
    if label:
        f = F("Ronzino-Medium.otf", 30); dd = ImageDraw.Draw(img); xx = x + 2
        for ch in label:  # lightly tracked
            dd.text((xx, y - 16), ch, font=f, fill=(255, 255, 255, 150), anchor="ls"); xx += f.getlength(ch) + 0.8
    return img

def seg_framed(s, media, out, nf, tmp):
    vid = media_path(media, s.get("videoId") or "") if s.get("videoId") else None
    img = media_path(media, s.get("imageId") or "") if s.get("imageId") else None
    src = vid or img; (mw, mh), _ = probe(src)
    w, h, x, y = framed_layout(mw / mh)
    bgp = os.path.join(tmp, f"bg_{os.getpid()}_{w}x{h}.png"); framed_bg(s["label"] if "label" in s else (s.get("where") or ""), w, h, x, y).convert("RGB").save(bgp)
    mk = Image.new("L", (w, h), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, w - 1, h - 1], radius=RADIUS, fill=255)
    mkp = os.path.join(tmp, f"mk_{os.getpid()}_{w}x{h}.png"); mk.save(mkp)
    grain = ",noise=alls=16:allf=t" if s.get("grain") else ",noise=alls=9:allf=t"
    if vid:
        inp = ["-ss", str(float(s.get("vfrom") or 0)), "-i", vid]
        pre = "setpts=PTS-STARTPTS" + (f",setpts=PTS/{float(s['speed'])}" if s.get("speed") else "") + f",tpad=stop_mode=clone:stop_duration=30,fps={FPS},"
    else:
        inp = ["-loop", "1", "-framerate", str(FPS), "-i", img]; pre = ""
    fc = (f"[1:v]{pre}scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},{GRADE_ARCHIVE},{VINTAGE}{grain},format=rgba[m];"
          f"[2:v]format=gray,scale={w}:{h}[k];[m][k]alphamerge[mm];"
          f"[0:v][mm]overlay=x='{x}+trunc(random(0)*2.2)':y='{y}+trunc(random(0)*2.2)':format=auto,format=yuv420p[v]")  # gate weave
    run([FF, "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-i", bgp] + inp + ["-loop", "1", "-i", mkp,
         "-filter_complex", fc, "-map", "[v]", "-frames:v", str(nf), "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-pix_fmt", "yuv420p", "-r", str(FPS), out])

def seg_end(out, nf, tmp):
    logo = Image.open(os.path.join(HERE, "brand", "logo-navy.png")).convert("RGBA")
    lw = 640; logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
    fd = tempfile.mkdtemp(dir=tmp); f = F("Ronzino-Medium.otf", 40); url = "europawin.eu"
    for i in range(nf):
        t = i / FPS; img = sky(2.6 - 1.6 * ease(t / 1.8))
        e = ease((t - 0.4) / 1.1)
        if e > 0:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); lay.alpha_composite(logo, ((W - lw) // 2, H // 2 - logo.height // 2 - 40 + int((1 - e) * 30)))
            lay.putalpha(lay.getchannel("A").point(lambda a, e=e: int(a * e))); img.alpha_composite(lay)
        e2 = ease((t - 1.3) / 0.9)
        if e2 > 0: ImageDraw.Draw(img).text(((W - f.getlength(url)) / 2, H // 2 + 160), url, font=f, fill=NAVY + (int(255 * e2),))
        img.convert("RGB").save(os.path.join(fd, f"{i:04d}.png"))
    run([FF, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(fd, "%04d.png"), "-frames:v", str(nf),
         "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(FPS), out])
    shutil.rmtree(fd)

# ---- subtitles ----
def ass_time(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

def chunks(text, maxc=46):
    """Split a line into subtitle chunks at commas or near the middle."""
    if len(text) <= maxc: return [text]
    parts, cur = [], ""
    for piece in text.replace(", ", ",| ").split("|"):
        if cur and len(cur) + len(piece) > maxc: parts.append(cur.strip()); cur = piece
        else: cur += piece
    if cur.strip(): parts.append(cur.strip())
    out = []
    weak = {"a", "an", "the", "of", "in", "to", "from", "and", "on", "at", "for", "with", "our", "we"}
    for p in parts:
        if len(p) <= maxc + 8: out.append(p); continue
        words = p.split(); best = None
        for i in range(1, len(words)):  # balanced split that never leaves a weak word at the end of the first half
            a, b = " ".join(words[:i]), " ".join(words[i:])
            score = abs(len(a) - len(b)) + (40 if words[i - 1].lower() in weak else 0)
            if best is None or score < best[0]: best = (score, a, b)
        out += [best[1], best[2]]
    return [o for o in out if o]

def write_ass(path, events):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Light,Ronzino,41,&H00FFFFFF,&H00FFFFFF,&HA8140600,&HFF000000,0,0,0,0,100,100,0.8,0,1,6,0,2,100,100,58,1
Style: Navy,Ronzino,41,&H002E0F00,&H002E0F00,&H00000000,&H00000000,0,0,0,0,100,100,0.8,0,1,0,0,2,100,100,58,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = sorted(events)
    lines = []
    for k, (a, b, st, tx) in enumerate(events):
        if k + 1 < len(events): b = min(b, events[k + 1][0] - 0.03)
        fx = "{\\fad(120,120)\\blur8}" if st == "Light" else "{\\fad(120,120)}"
        lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},{st},,0,0,0,,{fx}{tx}")
    open(path, "w").write(head + "\n".join(lines) + "\n")

def main():
    state, media, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    only = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
    docs = json.load(open(state))["docs"]
    shots = sorted(((v["data"].get("n", 0), k[6:], v["data"]) for k, v in docs.items() if k.startswith("shots/") and not v["data"].get("deleted")))
    if only: shots = [x for x in shots if x[1] in only]
    st = docs.get("film/settings", {}).get("data", {})
    music = media_path(media, st.get("musicChosen", "")); mstart = float(st.get("musicStart5", 0))
    # voice lengths
    for _, _, s in shots:
        for v in s.get("vo5") or []:
            p = media_path(media, v["media"]); v["len"] = probe(p)[1] if p else 0; v["path"] = p
    beats, period = beat_grid(music) if music else ([], 0.5)
    bf = [b - mstart for b in beats if b - mstart > 0.3]
    P = plan(shots, bf)
    # The score must outlast the film: start it earlier when the cut is longer than the music left after musicStart5
    # (v7: 114.7 s of film, 108 s of score from 10 s; a short score deadlocked the mix in asplit).
    mdur = probe(music)[1] if music else 0
    # A cut longer than the score: repeat a 16-bar phrase where the music matches itself (score_loop.py found it),
    # so the score keeps its musicStart5 instead of starting early.
    loop = st.get("musicLoop5") or LOOPS.get(os.path.splitext(os.path.basename(music or ""))[0])
    if music and loop and mstart + (P[-1][0] + P[-1][1]) / FPS > mdur - 0.3:
        A, Bp = loop; xf = 0.06
        ext = os.path.join(HERE, "cache5", f"score_{os.path.basename(music)}_{A}_{Bp}.wav")
        if not os.path.exists(ext):
            run([FF, "-y", "-loglevel", "error", "-i", music, "-filter_complex",
                 f"[0:a]atrim=0:{Bp},asetpts=PTS-STARTPTS[a];[0:a]atrim={A},asetpts=PTS-STARTPTS[b];[a][b]acrossfade=d={xf}:c1=tri:c2=tri",
                 "-ar", "48000", ext])
        beats = [b for b in beats if b < Bp - xf] + [round(b - A + Bp - xf, 3) for b in beats if b >= A]
        music, mdur = ext, probe(ext)[1]
        bf = [b - mstart for b in beats if b - mstart > 0.3]; P = plan(shots, bf)
        print(f"NOTE score extended: {A}s to {Bp}s repeats once, {mdur:.1f}s of music", flush=True)
    if music and mstart + P[-1][0] / FPS + P[-1][1] / FPS > mdur - 0.3:
        mstart = max(0.0, mdur - (P[-1][0] + P[-1][1]) / FPS - 0.5)
        bf = [b - mstart for b in beats if b - mstart > 0.3]; P = plan(shots, bf)
        print(f"NOTE score starts at {mstart:.2f}s so it covers the film ({mdur:.1f}s of music)", flush=True)
        if mstart + (P[-1][0] + P[-1][1]) / FPS > mdur - 0.1: print("WARNING the film is longer than the score: the end runs on silence", flush=True)
    cache = os.path.join(HERE, "cache5"); os.makedirs(cache, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="ew5-", dir=os.path.join(HERE, "tmp") if os.path.isdir(os.path.join(HERE, "tmp")) else None)
    parts, timing, events, vos = [], [], [], []
    for i, (n, sid, s) in enumerate(shots):
        f0, nf = P[i]; t0 = f0 / FPS
        style = s.get("style") or ("end" if s.get("kind") == "end" else "full")
        timing.append({"sid": sid, "start": round(t0, 3), "dur": round(nf / FPS, 3), "style": style})
        key = hashlib.sha1(json.dumps([CODE_VERSION, style, nf, {k: s.get(k) for k in ("imageId", "videoId", "vfrom", "speed", "grain", "where", "label", "cropY", "push")}], sort_keys=True, default=str).encode()).hexdigest()[:16]
        seg = os.path.join(cache, f"{sid}_{key}.mp4")
        if not os.path.exists(seg):
            if style == "end": seg_end(seg, nf, tmp)
            elif style == "framed": seg_framed(s, media, seg, nf, tmp)
            else: seg_full(s, media, seg, nf)
        nseg = count_frames(seg)
        if nseg != nf:
            fixed = seg[:-4] + "_fix.mp4"
            run([FF, "-y", "-loglevel", "error", "-i", seg, "-vf", f"tpad=stop_mode=clone:stop_duration=30,trim=end_frame={nf},setpts=PTS-STARTPTS",
                 "-frames:v", str(nf), "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(FPS), fixed])
            os.replace(fixed, seg); print(f"  {sid}: {nseg} frames fixed to {nf}", flush=True)
        parts.append(seg)
        for v in s.get("vo5") or []:
            a = t0 + float(v.get("at", 0)); vos.append((a, v["path"]))
            subs = chunks(v.get("sub") or v.get("text") or ""); L = max(0.5, v["len"]); tot = sum(len(c) for c in subs)
            c0 = a
            for c in subs:
                c1 = c0 + L * len(c) / tot
                events.append([c0, c1 + (0.25 if c is subs[-1] else 0.0), c]); c0 = c1
        print(f"{sid:6s} {style:6s} {nf / FPS:5.2f}s at {t0:6.2f}", flush=True)
    total = sum(p[1] for p in P) / FPS
    vos.sort()
    for (a1, p1), (a2, p2) in zip(vos, vos[1:]):
        L1 = probe(p1)[1]
        if a1 + L1 > a2 - 0.1: print(f"WARNING voice overlap at {a2:.2f}s: previous line ends {a1 + L1:.2f}s", flush=True)
    # subtitle style follows the shot under it: Navy on the sky (framed), light on footage; split at style changes
    bounds = [(t["start"], t["start"] + t["dur"], "Navy" if t["style"] == "end" else "Light") for t in timing]
    evs = []
    for a, b, tx in events:
        pieces = [(max(a, s0), min(b, s1), stl) for s0, s1, stl in bounds if min(b, s1) - max(a, s0) > 0.04]
        if len(pieces) > 1:  # a line that crosses a cut: drop slivers, extend the neighbour instead
            keep = [pc for pc in pieces if pc[1] - pc[0] >= 0.35] or [max(pieces, key=lambda pc: pc[1] - pc[0])]
            if len({pc[2] for pc in keep}) == 1: keep = [(keep[0][0], keep[-1][1], keep[0][2])]
            pieces = keep
        evs += [(lo, hi, stl, tx) for lo, hi, stl in pieces]
    ass = os.path.join(tmp, "subs.ass"); write_ass(ass, evs)
    json.dump({"musicStart": mstart, "timing": timing, "subs": evs}, open(os.path.splitext(outp)[0] + ".timing.json", "w"))
    lst = os.path.join(tmp, "list.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    silent = os.path.join(tmp, "silent.mp4")
    run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    subbed = os.path.join(tmp, "subbed.mp4")
    run([FF, "-y", "-loglevel", "error", "-i", silent, "-vf", f"ass={ass}:fontsdir={os.path.join(HERE, 'fonts')}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", subbed])
    # audio: voice lines placed in time, music ducked under the voice
    inputs, fc, labels = [], [], []
    for k, (a, p) in enumerate(vos):
        inputs += ["-i", p]; ms = int(a * 1000)
        fc.append(f"[{k + 2}:a]aresample=48000,aformat=channel_layouts=mono,adelay={ms}|{ms},apad[v{k}]"); labels.append(f"[v{k}]")
    nv = len(vos)
    if nv:
        fc.append("".join(labels) + f"amix=inputs={nv}:normalize=0:duration=longest,atrim=0:{total:.3f},highpass=f=80,acompressor=threshold=0.1:ratio=3:attack=5:release=120,"
                  f"aformat=channel_layouts=stereo,asplit=2[vo][sc]")
    fc.append(f"[1:a]atrim={mstart:.3f}:{mstart + total:.3f},asetpts=PTS-STARTPTS,apad,atrim=0:{total:.3f},afade=t=in:st=0:d=1.2,afade=t=out:st={max(0, total - 3):.3f}:d=3,"
              f"aresample=48000,aformat=channel_layouts=stereo,volume=0.8[mu]")
    if nv:
        fc.append("[mu][sc]sidechaincompress=threshold=0.025:ratio=5:attack=20:release=450:makeup=1[duck];"
                  "[duck][vo]amix=inputs=2:normalize=0:weights=1 1.5,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a]")
    else:
        fc.append("[mu]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a]")
    run([FF, "-y", "-loglevel", "error", "-i", subbed, "-i", music] + inputs + ["-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{total:.3f}", outp])
    print("DONE", outp, f"{total:.1f}s", flush=True)
    shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
