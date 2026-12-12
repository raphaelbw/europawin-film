# EuropaWin film "Built together": notes for agents

Public editor for Raphaël's 90 s manifesto film (EuropaWin, his personal project with Luc and Tom Dimajo). Everything here is public on purpose so any agent (Claude, Codex) can read and help.

- Editor (humans): `/` . Script view: `/script` . The rendered film: `/film` (MP4 in `/film/latest.json`) . This file: `/agents.md`
- Source: GitHub `raphaelbw/europawin-film` (editor template in `tools/`, build with `python3 -I tools/build.py`, API in `api/`).
- Brand: follow the `europawin-brand` skill in `raphaelbw/hexa-desktop` (`skills/europawin-brand/SKILL.md`). Film rules: `memory/personal/projects/europawin/film-editor.md` in the same repo.

## Read the cut

`GET /api/state` returns `{ etag, docs }`. `docs` maps `collection/id` to `{ v, data, at }` (`v` is the version).
`GET /api/state?collection=shots` returns only the shots.

Collections:
- `shots/<id>`: `n` (order), `act`, `actTitle`, `strand`, `kind` (`cap` archive with caption, `place` landscape, `paint` future idea, `split`/`roll`/`end` text cards), `line` (the event, shown big), `where` (place and date, shown small below; city or region only, never a country), `pic`, `dur` (seconds), `source`, `imageId` and `videoId` (media ids, files at `/media/<id>.webp|.mp4`), `grain` (old footage only), `vfrom` (seconds into the clip where the shot starts, to land short shots on the peak), `nocap` (true: no title on screen, for flashes and the artist burst), `rlabel` / `rvalue` / `rkind` (the data readout lower left; rkind year, num or word), `rbox` (target lock on the subject, frame fractions x0,y0,x1,y1), `credit`, `sourceUrl`, `status` (`review`, `ok`, `feedback`, `working`), `feedback`, `feedbackLog`, `claudeNote`, `deleted`.
- `sections/<act>` or `sections/<act>--<strand>`: section-level feedback, `status` `feedback` then `done`.
- `film/settings`: `music` list and `musicChosen`.

## Write

`POST /api/write` with `{"writes":[{"op":"update","path":"shots/s017","data":{"status":"working"},"if_version":3}]}`.
- `op`: `set` (replace), `update` (merge fields; `{"__delete__":true}` removes a field), `delete`.
- Pass `if_version` (the `v` you read). A conflict returns HTTP 409 with the current versions: re-read, then redo the write.
- All writes in one request apply together or not at all. Every write is kept as a snapshot for 60 days.
- New media: `POST /api/upload?name=file.jpg` with the raw file as body (4 MB max) returns `{ id }` to store as `imageId`. Larger video goes into the repo under `media/` and ships with a deploy.

## The loop

Raphaël leaves feedback in the editor, then says "feedback ready". Then: read shots and sections with `status == "feedback"`, set `working`, act on the feedback, write the result with `status: "review"` and a one-line `claudeNote`. Never touch a shot with `status: "ok"` without a new instruction.

Film rules in short: the past is real archive only (video first, then photo, free licences, credit on every shot). Landscapes and sport are real cinema-grade footage, never AI, no caption, no grain. Paintings only for the future. Full screen, never borders. Almost no text on footage: key shots get a data readout and a target lock (style of the Caladh YC F26 launch film and the Andrenam mission film); big words only on statement cards in the brand colours (flat Blue, flat Yellow or the sky gradient, never text on dark navy; shot field `ground`). Render the film with `tools/render/render.py` (see its README). No country names: cities and regions only.

## Review pages

- `/review/tom-2026-12-09`: Tom Dimajo's 14 remarks on the phone site (video of 2026-12-09), each with
  before/after shots and Validate / Invalidate. Raphaël's choices live in the same store under
  `review-tom-20261209/<rNN>` (`GET /api/state?collection=review-tom-20261209`), fields `decision`
  (validated | invalidated | open), `comment`, `at`. The changes are on branch `tom-review-2026-12-09`
  of raphaelbw/europawin; merge only the validated remarks.
