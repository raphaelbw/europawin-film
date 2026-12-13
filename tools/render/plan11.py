"""v11 cut (Raphaël, 2026-12-13: the NeXT screen made faithful, 4 greys at 1120x832). Built on v10 (Raphaël, 2026-12-13 evening: Airbus parts moving on the Toulouse and Hamburg lines; the first web page on the real NeXT at CERN; "Every AI chip on Earth exists thanks to ASML, in Veldhoven."; Spotify animated from his image; Mistral and Revolut added; POÄNG chair and Bernabéu aerial out; a real ISS view of Europe). Built on v9 ( no "still" anywhere; "We invented the web." without "then gave it away"; "the Tatras" becomes "the Alps"; the Fyren cartoon is out, a closer framing of the 1907 MPs photo instead; the Treaties of Rome, 1957, replace the Madrid street under "We've done the impossible together before."). Built on v8: v7 plus the economic and cultural events Raphaël asked the other two sessions for (Linux, AlphaFold, Spotify, IKEA, Real Madrid, the euro; Erasmus and Amsterdam 2001 with voice).
Usage: python3 -I plan9.py <live.json> <vo script.json> <picks6.json> <picks7.json> <picks8.json> <picks9.json> <picks10.json> <out writes.json>
picks6.json: key -> {"type": "video"|"image", "media", "poster"?, "vfrom"?, "credit", "sourceUrl", "pic", "label"?}. A key missing from picks keeps the shot's current media."""
import json, sys
live, vo, picks = json.load(open(sys.argv[1]))["docs"], {x["id"]: x for x in json.load(open(sys.argv[2]))}, {**json.load(open(sys.argv[3])), **json.load(open(sys.argv[4])), **json.load(open(sys.argv[5])), **json.load(open(sys.argv[6])), **json.load(open(sys.argv[7]))}
NOW = "2026-12-13T22:30:00Z"
def V(i, at=0.25):
    x = vo.get(i)
    if x is None: return None
    return {"media": x["media"], "at": at, "text": x["text"], "sub": x.get("sub", x["text"]), "lang": "en"}

