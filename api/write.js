// POST /api/write {"writes":[{"op":"set|update|delete","path":"shots/s001","data":{},"if_version":3}]}
// All writes apply together or not at all. "update" merges fields; {"__delete__":true} removes one.
import { put, BlobPreconditionFailedError } from "@vercel/blob";
import { readState, writeState, cors } from "./_store.js";

const SEG = "[A-Za-z0-9_\\-.~:@+]{1,200}";
const PATH_RE = new RegExp("^" + SEG + "/" + SEG + "$");

function merge(cur, patch) {
  const out = { ...cur };
  for (const [k, v] of Object.entries(patch)) {
    if (v && typeof v === "object" && !Array.isArray(v) && v.__delete__ === true) delete out[k];
    else out[k] = v;
  }
  return out;
}

export default async function handler(req, res) {
  cors(res);
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ error: "POST only" });
  let body = req.body;
  try { if (typeof body === "string") body = JSON.parse(body); } catch (e) { return res.status(400).json({ error: "invalid JSON" }); }
  const writes = body && body.writes;
  if (!Array.isArray(writes) || writes.length < 1 || writes.length > 200) return res.status(400).json({ error: "writes must hold 1 to 200 entries" });
  for (const w of writes) {
    if (!w || !["set", "update", "delete"].includes(w.op) || !PATH_RE.test(String(w.path || ""))) return res.status(400).json({ error: "each write needs op set|update|delete and path collection/id", write: w });
    if (w.op !== "delete" && (!w.data || typeof w.data !== "object" || Array.isArray(w.data))) return res.status(400).json({ error: "data must be an object", path: w.path });
  }
  for (let attempt = 0; attempt < 6; attempt++) {
    const { etag, docs } = await readState();
    const next = { ...docs };
    const conflicts = [];
    const versions = {};
    const at = new Date().toISOString();
    for (const w of writes) {
      const cur = next[w.path];
      if (w.if_version != null && (cur ? cur.v : 0) !== Number(w.if_version)) { conflicts.push({ path: w.path, current: cur ? cur.v : 0 }); continue; }
      if (w.op === "delete") { delete next[w.path]; versions[w.path] = 0; continue; }
      if (w.op === "update" && !cur) { conflicts.push({ path: w.path, current: 0, error: "no such document" }); continue; }
      const data = w.op === "set" ? merge({}, w.data) : merge(cur.data, w.data);
      const v = (cur ? cur.v : 0) + 1;
      next[w.path] = { v, data, at };
      versions[w.path] = v;
    }
    if (conflicts.length) return res.status(409).json({ error: "conflict: re-read and retry", conflicts });
    try {
      await writeState(next, etag);
    } catch (e) {
      if (e instanceof BlobPreconditionFailedError) continue;
      return res.status(500).json({ error: "save failed" });
    }
    try {
      await put("db/history/" + at.replace(/[:.]/g, "-") + ".json", JSON.stringify({ at, writes, docs: next }), { access: "private", contentType: "application/json", ttlDays: 60 });
    } catch (e) { /* history is best effort */ }
    return res.status(200).json({ ok: true, versions });
  }
  res.status(503).json({ error: "busy, retry" });
}
