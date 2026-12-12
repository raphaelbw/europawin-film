"""Render the EuropaWin film "Built together" to one MP4.

python3 -I render.py <state.json> <media dir> <out.mp4> [--only sid,sid] [--preview]

Grammar (Raphaël, 2026-12-09, after the Andrenam mission film): almost no text on footage.
- Landscapes, culture flashes, artists, launches: no text at all.
- Key shots: a small animated data readout lower left (label, hairline drawing on,
  value that counts up or wipes in), the way a sonar HUD reads, never a caption.
- Big words only on statement cards in the brand colours (Raphaël, 2026-12-12: flat Blue, flat Yellow or the sky
  gradient, never text on dark navy): giant tight Inter ExtraBold, the rolling word in a colour block, three stars.
- Ends on the brand gradient with the logo.
"""
import hashlib, json, math, os, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FF = os.environ.get("FFMPEG") or "/tmp/claude-1000/-home-agent-orca-workspaces-hexa-desktop-Europawin-2/e08f7c34-73aa-428e-9824-babc3fe30ecb/scratchpad/ff/node_modules/ffmpeg-static/ffmpeg"
W, H, FPS = 1920, 1080, 30
NAVY = (0, 15, 46); YELLOW = (253, 199, 30); WHITE = (255, 255, 255); PAPER = (250, 248, 242); BLUE = (0, 94, 230)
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
FLASH_ACTS = False   # white flashes read as cheap (Raphaël, 2026-12-09): hard cuts on the beat and whip pans instead
MUSIC_START = 15.0   # seconds into the score where the film starts: skips its near-silent intro, lands its hits on the ask
CODE_VERSION = "v4b"  # bump to invalidate the segment cache
WHIP_FRAMES = 5      # frames blurred on each side of a whip cut
RAMP = 2.4           # speed at the edge of a whip cut (speed ramp into and out of it)
# Caladh-style target lock (YC F26 launch film, shared on the Pelagon Slack): corner brackets close in on the
# subject, then a leader line joins it to the readout. Boxes are fractions of the frame; None = no lock.
BOX = {
    "s017": (0.60, 0.12, 0.71, 0.31), "s024": (0.55, 0.15, 0.80, 0.55), "s025": (0.37, 0.14, 0.62, 0.45),
    "s028": (0.30, 0.38, 0.70, 0.78), "s031": (0.21, 0.15, 0.40, 0.43), "s035": (0.04, 0.33, 0.88, 0.62),
    "s037": (0.70, 0.38, 0.86, 0.56), "s056": (0.25, 0.14, 0.56, 0.31), "s057": (0.50, 0.30, 0.72, 0.95),
    "s058": (0.35, 0.40, 0.70, 0.90), "s059": (0.28, 0.40, 0.56, 0.95), "s060": (0.30, 0.20, 0.72, 0.98),
}

def beat_grid(src):
    """Beat times of the score (seconds of score time): spectral-flux onsets, tempo by autocorrelation, phase by grid fit."""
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

def bezier(p1x, p1y, p2x, p2y):
    """CSS cubic-bezier easing."""
    def f(x):
        if x <= 0: return 0.0
        if x >= 1: return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(28):
            u = (lo + hi) / 2
            if 3 * (1 - u) ** 2 * u * p1x + 3 * (1 - u) * u * u * p2x + u ** 3 < x: lo = u
            else: hi = u
        u = (lo + hi) / 2
        return 3 * (1 - u) ** 2 * u * p1y + 3 * (1 - u) * u * u * p2y + u ** 3
    return f
EASE_TITLE = bezier(.16, 1, .3, 1)   # brand: title lines rise
EASE_SKY = bezier(.22, 1, .36, 1)    # brand: the sky settles

def typo(s):
    return s.replace("'", "\u2019")

def tlen(font, s, tr):
    s = typo(s); return font.getlength(s) + tr * max(0, len(s) - 1)

def draw_tracked(d, x, yb, s, font, fill, tr):
    """Text on a baseline with tracking (brand headlines: -4%)."""
    s = typo(s)
    for i, ch in enumerate(s):
        d.text((x, yb), ch, font=font, fill=fill, anchor="ls")
        x += font.getlength(s[: i + 1]) - font.getlength(s[:i]) + tr
    return x

