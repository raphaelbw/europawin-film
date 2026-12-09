"""Render the EuropaWin film "Built together" to one MP4.

python3 -I render.py <state.json> <media dir> <out.mp4> [--only sid,sid] [--preview]

Grammar (Raphaël, 2026-12-09, after the Andrenam mission film): almost no text on footage.
- Landscapes, culture flashes, artists, launches: no text at all.
- Key shots: a small animated data readout lower left (label, hairline drawing on,
  value that counts up or wipes in), the way a sonar HUD reads, never a caption.
- Big words only on navy statement cards (It's time for ... to win, We still do, the ask).
- Ends on the brand gradient with the logo.
"""
import json, math, os, shutil, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FF = os.environ.get("FFMPEG") or "ffmpeg"
W, H, FPS = 1920, 1080, 30
NAVY = (0, 15, 46); YELLOW = (253, 199, 30); WHITE = (255, 255, 255); PAPER = (250, 248, 242)
F = lambda name, size: ImageFont.truetype(os.path.join(HERE, "fonts", name), size)

# ---- what each shot shows on screen (only these shots carry text) ----
# readout: (label, value, kind) kind = "year" (ticks up from value-60), "num" (ticks from 0), "word" (wipes in)
READOUT = {
    "s017": ("Helsinki · women vote", "1906", "year"),
    "s024": ("Baltic Way · people holding hands", "2,000,000", "num"),
    "s025": ("Berlin · the Wall falls", "1989", "year"),
    "s028": ("Kyiv · holds", "2022", "year"),
    "s031": ("Marie Curie · Nobel Prizes", "2", "num"),
    "s035": ("Concorde · km/h", "2,180", "num"),
    "s035b": ("Airbus · world planemakers", "#1", "word"),
    "s037": ("Geneva · the web, given away", "1989", "year"),
    "s039": ("High-speed rail · world's largest network", "6,600 km", "num"),
    "s041": ("Rosetta · landing on a comet", "510,000,000 km", "num"),
    "s042": ("Lyon · the Lumière brothers", "1895", "year"),
    "s056": ("Every advanced chip", "Veldhoven", "word"),
    "s057": ("COVID vaccine · designed in", "Weeks", "word"),
    "s058": ("Frontier AI · open models", "Open", "word"),
    "s059": ("Tallinn · public services online", "100%", "num"),
    "s060": ("Brenner · longest rail tunnel", "64 km", "num"),
}
FLASH_ACTS = True
# Caladh-style target lock (YC F26 launch film, shared on the Pelagon Slack): corner brackets close in on the
# subject, then a leader line joins it to the readout. Boxes are fractions of the frame; None = no lock.
BOX = {
    "s017": (0.60, 0.12, 0.71, 0.31), "s024": (0.55, 0.15, 0.80, 0.55), "s025": (0.37, 0.14, 0.62, 0.45),
    "s028": (0.30, 0.38, 0.70, 0.78), "s031": (0.21, 0.15, 0.40, 0.43), "s035": (0.04, 0.33, 0.88, 0.62),
    "s037": (0.70, 0.38, 0.86, 0.56), "s056": (0.25, 0.14, 0.56, 0.31), "s057": (0.50, 0.30, 0.72, 0.95),
    "s058": (0.35, 0.40, 0.70, 0.90), "s059": (0.28, 0.40, 0.56, 0.95), "s060": (0.30, 0.20, 0.72, 0.98),
}

def ease(x):
    x = min(1.0, max(0.0, x)); return 1 - (1 - x) ** 3

def ease_io(x):
    x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("ffmpeg failed: " + " ".join(cmd)[:400] + "\n" + r.stderr[-1500:])

# ---- text drawing helpers ----
def text_size(font, s):
    b = font.getbbox(s); return b[2] - b[0], b[3] - b[1], b

def ticker_value(value, kind, p):
    """String shown at progress p (0..1) for a counting value."""
    import re
    m = re.search(r"[\d,]+", value)
    if not m or kind == "word":
        return value
    digits = m.group(0); target = int(digits.replace(",", ""))
    start = max(0, target - 60) if kind == "year" else 0
    cur = int(round(start + (target - start) * ease(p)))
    s = f"{cur:,}" if "," in digits else str(cur)
    return value[:m.start()] + s + value[m.end():]

