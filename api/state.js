// GET /api/state[?collection=shots][&since=<etag>] : every document with its version.
import { readState, cors } from "./_store.js";

export default async function handler(req, res) {
  cors(res);
  if (req.method === "OPTIONS") return res.status(204).end();
  res.setHeader("Cache-Control", "no-store");
  try {
    const { etag, docs } = await readState();
    if (req.query.since && etag && req.query.since === etag) return res.status(200).json({ etag, unchanged: true });
    const col = req.query.collection ? String(req.query.collection) + "/" : "";
    const out = {};
    for (const [p, d] of Object.entries(docs)) if (!col || p.startsWith(col)) out[p] = d;
    res.status(200).json({ etag, docs: out });
  } catch (e) {
    res.status(500).json({ error: "state unavailable" });
  }
}