def clip(layer, box):
    m = Image.new("L", layer.size, 0); ImageDraw.Draw(m).rectangle(box, fill=255)
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), m)); return layer

RO_X, RO_VB, RO_S = 120, H - 112, 116   # readout: left edge, value baseline, value size

def readout_tag(label):
    fl = F("Ronzino-Medium.otf", 34); y0 = RO_VB - RO_S * 0.73 - 30 - 52
    return fl, (RO_X, y0, RO_X + fl.getlength(label) + 30, y0 + 52)

def draw_readout(img, label, value, kind, t, dur):
    """Data readout lower left: a Yellow tag with the label, then a big white value that rises and counts up."""
    d = ImageDraw.Draw(img); fl, (tx0, ty0, tx1, ty1) = readout_tag(label)
    out = 1.0 - ease_io((t - (dur - 0.15)) / 0.15) if dur > 0.8 else 1.0; a = int(255 * out)
    pt = EASE_TITLE((t - 0.02) / 0.32)
    if pt > 0:
        d.rectangle([tx0, ty0, tx0 + (tx1 - tx0) * pt, ty1], fill=YELLOW + (a,))
        n = int(round(len(label) * min(1, max(0, (t - 0.1) / 0.3))))
        if n: d.text((tx0 + 15, (ty0 + ty1) / 2 + 1), label[:n], font=fl, fill=NAVY + (a,), anchor="lm")
    pv = (t - 0.12) / 0.6
    if pv > 0:
        fv = F("Inter-800.ttf", RO_S); tr = -0.04 * RO_S
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        e = EASE_TITLE(pv / 0.9)
        draw_tracked(ld, RO_X - 4, RO_VB + (1 - e) * RO_S, ticker_value(value, kind, pv), fv, WHITE + (a,), tr)
        img.alpha_composite(clip(lay, [0, RO_VB - RO_S, W, RO_VB + 0.3 * RO_S]))

def draw_lock(img, box, t, dur, label=""):
    """Yellow corner brackets close in on the subject, then a Yellow leader joins it to the readout tag."""
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    e = ease((t - 0.02) / 0.32); out = 1.0 - ease_io((t - (dur - 0.18)) / 0.18) if dur > 0.8 else 1.0
    if e <= 0: return
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; grow = 1 + 0.35 * (1 - e)
    ax0, ay0, ax1, ay1 = cx + (x0 - cx) * grow, cy + (y0 - cy) * grow, cx + (x1 - cx) * grow, cy + (y1 - cy) * grow
    arm = max(24, min(52, 0.18 * min(x1 - x0, y1 - y0))); c = YELLOW + (int(255 * min(1, e * 1.5) * out),); w = 5
    for (px, py, sx, sy) in ((ax0, ay0, 1, 1), (ax1, ay0, -1, 1), (ax0, ay1, 1, -1), (ax1, ay1, -1, -1)):
        d.line([(px, py), (px + sx * arm, py)], fill=c, width=w); d.line([(px, py), (px, py + sy * arm)], fill=c, width=w)
    pl = ease((t - 0.3) / 0.3)
    if pl > 0:
        _, (tx0, ty0, tx1, ty1) = readout_tag(label); sx, sy = tx1, ty0
        ex, ey = x0, y1
        if ey > sy - 20: ex, ey = x1, y1
        d.line([(sx, sy), (sx + (ex - sx) * pl, sy + (ey - sy) * pl)], fill=YELLOW + (int(220 * out),), width=2)
        if pl >= 1: d.ellipse([ex - 6, ey - 6, ex + 6, ey + 6], fill=YELLOW + (int(255 * out),))