def draw_readout(img, label, value, kind, t, dur):
    """Data readout lower left: label, hairline, big value. t in seconds into the shot."""
    d = ImageDraw.Draw(img)
    fl = F("Ronzino-Medium.otf", 30); fv = F("Inter-600.ttf", 104)
    x0, ybase = 120, H - 132
    out = 1.0 - ease_io((t - (dur - 0.18)) / 0.18) if dur > 0.8 else 1.0
    # label types on
    pl = min(1.0, max(0.0, (t - 0.04) / 0.28)); n = int(round(len(label) * pl))
    if n:
        a = int(235 * out); d.text((x0, ybase - 150), label[:n], font=fl, fill=(255, 255, 255, a))
    # hairline draws left to right
    ph = ease((t - 0.08) / 0.35)
    if ph > 0:
        lw = int(520 * ph); a = int(150 * out)
        d.rectangle([x0, ybase - 108, x0 + lw, ybase - 107], fill=(255, 255, 255, a))
    # value
    pv = (t - 0.14) / 0.55
    if pv > 0:
        s = ticker_value(value, kind, pv)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        ld.text((x0 - 4, ybase - 100), s, font=fv, fill=(255, 255, 255, int(255 * out)))
        if kind == "word":  # wipe in from the left with a slight rise
            tw, th, _ = text_size(fv, s); e = ease(pv)
            mask = Image.new("L", img.size, 0); md = ImageDraw.Draw(mask)
            md.rectangle([x0 - 10, 0, x0 - 10 + int((tw + 30) * e), H], fill=255)
            layer.putalpha(Image.composite(layer.getchannel("A"), Image.new("L", img.size, 0), mask))
            layer = layer.transform(img.size, Image.AFFINE, (1, 0, 0, 0, 1, int(-14 * (1 - e))))
        img.alpha_composite(layer)

def draw_lock(img, box, t, dur):
    """Corner brackets that close in on the subject, then a leader line down to the readout."""
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    e = ease((t - 0.02) / 0.32); out = 1.0 - ease_io((t - (dur - 0.18)) / 0.18) if dur > 0.8 else 1.0
    if e <= 0: return
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; grow = 1 + 0.35 * (1 - e)
    ax0, ay0, ax1, ay1 = cx + (x0 - cx) * grow, cy + (y0 - cy) * grow, cx + (x1 - cx) * grow, cy + (y1 - cy) * grow
    arm = max(22, min(46, 0.18 * min(x1 - x0, y1 - y0))); a = int(235 * min(1, e * 1.5) * out); c = (255, 255, 255, a); w = 3
    for (px, py, sx, sy) in ((ax0, ay0, 1, 1), (ax1, ay0, -1, 1), (ax0, ay1, 1, -1), (ax1, ay1, -1, -1)):
        d.line([(px, py), (px + sx * arm, py)], fill=c, width=w); d.line([(px, py), (px, py + sy * arm)], fill=c, width=w)
    # leader: from the readout's hairline end to the box's bottom-left corner, drawn after the lock
    pl = ease((t - 0.3) / 0.3)
    if pl > 0:
        sx, sy = 120 + 520, H - 132 - 108; ex, ey = x0, y1
        if ey > sy - 20: ex, ey = x1, y1  # subject low in frame: aim at the other corner
        mx, my = sx + (ex - sx) * pl, sy + (ey - sy) * pl
        d.line([(sx, sy), (mx, my)], fill=(255, 255, 255, int(120 * out)), width=1)
        if pl >= 1: d.ellipse([ex - 4, ey - 4, ex + 4, ey + 4], fill=(253, 199, 30, int(255 * out)))

def opening_title(img, t, dur):
    """Film title on the first landscape, top left, the way a launch film opens."""
    e = ease((t - 0.25) / 0.6); out = 1.0 - ease_io((t - (dur - 0.35)) / 0.35)
    if e <= 0: return
    logo = Image.open(os.path.join(HERE, "brand", "logo-white.png")).convert("RGBA")
    lw = 230; logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); lay.alpha_composite(logo, (110, 92))
    ld = ImageDraw.Draw(lay); f = F("Ronzino-Medium.otf", 30); s = "Built together"; x = 112
    for ch in s:  # tracked out by hand
        ld.text((x, 92 + logo.height + 26), ch, font=f, fill=(255, 255, 255, 235)); x += f.getlength(ch) + 5.5
    lay.putalpha(lay.getchannel("A").point(lambda v: int(v * e * out)))
    img.alpha_composite(lay)

