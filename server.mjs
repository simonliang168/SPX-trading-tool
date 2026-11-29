import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { GET as dailyGet } from "./api/daily.js";
import { GET as journalGet, PUT as journalPut } from "./api/journal.js";

const WEB = fileURLToPath(new URL("./web/", import.meta.url));
const HOST = process.env.HOST || "127.0.0.1";
const PORT = Number(process.env.PORT || 8000);
const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
};

async function toWebRequest(req) {
  const url = `http://${req.headers.host || `${HOST}:${PORT}`}${req.url}`;
  const headers = new Headers();
  for (const [key, value] of Object.entries(req.headers)) {
    if (value == null) continue;
    headers.set(key, Array.isArray(value) ? value.join(", ") : String(value));
  }
  const method = req.method || "GET";
  if (method === "GET" || method === "HEAD") {
    return new Request(url, { method, headers });
  }
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  const body = Buffer.concat(chunks);
  return new Request(url, { method, headers, body });
}

async function sendWeb(webRes, res) {
  const headers = Object.fromEntries(webRes.headers.entries());
  res.writeHead(webRes.status, headers);
  res.end(Buffer.from(await webRes.arrayBuffer()));
}

function notFound(res) {
  res.writeHead(404, { "content-type": "text/plain; charset=utf-8" });
  res.end("Not found");
}

const server = createServer(async (req, res) => {
  try {
    const path = (req.url || "/").split("?")[0];
    if (path === "/api/daily" && req.method === "GET") {
      await sendWeb(await dailyGet(await toWebRequest(req)), res);
      return;
    }
    if (path === "/api/journal" && req.method === "GET") {
      await sendWeb(await journalGet(await toWebRequest(req)), res);
      return;
    }
    if (path === "/api/journal" && req.method === "PUT") {
      await sendWeb(await journalPut(await toWebRequest(req)), res);
      return;
    }
    const filePath = path === "/" ? "index.html" : path.replace(/^\/+/, "");
    if (filePath.includes("..")) {
      notFound(res);
      return;
    }
    const abs = join(WEB, filePath);
    const body = await readFile(abs);
    res.writeHead(200, { "content-type": TYPES[extname(abs)] || "application/octet-stream" });
    res.end(body);
  } catch (err) {
    if (err && err.code === "ENOENT") {
      notFound(res);
      return;
    }
    res.writeHead(500, { "content-type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ error: "伺服器錯誤" }));
  }
});

server.listen(PORT, HOST, () => {
  process.stdout.write(`易經｜風控  http://${HOST}:${PORT}\n`);
});