def draw_subtitle(img, text, t, dur):
    """What if line on a painting: Navy words on stacked Yellow strips, lower left, rising in."""
    S = 60; f = F("Inter-800.ttf", S); tr = -0.03 * S; rows, cur = [], ""
    for w in text.split():
        trial = (cur + " " + w).strip()
        if cur and tlen(f, trial, tr) > 1150: rows.append(cur); cur = w
        else: cur = trial
    rows.append(cur)
    cap = 0.73 * S; top_pad, bot_pad = 20, 0.26 * S + 6; lh = cap + top_pad + bot_pad
    for j, r in enumerate(rows):
        yb = H - 110 - bot_pad - (len(rows) - 1 - j) * lh
        e = EASE_TITLE((t - 0.2 - 0.1 * j) / 0.6)
        if e <= 0: continue
        rect = [120, yb - cap - top_pad, 120 + (tlen(f, r, tr) + 44) * e, yb + bot_pad]
        ImageDraw.Draw(img).rectangle(rect, fill=YELLOW + (255,))
        e2 = EASE_TITLE((t - 0.32 - 0.1 * j) / 0.55)
        if e2 > 0:
            lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
            draw_tracked(ImageDraw.Draw(lay), 142, yb + (1 - e2) * S, r, f, NAVY + (255,), tr)
            img.alpha_composite(clip(lay, rect))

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

# ---- statement cards in the brand colours ----
GROUNDS = {  # text, colour block, text in the block, stars
    "gradient": dict(text=NAVY, block=BLUE, btext=WHITE, stars="navy"),
    "blue": dict(text=WHITE, block=YELLOW, btext=NAVY, stars="yellow"),
    "yellow": dict(text=NAVY, block=BLUE, btext=WHITE, stars="blue"),
}
CARD_GROUND = {"s001": "gradient", "s002": "gradient", "s055": "yellow", "s067": "blue", "s068": "gradient", "s069": "yellow"}
SKY_STOPS = [(-0.6872, (0, 94, 230)), (0.1754, (209, 226, 245)), (0.5361, (250, 248, 242)), (0.7818, (250, 241, 210)), (1.6714, (253, 199, 30))]
TEXT_X, TEXT_MAXW, TEXT_TOP, TEXT_BOTTOM = 150, W - 300, 390, 965
_SKY, _STARS = {}, {}

def sky(k=1.0):
    """The brand sky gradient; k is its height (2.6 = 260%)."""
    key = round(k, 3)
    if key not in _SKY:
        v = 0.5 + (np.arange(H) / H - 0.5) / k
        pos = [p for p, _ in SKY_STOPS]; cols = np.array([c for _, c in SKY_STOPS], float)
        rgb = np.stack([np.interp(v, pos, cols[:, j]) for j in range(3)], 1)
        _SKY[key] = Image.fromarray(np.repeat(rgb[:, None, :], W, 1).astype(np.uint8), "RGB").convert("RGBA")
    return _SKY[key].copy()

def star_sprites(colour):
    """The three stars of the logo as separate sprites, with their centres in the logo's 136 x 46 viewBox."""
    if colour not in _STARS:
        big = Image.open(os.path.join(HERE, "brand", f"stars-{colour}-big.png")).convert("RGBA"); k = big.width / 136; out = []
        for u0, u1 in ((0, 35), (50, 86), (101, 136)):
            c = big.crop((int(u0 * k), 0, int(u1 * k), big.height)); bb = c.getbbox()
            out.append((c.crop(bb), (u0 * k + (bb[0] + bb[2]) / 2) / k, ((bb[1] + bb[3]) / 2) / k, k))
        _STARS[colour] = out
    return _STARS[colour]

def draw_stars(img, colour, t, intro=False, static=False):
    """Three stars top right, the right one crossing the frame edge. Intro: they fly in on curves, growing and turning from -120 deg."""
    scale, ax, ay = 5.0, W - 250, 232
    for i, (spr0, cx, cy, k0) in enumerate(star_sprites(colour)):
        rx, ry = ax + (cx - 68) * scale, ay + (cy - 23) * scale
        if static: e = 1.0
        elif intro: e = EASE_SKY((t - 0.1 - 0.1 * i) / 1.5)
        else: e = EASE_TITLE((t - 0.04 * i) / 0.6)
        if e <= 0: continue
        if intro and not static:
            sx, sy, qx, qy = rx - 1000 + 220 * i, ry + 760, rx - 520 + 200 * i, ry - 260
            x = (1 - e) ** 2 * sx + 2 * (1 - e) * e * qx + e * e * rx; y = (1 - e) ** 2 * sy + 2 * (1 - e) * e * qy + e * e * ry
            rot, kk, a = -120 * (1 - e), 0.35 + 0.65 * e, min(1.0, e * 2.5)
        else:
            x, y, rot, kk, a = rx + 160 * (1 - e), ry, -30 * (1 - e), 1.2 - 0.2 * e, min(1.0, e * 2)
        f = scale * kk / k0
        spr = spr0.resize((max(1, int(spr0.width * f)), max(1, int(spr0.height * f))), Image.LANCZOS)
        if abs(rot) > 0.05: spr = spr.rotate(rot, resample=Image.BICUBIC, expand=True)
        if a < 1: spr.putalpha(spr.getchannel("A").point(lambda v, a=a: int(v * a)))
        img.paste(spr, (int(x - spr.width / 2), int(y - spr.height / 2)), spr)