def card_frame(lines, t, dur, roll=None, bg="navy", static=False):
    """Statement card. lines: list of rows, each a list of (word, colour). Words appear one by one."""
    img = Image.new("RGBA", (W, H), NAVY + (255,))
    # soft depth: darker edges
    vg = Image.new("L", (W, H), 0); vd = ImageDraw.Draw(vg)
    vd.ellipse([-W * 0.2, -H * 0.35, W * 1.2, H * 1.35], fill=255); vg = vg.filter(ImageFilter.GaussianBlur(160))
    dark = Image.new("RGBA", (W, H), (0, 6, 20, 255)); img = Image.composite(img, dark, vg).convert("RGBA")
    font = F("Inter-800.ttf", 136 if max(len(" ".join(w for w, _ in r)) for r in lines) < 26 else 108)
    space = font.getlength(" ")
    rows = []
    for r in lines:
        widths = [font.getlength(w) for w, _ in r]
        rows.append((r, widths, sum(widths) + space * (len(r) - 1)))
    lh = int(font.size * 1.08); top = H // 2 - lh * len(rows) // 2 - int(font.size * 0.12)
    k = 0; step = min(0.11, 0.7 / max(1, sum(len(r) for r in lines)))
    out = 1.0 - ease_io((t - (dur - 0.2)) / 0.2)
    for ri, (r, widths, total) in enumerate(rows):
        x = (W - total) / 2; y = top + ri * lh
        for (word, col), wd in zip(r, widths):
            is_roll = word == "{ROLL}"
            if is_roll and roll:
                word, col = roll(t); wd = font.getlength(word)
                if static: e_roll = ease((t % 0.5) / 0.18)
            e = 1.0 if (static and word != "{ROLL}" and not (roll and col == YELLOW)) else ease((t - 0.1 - k * step) / 0.32)
            if e > 0:
                lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
                ld.text((x, y + (1 - e) * 40), word, font=font, fill=col + (int(255 * e * out),))
                if e < 1: lay = lay.filter(ImageFilter.GaussianBlur((1 - e) * 6))
                img.alpha_composite(lay)
            x += wd + space; k += 1
    return img

