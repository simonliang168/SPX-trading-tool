import { spawn } from "node:child_process";
import { allow, clientKey } from "./ratelimit.js";

const DAILY_IP_LIMIT = 20;
const DAILY_GLOBAL_LIMIT = 60;
const CACHE_MS = 30_000;
let cached = { at: 0, text: "" };

function json(body, status) {
  const headers = {
    "content-type": "application/json; charset=utf-8",
  };
  if (status === 429) headers["retry-after"] = "60";
  return new Response(JSON.stringify(body), { status, headers });
}

async function spawnDaily() {
  return new Promise((resolve, reject) => {
    const child = spawn("python3", ["-m", "iching_risk", "daily-json"], { stdio: ["ignore", "pipe", "pipe"] });
    const out = [];
    const err = [];
    child.stdout.on("data", (c) => out.push(c));
    child.stderr.on("data", (c) => err.push(c));
    child.on("error", reject);
    child.on("close", (code) => {
      if (code !== 0) {
        reject(new Error(Buffer.concat(err).toString("utf8") || `exit ${code}`));
        return;
      }
      resolve(Buffer.concat(out).toString("utf8"));
    });
  });
}

export async function GET(request) {
  const ip = clientKey(request);
  if (!allow("daily:global", DAILY_GLOBAL_LIMIT) || !allow(`daily:${ip}`, DAILY_IP_LIMIT)) {
    return json({ error: "請求過於頻繁" }, 429);
  }
  const now = Date.now();
  if (cached.text && now - cached.at < CACHE_MS) {
    return new Response(cached.text, {
      status: 200,
      headers: { "content-type": "application/json; charset=utf-8" },
    });
  }
  const text = await spawnDaily();
  cached = { at: now, text };
  return new Response(text, {
    status: 200,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}