def poster_layout(s, size_words=None):
    """Rows, size and baselines for a card: the largest Inter ExtraBold that fits in 3 rows under the stars.
    size_words: the words that will roll through the block (so a gap card and its roll card share one size)."""
    k = s.get("kind"); left, right = (s.get("left") or "").strip(), (s.get("right") or "").strip()
    seq = None; gap = False
    if k == "roll":
        seq = (s.get("words") or []) + ([s["land"]] if s.get("land") else [])
        fixed = [left.split(), ["{BLOCK}"] + right.split()]
    elif left.endswith("for") and right == "to win.":
        gap = True; fixed = [left.split(), ["{BLOCK}"] + right.split()]
    else:
        fixed = None
    sizing = size_words or seq or ["Europe"]

    def fit(mode):
        for S in range(236, 96, -4):
            f = F("Inter-800.ttf", S); tr = -0.04 * S; sp = f.getlength(" ") + 0.02 * S; pad = 0.16 * S
            blockw = max(tlen(f, w, tr) for w in sizing) + 2 * pad if fixed else 0
            if fixed: rows = fixed
            elif mode == "split": rows = [left.split(), right.split()]
            else:
                rows, cur = [], []
                for w in (left + " " + right).split():
                    if cur and tlen(f, " ".join(cur + [w]), tr) > TEXT_MAXW: rows.append(cur); cur = [w]
                    else: cur = cur + [w]
                rows.append(cur)
            widest = max(sum((blockw if w == "{BLOCK}" else tlen(f, w, tr)) + (sp if j else 0) for j, w in enumerate(r)) for r in rows)
            lh, cap = 0.98 * S, 0.73 * S; height = (len(rows) - 1) * lh + cap + (0.24 * S if fixed else 0)
            if len(rows) <= 3 and widest <= TEXT_MAXW and height <= TEXT_BOTTOM - TEXT_TOP:
                return dict(S=S, font=f, tr=tr, sp=sp, pad=pad, cap=cap, rows=rows, lh=lh, height=height)
        return None
    L = fit("fixed" if fixed else "greedy")
    if not fixed and left and right and len(L["rows"]) > 1:
        Ls = fit("split")  # a line that needs breaking breaks on the meaning (left / right) unless that costs over 30% of the size
        if Ls and Ls["S"] >= 0.7 * L["S"]: L = Ls
    top = TEXT_TOP + (TEXT_BOTTOM - TEXT_TOP - L["height"]) / 2
    L.update(seq=seq, gap=gap, baselines=[top + L["cap"] + j * L["lh"] for j in range(len(L["rows"]))],
             gapw=tlen(L["font"], "Europe", L["tr"]) + 2 * L["pad"])
    return L