def end_frame(t, dur):
    """Brand ending: the sky gradient settles, the logo rises in."""
    stops = [(-0.6872, (0, 94, 230)), (0.1754, (209, 226, 245)), (0.5361, (250, 248, 242)), (0.7818, (250, 241, 210)), (1.6714, (253, 199, 30))]
    k = 2.6 - 1.6 * ease(t / 1.8)  # gradient height from 260% to 100%
    col = Image.new("RGB", (1, H))
    for y in range(H):
        v = 0.5 + (y / H - 0.5) / k
        for i in range(len(stops) - 1):
            if v <= stops[i + 1][0] or i == len(stops) - 2:
                a, ca = stops[i]; b, cb = stops[i + 1]; f = min(1, max(0, (v - a) / (b - a)))
                col.putpixel((0, y), tuple(int(ca[j] + (cb[j] - ca[j]) * f) for j in range(3))); break
    img = col.resize((W, H)).convert("RGBA")
    logo = Image.open(os.path.join(HERE, "brand", "logo-navy.png")).convert("RGBA")
    lw = 640; logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
    e = ease((t - 0.5) / 1.1)
    if e > 0:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        lay.alpha_composite(logo, ((W - lw) // 2, H // 2 - logo.height // 2 - 40 + int((1 - e) * 30)))
        lay.putalpha(lay.getchannel("A").point(lambda a: int(a * e)))
        img.alpha_composite(lay)
    e2 = ease((t - 1.4) / 0.9)
    if e2 > 0:
        d = ImageDraw.Draw(img); f = F("Ronzino-Medium.otf", 40); s = "europawin.eu"
        d.text(((W - f.getlength(s)) / 2, H // 2 + 150), s, font=f, fill=NAVY + (int(255 * e2),))
    return img

# ---- segments ----
def media_path(media, i):
    for x in (".mp4", ".webp", ".jpg", ".png"):
        p = os.path.join(media, i + x)
        if os.path.exists(p): return p
    return None

def base_segment(s, media, out, nframes, old):
    dur = nframes / FPS
    vid = media_path(media, s.get("videoId") or "") if s.get("videoId") else None
    img = media_path(media, s.get("imageId") or "") if s.get("imageId") else None
    # push-in plus a short punch at the cut
    z = f"(1+0.045*on/{nframes}+0.06*pow(max(0,1-on/6),2))"
    zp = f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}"
    grade = "eq=contrast=1.05:saturation=0.96" + (",eq=saturation=0.85,noise=alls=12:allf=t" if old else "") + ",vignette=PI/5"
    if vid:
        cmd = [FF, "-y", "-loglevel", "error", "-ss", str(float(s.get("vfrom") or 0)), "-i", vid, "-frames:v", str(nframes), "-an",
               "-vf", f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase:flags=bicubic,crop={W*2}:{H*2},fps={FPS},{zp},{grade}"]
    elif img:
        cmd = [FF, "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-i", img, "-frames:v", str(nframes), "-an",
               "-vf", f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase:flags=lanczos,crop={W*2}:{H*2},{zp},{grade}"]
    else:
        cmd = [FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x000F2E:s={W}x{H}:r={FPS}", "-frames:v", str(nframes)]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), out]
    run(cmd)

def frames_to_video(frame_fn, nframes, out, tmp):
    fd = tempfile.mkdtemp(dir=tmp)
    for f in range(nframes):
        frame_fn(f).convert("RGB").save(os.path.join(fd, f"{f:04d}.png"))
    run([FF, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(fd, "%04d.png"), "-frames:v", str(nframes),
         "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), out])
    shutil.rmtree(fd)

def overlay(base, frame_fn, nframes, out, tmp):
    fd = tempfile.mkdtemp(dir=tmp)
    for f in range(nframes):
        frame_fn(f).save(os.path.join(fd, f"{f:04d}.png"))
    run([FF, "-y", "-loglevel", "error", "-i", base, "-framerate", str(FPS), "-i", os.path.join(fd, "%04d.png"),
         "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto", "-frames:v", str(nframes),
         "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), out])
    shutil.rmtree(fd)

def split_words(text, colour=WHITE):
    return [(w, colour) for w in text.split()]

def card_spec(s):
    """Rows and roll for split / roll cards."""
    k = s.get("kind")
    if k == "split":
        left, right = s.get("left", ""), s.get("right", "")
        if left.endswith("for") and right == "to win.":  # It's time for ... to win: the gap holds a beat
            return [split_words(left) + [("___", YELLOW)] + split_words(right)], None
        if len(left + right) > 28: return [split_words(left), split_words(right)], None
        return [split_words(left) + split_words(right)], None
    if k == "roll":
        words, land, left, right = s.get("words") or [], s.get("land"), s.get("left", ""), s.get("right", "")
        seq = words + ([land] if land else [])
        def roll(t, dur=float(s.get("dur") or 3)):
            if not seq: return ("", YELLOW)
            span = dur * 0.62; i = min(len(seq) - 1, int(t / span * len(seq))) if t < span else len(seq) - 1
            return (seq[i], YELLOW)
        if right:
            return [split_words(left) + [("{ROLL}", YELLOW)] + split_words(right)], roll
        return [split_words(left), [("{ROLL}", YELLOW)]], roll
    return None, None

def main():
    state, media, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    only = None
    if "--only" in sys.argv: only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    docs = json.load(open(state))["docs"]
    shots = sorted(((v["data"].get("n", 0), k[6:], v["data"]) for k, v in docs.items() if k.startswith("shots/") and not v["data"].get("deleted")))
    music = docs.get("film/settings", {}).get("data", {}).get("musicChosen")
    tmp = tempfile.mkdtemp(prefix="ewfilm-", dir=os.path.join(HERE, "tmp")) if os.path.isdir(os.path.join(HERE, "tmp")) else tempfile.mkdtemp(prefix="ewfilm-")
    parts, tl = [], 0.0
    prev = None
    for n, sid, s in shots:
        dur = float(s.get("dur") or 1); nf = max(1, int(round(dur * FPS)))
        pk = prev
        big = prev is None or prev.get("act") != s.get("act") or (prev.get("strand") or "") != (s.get("strand") or "")
        prev = s
        if only and sid not in only: tl += nf / FPS; continue
        seg = os.path.join(tmp, f"{len(parts):03d}_{sid}.mp4")
        kind = s.get("kind")
        if kind in ("split", "roll"):
            rows, roll = card_spec(s)
            static = kind == "roll" and pk and pk.get("kind") == "split" and pk.get("left") == s.get("left")  # same words as the card before: only the gap word moves
            frames_to_video(lambda f, rows=rows, roll=roll, dur=nf / FPS, st=static: card_frame(rows, f / FPS, dur, roll, static=st), nf, seg, tmp)
        elif kind == "end":
            frames_to_video(lambda f, dur=nf / FPS: end_frame(f / FPS, dur), nf, seg, tmp)
        else:
            old = bool(s.get("grain"))
            base = os.path.join(tmp, f"b_{sid}.mp4"); base_segment(s, media, base, nf, old)
            ro = (s["rlabel"], s["rvalue"], s.get("rkind") or "word") if s.get("rvalue") else (None if "rvalue" in s else READOUT.get(sid))
            sub = s.get("vo")[0] if kind == "paint" and s.get("vo") else None
            flash = FLASH_ACTS and big
            box = (tuple(s["rbox"]) if s.get("rbox") else BOX.get(sid)) if ro else None
            title = sid == shots[[x[1] for x in shots].index(sid)][1] and s.get("kind") == "place" and not any(x[2].get("kind") == "place" for x in shots[:[x[1] for x in shots].index(sid)])
            if ro or sub or flash or title:
                def fr(f, ro=ro, sub=sub, flash=flash, box=box, title=title, dur=nf / FPS):
                    t = f / FPS; im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    if ro:
                        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
                        sd.rectangle([0, H - 420, 980, H], fill=(0, 6, 20, 120)); sh = sh.filter(ImageFilter.GaussianBlur(120))
                        im.alpha_composite(sh)
                        if box: draw_lock(im, box, t, dur)
                        draw_readout(im, *ro, t, dur)
                    if title: opening_title(im, t, dur)
                    if sub:
                        fnt = F("Inter-700.ttf", 52); words = sub.split(); lines, cur = [], ""
                        for w in words:
                            if fnt.getlength(cur + " " + w) > 1300 and cur: lines.append(cur); cur = w
                            else: cur = (cur + " " + w).strip()
                        lines.append(cur)
                        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
                        sd.rectangle([200, H - 330, W - 200, H - 40], fill=(0, 6, 20, 140)); sh = sh.filter(ImageFilter.GaussianBlur(90))
                        im.alpha_composite(sh); d = ImageDraw.Draw(im)
                        e = ease((t - 0.25) / 0.5); out = 1.0 - ease_io((t - (dur - 0.25)) / 0.25)
                        for li, line in enumerate(lines):
                            y = H - 120 - (len(lines) - li) * 66 + (1 - e) * 18
                            d.text(((W - fnt.getlength(line)) / 2, y), line, font=fnt, fill=(255, 255, 255, int(255 * e * out)))
                    if flash:
                        a = int(230 * max(0.0, 1 - t / 0.13))
                        if a: im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, a)))
                    return im
                overlay(base, fr, nf, seg, tmp)
            else:
                shutil.move(base, seg)
        parts.append(seg); tl += nf / FPS
        print(f"{sid:6s} {nf/FPS:5.2f}s  t={tl:6.2f}", flush=True)
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    silent = os.path.join(tmp, "film_silent.mp4")
    run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    total = tl
    mp = media_path(media, music) if music else None
    if mp and not only:
        run([FF, "-y", "-loglevel", "error", "-i", silent, "-i", mp, "-filter_complex",
             f"[1:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,afade=t=out:st={max(0, total - 2.5):.3f}:d=2.5,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", outp])
    else:
        shutil.copyfile(silent, outp)
    print("DONE", outp, f"{total:.1f}s", flush=True)
    shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
