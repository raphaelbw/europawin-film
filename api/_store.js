// Shared state for the film editor: one private Vercel Blob file, written with ETag checks.
import { get, put } from "@vercel/blob";

export const STATE_PATH = "db/state.json";

export async function readState() {
  const r = await get(STATE_PATH, { access: "private", useCache: false });
  if (!r || r.statusCode !== 200) return { etag: null, docs: {} };
  const text = await new Response(r.stream).text();
  return { etag: r.blob.etag, docs: (JSON.parse(text) || {}).docs || {} };
}

export async function writeState(docs, etag) {
  const body = JSON.stringify({ docs, savedAt: new Date().toISOString() });
  const opts = { access: "private", allowOverwrite: true, contentType: "application/json", cacheControlMaxAge: 60 };
  if (etag) opts.ifMatch = etag;
  return put(STATE_PATH, body, opts);
}

export function cors(res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Headers", "content-type");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
}
