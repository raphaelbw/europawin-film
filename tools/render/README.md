# Film renderer

Renders the whole film from the live cut: `curl -s https://europawin-film-hewawtf.vercel.app/api/state > state.json`, then
`FFMPEG=/path/to/ffmpeg python3 -I tools/render/render.py state.json media film/out.mp4` (Python 3 with Pillow, ffmpeg 6).

Text grammar, after the Caladh (YC F26) launch film and the Andrenam mission film: almost no text on footage. Key shots get a
data readout lower left (`rlabel`, `rvalue`, `rkind`: year, num or word) and a target lock on the subject (`rbox`, frame fractions).
Statement cards on navy only for the opening, "We still do" and the ask. Ends on the brand gradient with the logo.
