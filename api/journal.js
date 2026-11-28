import { getIdentity } from "../cursor/identity.js";
import { spawn } from "node:child_process";

const MAX_BODY = 4096;
const WINDOW_MS = 60_000;
const MAX_HITS = 30;
const hits = new Map();

function json(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "private, no-store",
    },
  });
}

function allow(owner) {
  const now = Date.now();
  const recent = (hits.get(owner) || []).filter((t) => now - t < WINDOW_MS);
  if (recent.length >= MAX_HITS) {
    hits.set(owner, recent);
    return false;
  }
  recent.push(now);
  hits.set(owner, recent);
  return true;
}

function pythonJson(args, input) {
  return new Promise((resolve, reject) => {
    const child = spawn("python3", ["-m", "iching_risk", ...args], {
      stdio: ["pipe", "pipe", "pipe"],
    });
    const out = [];
    const err = [];
    child.stdout.on("data", (c) => out.push(c));
    child.stderr.on("data", (c) => err.push(c));
    child.on("error", reject);
    child.on("close", (code) => {
      const text = Buffer.concat(out).toString("utf8");
      if (code !== 0) {
        reject(new Error(Buffer.concat(err).toString("utf8").trim() || `exit ${code}`));
        return;
      }
      try {
        resolve(JSON.parse(text || "{}"));
      } catch (exc) {
        reject(exc);
      }
    });
    if (input) child.stdin.write(input);
    child.stdin.end();
  });
}

async function viewer(request) {
  const identity = await getIdentity(request);
  if (!identity.verified || !identity.sub) {
    return { ok: false, reason: identity.reason || "missing_header" };
  }
  return { ok: true, sub: identity.sub, stage: identity.stage || "dev" };
}

export async function GET(request) {
  const who = await viewer(request);
  if (!who.ok) return json({ error: "需要登入", reason: who.reason }, 401);
  const data = await pythonJson(
    ["journal-get"],
    JSON.stringify({ owner: who.sub, stage: who.stage }),
  );
  return json(data);
}

export async function PUT(request) {
  const who = await viewer(request);
  if (!who.ok) return json({ error: "需要登入", reason: who.reason }, 401);
  if (!allow(who.sub)) return json({ error: "請求過於頻繁" }, 429);
  const length = Number(request.headers.get("content-length") || 0);
  if (length > MAX_BODY) return json({ error: "內容太大" }, 413);
  const body = await request.json().catch(() => ({}));
  const payload = JSON.stringify({
    owner: who.sub,
    stage: who.stage,
    date: body.date,
    action: body.action,
    pnl: body.pnl,
  });
  if (Buffer.byteLength(payload, "utf8") > MAX_BODY) return json({ error: "內容太大" }, 413);
  try {
    const data = await pythonJson(["journal-put"], payload);
    return json(data);
  } catch (exc) {
    return json({ error: String(exc.message || exc) }, 400);
  }
}
