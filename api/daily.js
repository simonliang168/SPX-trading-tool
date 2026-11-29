import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { allow } from "./ratelimit.js";

const DAILY_GLOBAL_LIMIT = 60;
const CACHE_MS = 30_000;
let cached = { at: 0, text: "" };

const PAYLOAD_PATHS = [
  join(dirname(fileURLToPath(import.meta.url)), "..", "iching_risk", "daily_payload.json"),
  join(process.cwd(), "iching_risk", "daily_payload.json"),
];

function json(body, status) {
  const headers = {
    "content-type": "application/json; charset=utf-8",
  };
  if (status === 429) headers["retry-after"] = "60";
  return new Response(JSON.stringify(body), { status, headers });
}

async function readPayload() {
  let lastErr;
  for (const path of PAYLOAD_PATHS) {
    try {
      return await readFile(path, "utf8");
    } catch (err) {
      lastErr = err;
    }
  }
  throw lastErr || new Error("missing daily payload");
}

export async function GET() {
  try {
    if (!allow("daily:global", DAILY_GLOBAL_LIMIT)) {
      return json({ error: "請求過於頻繁" }, 429);
    }
    const now = Date.now();
    if (cached.text && now - cached.at < CACHE_MS) {
      return new Response(cached.text, {
        status: 200,
        headers: { "content-type": "application/json; charset=utf-8" },
      });
    }
    const text = await readPayload();
    cached = { at: now, text };
    return new Response(text, {
      status: 200,
      headers: { "content-type": "application/json; charset=utf-8" },
    });
  } catch {
    return json({ error: "市場數據暫時無法取得" }, 503);
  }
}
