# Film renderer

Renders the whole film from the live cut: `curl -s https://europawin-film-hewawtf.vercel.app/api/state > state.json`, then
`FFMPEG=/path/to/ffmpeg python3 -I tools/render/render.py state.json media film/out.mp4` (Python 3 with Pillow, ffmpeg 6).

Text grammar, after the Caladh (YC F26) launch film and the Andrenam mission film: almost no text on footage. Key shots get a
data readout lower left (`rlabel`, `rvalue`, `rkind`: year, num or word) and a target lock on the subject (`rbox`, frame fractions).
Statement cards (the opening, "We still do", the ask) in the brand colours only (Raphaël, 2026-12-12): flat Blue, flat Yellow or the sky gradient, giant Inter ExtraBold at -4%, the rolling word in a colour block, the three stars top right crossing the frame edge. Readout tags, target locks and What if strips are Yellow. Never text on dark navy. Ground per card: `CARD_GROUND` in render.py or a shot field `ground` (blue, yellow, gradient). Ends on the brand gradient with the logo.

- v7 (2026-12-12): Raphaël's v6 notes (`plan7.py`, `picks7.json`, `notes7.json`). `film5.py` now starts the score earlier when the cut is longer than the music left after `musicStart5` (prints NOTE), and pads the music so a short score can no longer deadlock the mix. The score is 118 s: a longer film needs a longer or extended score.
- v8 (2026-12-12): economic and cultural events from two other sessions (Linux; AlphaFold, Spotify, IKEA, Real Madrid, the euro; Erasmus; Amsterdam 2001), integrated with `plan8.py` / `picks8.json`. `film5.py` extends the 118 s score by repeating 64.2 s to 98.4 s once (`score_loop.py` finds such points), so it lasts 152 s and keeps the 10 s start.
