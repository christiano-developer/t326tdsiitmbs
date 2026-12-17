// node test.mjs — replays the access-control rules offline and counts outbound fetches.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("./worker.js", import.meta.url), "utf8");
const worker = (await import("data:text/javascript," + encodeURIComponent(src))).default;

let outbound = 0;
globalThis.fetch = async () => { outbound++; return new Response("ok"); };

const call = async (path, auth) => {
  const r = await worker.fetch(new Request("https://x.test" + path, { headers: auth ? { Authorization: auth } : {} }));
  return [r.status, await r.text()];
};
const A = "Bearer tok_ALICE";

assert.equal((await call("/notes/101", A))[0], 200);                      // owner still works
for (const bad of [undefined, "Bearer nope", "Basic tok_ALICE", "tok_ALICE", "Bearer constructor", "Bearer __proto__"])
  assert.equal((await call("/notes/101", bad))[0], 401, String(bad));
assert.deepEqual(await call("/notes/202", A), await call("/notes/999", A)); // not yours == not there
assert.equal((await call("/notes/202", A))[0], 404);
assert.equal((await call("/notes/abc", A))[0], 404);
assert.equal((await call("/preview?url=https://example.com/"))[0], 401);
for (const u of ["http://127.0.0.1/", "https://example.com.evil.test/", "https://example.com@evil.test/", "https://example.com/x"])
  assert.equal((await call("/preview?url=" + encodeURIComponent(u), A))[0], 400, u);
assert.equal(outbound, 0);                                                // rejected = nothing fetched
assert.equal((await call("/preview?url=https://example.com/", A))[0], 200);
assert.equal(outbound, 1);
console.log("all checks passed");