def poster_card(L, ground, t, dur, static=False, intro=False):
    """A statement card: flat Blue, flat Yellow or the sky; rows rise from under their own line; the rolling word
    slides through a colour block like a slot."""
    G = GROUNDS[ground]
    img = sky(2.6 - 1.6 * EASE_SKY(t / 1.8) if (intro and not static) else 1.0) if ground == "gradient" else \
        Image.new("RGBA", (W, H), (BLUE if ground == "blue" else YELLOW) + (255,))
    draw_stars(img, G["stars"], t, intro=intro, static=static)
    f, S, tr, sp, pad, cap = L["font"], L["S"], L["tr"], L["sp"], L["pad"], L["cap"]
    cur = prev = None; er = 1.0; bw = L["gapw"]
    if L["seq"]:
        seq = L["seq"]; n = len(seq); span = dur * 0.62
        idx = min(n - 1, int(t / span * n)); tc = t - idx * span / n
        er = EASE_TITLE(tc / 0.26); cur = seq[idx]; prev = seq[idx - 1] if idx else None
        w_cur = tlen(f, cur, tr) + 2 * pad
        w_prev = tlen(f, prev, tr) + 2 * pad if prev else (L["gapw"] if static else w_cur)
        bw = w_prev + (w_cur - w_prev) * er
    for j, (row, yb) in enumerate(zip(L["rows"], L["baselines"])):
        e = 1.0 if static else EASE_TITLE((t - 0.06 - 0.1 * j - (0.5 if intro else 0)) / 0.75)
        if e <= 0.002: continue
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); x = TEXT_X
        for k, w in enumerate(row):
            if k: x += sp
            if w == "{BLOCK}":
                box = [x, yb - cap - 0.17 * S, x + bw, yb + 0.26 * S]
                d.rectangle(box, fill=G["block"] + (255,))
                if cur:
                    blk = Image.new("RGBA", (W, H), (0, 0, 0, 0)); bd = ImageDraw.Draw(blk); hh = box[3] - box[1]
                    draw_tracked(bd, x + pad, yb + (1 - er) * hh, cur, f, G["btext"] + (255,), tr)
                    if prev and er < 1: draw_tracked(bd, x + pad, yb - er * hh, prev, f, G["btext"] + (255,), tr)
                    lay.alpha_composite(clip(blk, box))
                x += bw
            else:
                x = draw_tracked(d, x, yb, w, f, G["text"] + (255,), tr)
        if e < 1:
            dy = int((1 - e) * S * 1.3); moved = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            moved.paste(lay.crop((0, 0, W, H - dy)), (0, dy)); lay = clip(moved, [0, yb - cap - 0.2 * S, W, yb + 0.3 * S])
        img.alpha_composite(lay)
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

