// GET /api/media?p=uploads/... : serves a file uploaded through /api/upload.
import { get } from "@vercel/blob";

export default async function handler(req, res) {
  const p = String(req.query.p || "");
  if (!/^uploads\/[A-Za-z0-9._-]+$/.test(p)) return res.status(400).end();
  const r = await get(p, { access: "private" });
  if (!r || r.statusCode !== 200) return res.status(404).end();
  res.setHeader("Content-Type", r.blob.contentType || "application/octet-stream");
  res.setHeader("Cache-Control", "public, max-age=86400, immutable");
  res.status(200).send(Buffer.from(await new Response(r.stream).arrayBuffer()));
}