# (sid, n, style, dur, voice, extra). extra: pick (key in picks6), src (copy media from another shot), new (like=<sid>), label, cropY, push, speed
CUT = [
    # Our land
    ("s003", 30, "full", 3.2, [V("v01", 1.0)], {}),                                   # Lake Bled
    ("s006", 60, "full", 2.0, [V("v02", 0.2)], {"pick": "coast"}),
    ("s007", 70, "full", 2.2, [], {}),
    ("s008", 80, "full", 2.0, [], {}),
    ("s012", 90, "full", 1.8, [], {}),
    ("s010", 100, "full", 1.8, [], {}),
    ("s013", 102, "full", 1.8, [], {}),
    ("s032", 105, "framed", 2.6, [V("v03", 0.3)], {"label": "Warsaw, 1945"}),
    ("s011", 110, "full", 2.6, [V("v04", 0.3)], {"pick": "warsaw"}),
    # What we did: what Europe gave the world (Raphaël, v6 notes)
    ("s016", 165, "full", 2.4, [V("vD", 0.4)], {"pick": "democracy", "new": "s017"}),      # Acropolis, Athens
    ("s017", 170, "framed", 3.6, [V("v05", 0.25)], {"label": "Helsinki, 1907"}),
    ("s017c", 171, "framed", 3.1, [], {"pick": "fi_close", "new": "s017", "label": ""}),   # closer on the women MPs (the Fyren cartoon was "very weird", Raphaël)
    ("s022", 230, "framed", 1.7, [V("vB", 0.2)], {"pick": "budapest1", "new": "s025"}),
    ("s023", 231, "framed", 1.6, [], {"pick": "budapest2", "new": "s025"}),
    ("s025", 250, "framed", 2.1, [V("v07", 0.2)], {"label": "Berlin, December 1989"}),
    # Erasmus and Amsterdam 2001 (a2d9e3); no 1987 footage exists, so Erasmus follows Berlin and the archive dates stay in order
    ("s026e", 252, "framed", 1.8, [V("vE", 0.2)], {"pick": "s026e", "new": "s025", "needVo": True}),   # Louvain-la-Neuve, 1990
    ("s026f", 253, "framed", 2.6, [], {"pick": "s026f", "new": "s025"}),                                  # Coleraine, 1994
    ("s026a", 260, "full", 2.0, [V("vA", 0.2)], {"pick": "s026a", "new": "s025", "needVo": True}),      # grooms under thrown rice (not Amsterdam: no label)
    ("s026b", 261, "full", 2.0, [], {"pick": "s026b", "new": "s025", "push": True, "cropY": 0.0}),       # Amsterdam Pride canal parade
    ("s028", 280, "framed", 1.0, [V("vU", 0.15)], {"pick": "ukraine1"}),
    ("s028b", 281, "framed", 1.0, [], {"pick": "ukraine2", "new": "s028"}),
    ("s028f", 282, "framed", 1.3, [], {"pick": "flamingo1", "new": "s028"}),
    ("s028g", 283, "framed", 0.9, [], {"pick": "flamingo2", "new": "s028", "label": ""}),
    ("s028c", 284, "framed", 1.1, [], {"pick": "ukraine3", "new": "s028", "vfrom": 0.5}),
    ("s028d", 285, "framed", 0.9, [], {"pick": "ukraine3", "new": "s028", "vfrom": 4.3, "label": ""}),
    ("s028e", 286, "framed", 1.3, [], {"pick": "bridge_after", "new": "s028", "label": ""}),
    ("s031", 310, "framed", 4.4, [V("v09", 0.2)], {"label": "Paris, 1900s"}),
    ("s035", 350, "framed", 2.2, [V("v10", 0.2)], {"pick": "concorde"}),
    ("s035b", 355, "full", 1.5, [V("v10b", 0.2)], {"pick": "airbus_wing", "push": False}),   # Toulouse: a wing glides across the A320 line
    ("s035c", 356, "full", 1.4, [], {"pick": "airbus_fuselage", "new": "s035b", "push": False}),   # Hamburg: fuselage barrels in the rig
    ("s037", 370, "framed", 2.2, [V("v11", 0.2)], {"pick": "next_web", "label": "CERN, Geneva, 1990"}),   # the first web server, first page on its screen
    ("s037b", 372, "framed", 1.9, [], {"pick": "s037b", "new": "s037", "label": "Linux, Helsinki, 1991"}),   # bfb95d
    ("s039", 390, "full", 1.6, [V("v12", 0.15)], {"speed": 1.7}),
    ("s039b", 391, "full", 1.1, [], {}),
    ("s040", 395, "full", 2.0, [], {}),
    ("s034", 405, "full", 1.4, [], {}),
    ("s034b", 406, "full", 1.3, [], {"pick": "launch1", "new": "s034"}),
    ("s034c", 407, "full", 1.4, [], {"pick": "launch2", "new": "s034"}),
    ("s042", 420, "framed", 2.0, [V("v13", 0.2)], {"label": "La Ciotat, 1897"}),
    ("s042b", 421, "full", 0.9, [V("v14", 0.1)], {"cropY": 0.15}),
    ("s042d", 423, "full", 0.6, [], {}),
    ("s042f", 425, "full", 0.9, [], {"pick": "restaurant"}),
    ("s048", 480, "framed", 0.55, [], {"label": ""}),
    ("s048b", 481, "framed", 0.55, [], {"label": ""}),
    ("s048c", 482, "framed", 0.55, [], {"label": ""}),
    ("s048d", 483, "framed", 0.55, [], {"label": ""}),
    ("s048e", 484, "framed", 0.6, [], {"label": ""}),
    ("s049", 490, "full", 1.6, [], {}),
    # Today ("We still do" is gone: defensive, Raphaël)
    ("s056", 560, "full", 4.9, [V("v16", 0.2)], {"actTitle": "Today"}),
    ("s057", 570, "full", 1.8, [V("v17", 0.2)], {"actTitle": "Today"}),
    ("s057b", 575, "full", 2.4, [], {"pick": "vaxline", "new": "s057", "actTitle": "Today"}),
    # Made in Europe, no voice (Raphaël's picks via bfb95d)
    ("s058a", 576, "full", 0.9, [], {"pick": "s058a", "new": "s057", "actTitle": "Today"}),   # DeepMind logo
    ("s058b", 577, "full", 1.3, [], {"pick": "s058b", "new": "s057", "actTitle": "Today"}),   # AlphaFold
    ("s058i", 578, "full", 1.0, [], {"pick": "mistral", "new": "s057", "actTitle": "Today", "push": True}),   # Mistral AI, Paris
    ("s058c", 579, "full", 1.1, [], {"pick": "spotify_anim", "new": "s057", "actTitle": "Today", "push": False}),   # Spotify, animated from Raphaël's image
    ("s058j", 580, "full", 1.0, [], {"pick": "revolut", "new": "s057", "actTitle": "Today", "push": True}),   # Revolut
    ("s058d", 581, "full", 0.9, [], {"pick": "s058d", "new": "s057", "actTitle": "Today"}),   # IKEA flags
    ("s058g", 582, "full", 0.9, [], {"pick": "s058g", "new": "s057", "actTitle": "Today", "push": True}),   # REAL MADRID seats
    ("s058h", 583, "full", 1.1, [], {"pick": "s058h", "new": "s057", "actTitle": "Today"}),   # 50 euro note
    # Transition into What if (Raphaël's line)
    ("s060b", 605, "full", 5.6, [V("vT", 0.4)], {"pick": "space2", "new": "s061"}),
    # What if
    ("s061", 610, "full", 2.9, [V("v20", 0.3)], {"push": True, "cropY": 0.5}),
    ("s062", 620, "full", 5.4, [V("v21", 0.3)], {"push": True, "cropY": 0.35}),
    ("s063", 630, "full", 4.4, [V("v22", 0.3)], {"push": True, "cropY": 0.45}),
    # The ask
    ("s064", 640, "framed", 1.5, [V("v23", 0.3)], {"pick": "rome_wide", "label": "Rome, 1957"}),   # the founding fathers sign the Treaties of Rome
    ("s064b", 641, "framed", 1.4, [], {"pick": "rome_pen", "new": "s064", "label": ""}),
    ("s065", 650, "full", 2.6, [V("v24", 0.3)], {}),
    ("s066", 660, "full", 3.0, [V("v25", 0.4)], {}),
    ("s070", 700, "end", 4.6, [], {}),
]
keep = {c[0] for c in CUT}
writes, missing = [], []
CUT = [(a, b, c, d, [l for l in e if l], f) for a, b, c, d, e, f in CUT if not f.get("needVo") or all(e)]
keep = {c[0] for c in CUT}
for sid, n, style, dur, lines, extra in CUT:
    path = "shots/" + sid; cur = live.get(path, {}).get("data")
    d = {"n": n, "style": style, "dur": dur, "vo5": lines, "deleted": False, "status": "review", "updatedAt": NOW,
         "claudeNote": "v11: " + ("framed archive screen" if style == "framed" else "end card" if style == "end" else "full frame") + (", voice: " + " / ".join(l["sub"] for l in lines) if lines else ", no voice")}
    for k in ("push", "cropY", "label", "speed", "actTitle"):
        if k in extra: d[k] = extra[k]
    if "pick" in extra:
        pk = picks.get(extra["pick"])
        if pk is None:
            missing.append(extra["pick"])
            if not cur or extra.get("new"): continue   # a new shot without media stays out
        else:
            if pk["type"] == "video":
                d.update({"videoId": pk["media"], "imageId": pk.get("poster") or (cur or {}).get("imageId"), "vfrom": pk.get("vfrom", 0)})
            else:
                d.update({"imageId": pk["media"], "videoId": {"__delete__": True}, "vfrom": {"__delete__": True}})
            d.update({"credit": pk.get("credit", ""), "sourceUrl": pk.get("sourceUrl", ""), "pic": pk.get("pic", ""), "source": pk.get("source", "footage")})
            if pk.get("label") and "label" not in extra: d["label"] = pk["label"]
            if pk.get("where"): d["where"] = pk["where"]
    if "vfrom" in extra: d["vfrom"] = extra["vfrom"]
    if cur is None:
        base = live["shots/" + extra["new"]]["data"]
        doc = {k: base.get(k) for k in ("act", "actN", "actTitle", "band", "strand", "kind") if base.get(k) is not None}
        doc.update({"createdAt": NOW, "tags": []}); doc.update({k: v for k, v in d.items() if not (isinstance(v, dict) and v.get("__delete__"))})
        writes.append({"op": "set", "path": path, "data": doc})
    else:
        if cur.get("kind") in ("split", "roll") and style != "end": d["kind"] = "place"
        writes.append({"op": "update", "path": path, "data": d, "if_version": live[path]["v"]})
for path, doc in live.items():
    if path.startswith("shots/") and path[6:] not in keep and not doc["data"].get("deleted"):
        writes.append({"op": "update", "path": path, "data": {"deleted": True, "updatedAt": NOW, "claudeNote": "v8: out of the cut"}, "if_version": doc["v"]})
json.dump({"writes": writes}, open(sys.argv[8], "w"), ensure_ascii=False, indent=1)
print(len(writes), "writes;", round(sum(c[3] for c in CUT), 1), "s planned; picks missing:", sorted(set(missing)))