def base_segment(s, media, out, nframes, old, ramp_in=0.0, ramp_out=0.0):
    dur = nframes / FPS
    vid = media_path(media, s.get("videoId") or "") if s.get("videoId") else None
    img = media_path(media, s.get("imageId") or "") if s.get("imageId") else None
    # push-in plus a short punch at the cut
    z = f"(1+0.035*on/{nframes})"
    zp = f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}"
    grade = "eq=contrast=1.05:saturation=0.96" + (",eq=saturation=0.85,noise=alls=12:allf=t" if old else "") + ",vignette=PI/5"
    if vid:
        grade = "eq=contrast=1.04:saturation=1.0:gamma=1.04" + (",eq=saturation=0.85,noise=alls=12:allf=t" if old else "") + ",vignette=PI/8"  # footage: keep it bright, light vignette
        # no digital zoom on video: the camera move is real (fake zooms read as cheap)
        d = nframes / FPS; a = ramp_in or 0.0; b = ramp_out or 0.0; k = RAMP
        s1 = a * k; mid = max(0.0, d - a - b)
        remap = f"if(lt(T,{s1:.4f}),T/{k},if(lt(T,{s1 + mid:.4f}),{a:.4f}+(T-{s1:.4f}),{d - b:.4f}+(T-{s1 + mid:.4f})/{k}))"
        speed = float(s.get("speed") or 1.0)
        pre = f"setpts=PTS-STARTPTS,setpts=PTS/{speed}," if speed != 1.0 else "setpts=PTS-STARTPTS,"
        cmd = [FF, "-y", "-loglevel", "error", "-ss", str(float(s.get("vfrom") or 0)), "-i", vid, "-frames:v", str(nframes), "-an",
               "-vf", f"{pre}setpts='({remap})/TB',fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},{grade}"]
    elif img:
        cmd = [FF, "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-i", img, "-frames:v", str(nframes), "-an",
               "-vf", f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase:flags=lanczos,crop={W*2}:{H*2},{zp},{grade}"]
    else:
        cmd = [FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x000F2E:s={W}x{H}:r={FPS}", "-frames:v", str(nframes)]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), out]
    run(cmd)

def whip(seg, out, nframes, whip_in, whip_out):
    """Whip pan across a cut: the last frames of a shot slide and smear sideways, the first frames of the next arrive the same way."""
    dec = subprocess.Popen([FF, "-loglevel", "error", "-i", seg, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen([FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    n = WHIP_FRAMES; size = W * H * 3
    for f in range(nframes):
        buf = dec.stdout.read(size)
        if len(buf) < size: break
        k = 0.0
        if whip_out and f >= nframes - n: k = (f - (nframes - n) + 1) / n          # 0 -> 1 toward the cut
        if whip_in and f < n: k = max(k, (n - f) / n)                              # 1 -> 0 after the cut
        if k > 0:
            img = np.frombuffer(buf, dtype=np.uint8).reshape(H, W, 3).astype(np.float32)
            shift = int((0.28 * W) * k * k) * (-1 if (whip_out and f >= nframes - n) else 1)
            img = np.roll(img, shift, axis=1)
            L = max(3, int(260 * k))  # horizontal box blur, the smear of a fast pan
            c = np.cumsum(np.pad(img, ((0, 0), (L, L), (0, 0)), mode="edge"), axis=1)
            img = (c[:, 2 * L:2 * L + W] - c[:, :W]) / (2 * L)
            buf = np.clip(img, 0, 255).astype(np.uint8).tobytes()
        enc.stdin.write(buf)
    enc.stdin.close(); enc.wait(); dec.stdout.close(); dec.wait()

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

def plan(shots, beats_film, period):
    """Cut times snapped to the beat. Returns per shot (start_frame, nframes, whip_in, whip_out, ramp_in, ramp_out)."""
    out, t_prev = [], 0.0
    half = [b for b in beats_film] + [b + period / 2 for b in beats_film]; half.sort()
    for i, (n, sid, s) in enumerate(shots):
        dur = float(s.get("dur") or 1); want = t_prev + dur
        grid = half if dur < 0.5 else beats_film
        cands = [b for b in grid if b >= t_prev + min(0.3, dur * 0.6)]
        end = min(cands, key=lambda b: abs(b - want)) if cands else want
        f0, f1 = int(round(t_prev * FPS)), int(round(end * FPS))
        out.append([f0, max(1, f1 - f0), False, False, 0.0, 0.0]); t_prev = end
    # whip pans between consecutive moving shots of the opening act (and into the high-speed train)
    for i in range(len(shots) - 1):
        a, b = shots[i][2], shots[i + 1][2]
        if a.get("videoId") and b.get("videoId") and (a.get("act") == b.get("act") == "a2" or b.get("whipIn") or a.get("whipOut")):
            out[i][3] = True; out[i + 1][2] = True
            out[i][5] = 0.27; out[i + 1][4] = 0.2
    return out

def main():
    state, media, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    only = None
    if "--only" in sys.argv: only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    docs = json.load(open(state))["docs"]
    shots = sorted(((v["data"].get("n", 0), k[6:], v["data"]) for k, v in docs.items() if k.startswith("shots/") and not v["data"].get("deleted")))
    settings = docs.get("film/settings", {}).get("data", {})
    music = settings.get("musicChosen"); mstart = float(settings.get("musicStart", MUSIC_START))
    mp = media_path(media, music) if music else None
    beats, period = beat_grid(mp) if mp else ([], 0.5)
    beats_film = [b - mstart for b in beats if b - mstart > 0.2]
    P = plan(shots, beats_film, period)
    cache = os.path.join(HERE, "cache"); os.makedirs(cache, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="ewfilm-", dir=os.path.join(HERE, "tmp")) if os.path.isdir(os.path.join(HERE, "tmp")) else tempfile.mkdtemp(prefix="ewfilm-")
    parts, timing = [], []
    for i, (n, sid, s) in enumerate(shots):
        f0, nf, w_in, w_out, r_in, r_out = P[i]
        pk = shots[i - 1][2] if i else None
        timing.append({"sid": sid, "start": round(f0 / FPS, 3), "dur": round(nf / FPS, 3)})
        if only and sid not in only: continue
        key = hashlib.sha1(json.dumps([CODE_VERSION, s, nf, w_in, w_out, r_in, r_out, READOUT.get(sid), BOX.get(sid), i == 0,
                                       pk and pk.get("kind"), pk and pk.get("left")], sort_keys=True, default=str).encode()).hexdigest()[:16]
        seg = os.path.join(cache, f"{sid}_{key}.mp4")
        if not os.path.exists(seg):
            render_shot(i, sid, s, shots, nf, w_in, w_out, r_in, r_out, pk, media, seg, tmp)
        parts.append(seg)
        print(f"{sid:6s} {nf/FPS:5.2f}s  at {f0/FPS:6.2f}{'  whip-in' if w_in else ''}{'  whip-out' if w_out else ''}", flush=True)
    total = sum(p[1] for p in P) / FPS
    json.dump({"musicStart": mstart, "period": period, "timing": timing}, open(os.path.splitext(outp)[0] + ".timing.json", "w"))
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    silent = os.path.join(tmp, "film_silent.mp4")
    run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    if mp and not only:
        run([FF, "-y", "-loglevel", "error", "-i", silent, "-i", mp, "-filter_complex",
             f"[1:a]atrim={mstart:.3f}:{mstart + total:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.6,afade=t=out:st={max(0, total - 2.5):.3f}:d=2.5,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", outp])
    else:
        shutil.copyfile(silent, outp)
    print("DONE", outp, f"{total:.1f}s", flush=True)
    shutil.rmtree(tmp, ignore_errors=True)

def render_shot(i, sid, s, shots, nf, w_in, w_out, r_in, r_out, pk, media, seg, tmp):
    kind = s.get("kind")
    if kind in ("split", "roll"):
        static = kind == "roll" and pk and pk.get("kind") == "split" and pk.get("left") == s.get("left")  # same words as the card before: only the block moves
        nxt = shots[i + 1][2] if i + 1 < len(shots) else {}
        size_words = None
        if nxt.get("kind") == "roll" and nxt.get("left") == s.get("left"):
            size_words = (nxt.get("words") or []) + ([nxt["land"]] if nxt.get("land") else [])
        L = poster_layout(s, size_words); ground = s.get("ground") or CARD_GROUND.get(sid, "blue")
        frames_to_video(lambda f, L=L, g=ground, dur=nf / FPS, st=static, it=(i == 0): poster_card(L, g, f / FPS, dur, static=st, intro=it), nf, seg, tmp)
        return
    if kind == "end":
        frames_to_video(lambda f, dur=nf / FPS: end_frame(f / FPS, dur), nf, seg, tmp); return
    old = bool(s.get("grain"))
    base = os.path.join(tmp, f"b_{sid}.mp4"); base_segment(s, media, base, nf, old, r_in if w_in else 0.0, r_out if w_out else 0.0)
    if w_in or w_out:
        wb = os.path.join(tmp, f"w_{sid}.mp4"); whip(base, wb, nf, w_in, w_out); base = wb
    ro = (s["rlabel"], s["rvalue"], s.get("rkind") or "word") if s.get("rvalue") else (None if "rvalue" in s else READOUT.get(sid))
    sub = s.get("vo")[0] if kind == "paint" and s.get("vo") else None
    box = (tuple(s["rbox"]) if s.get("rbox") else BOX.get(sid)) if ro else None
    title = s.get("kind") == "place" and not any(x[2].get("kind") == "place" for x in shots[:i])
    if ro or sub or title:
        def fr(f, ro=ro, sub=sub, box=box, title=title, dur=nf / FPS):
            t = f / FPS; im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            if ro:
                sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
                sd.rectangle([0, H - 420, 980, H], fill=(0, 6, 20, 120)); sh = sh.filter(ImageFilter.GaussianBlur(120))
                im.alpha_composite(sh)
                if box: draw_lock(im, box, t, dur, ro[0])
                draw_readout(im, *ro, t, dur)
            if title: opening_title(im, t, dur)
            if sub: draw_subtitle(im, sub, t, dur)
            return im
        overlay(base, fr, nf, seg, tmp)
    else:
        shutil.copyfile(base, seg)

if __name__ == "__main__":
    main()
