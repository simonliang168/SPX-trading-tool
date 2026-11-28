import { getIdentity } from "./cursor/identity.js";

const chunks = [];
for await (const chunk of process.stdin) {
  chunks.push(chunk);
}
let headers = {};
try {
  headers = JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
} catch {
  headers = {};
}
const identity = await getIdentity(headers);
const out = { verified: Boolean(identity.verified) };
if (identity.verified) {
  out.sub = identity.sub;
  if (identity.stage) out.stage = identity.stage;
} else {
  out.reason = identity.reason;
}
process.stdout.write(JSON.stringify(out));
