import { spawn } from "node:child_process";

export async function GET() {
  const text = await new Promise((resolve, reject) => {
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
  return new Response(text, {
    status: 200,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}
