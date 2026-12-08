// POST /api/upload?name=photo.jpg with the raw image as body (4 MB max). Returns {id} usable as imageId.
import { put } from "@vercel/blob";
import { cors } from "./_store.js";

export default async function handler(req, res) {
  cors(res);
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ error: "POST only" });
  const type = String(req.headers["content-type"] || "");
  if (!/^(image|video)\//.test(type)) return res.status(415).json({ error: "images or videos only" });
  const name = String(req.query.name || "upload").replace(/[^A-Za-z0-9._-]/g, "_").slice(-80) || "upload";
  const chunks = [];
  let size = 0;
  for await (const c of req) { size += c.length; if (size > 4400000) return res.status(413).json({ error: "4 MB max" }); chunks.push(c); }
  const r = await put("uploads/" + name, Buffer.concat(chunks), { access: "private", addRandomSuffix: true, contentType: type });
  res.status(200).json({ id: "/api/media?p=" + encodeURIComponent(r.pathname) });
}
