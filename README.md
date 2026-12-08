# EuropaWin film editor

Public, temporary editor for the EuropaWin manifesto film "Built together". Read `agents.md` for the data model, the API and the working loop.

- `index.html` is built from `tools/editor-template.html` with `python3 -I tools/build.py`.
- `api/` holds the state API (Vercel Functions + a private Vercel Blob file).
- `media/` holds the clips and stills, named by id. Credits live on each shot.
