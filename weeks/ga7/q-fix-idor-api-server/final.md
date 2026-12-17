# Final — q-fix-idor-api-server

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-fix-idor-api-server](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-fix-idor-api-server)

## How to solve (for a teammate)

1. Save the Worker below as `worker.js`. Put in the tokens, users, note ids and texts from your exam page.
2. Optional: before editing, save `test.mjs` next to it and run `node test.mjs`. It should print `all checks passed`.
3. Run `npx wrangler login`, then `npx wrangler deploy worker.js --name <word>-notes --compatibility-date 2026-12-01`.
4. Submit `https://<word>-notes.<your-subdomain>.workers.dev`. Check lists every failing rule at once.

`worker.js`:

```js
// Notes API, fixed: strict Bearer auth, ownership check, exact-match preview allowlist.
// Replace tokens, users, ids and texts with the ones on your exam page.
const USERS = new Map([
  ["tok_ALICE", "alice"],
  ["tok_BOB", "bob"],
]);

const NOTES = new Map([
  ["101", { owner: "alice", text: "alice note 1" }],
  ["202", { owner: "bob", text: "bob note 1" }],
]);

const PREVIEW_URL = "https://example.com/";

const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const notFound = () => json({ error: "not found" }, 404);

// Maps (not plain objects) so "constructor" or "__proto__" never resolves to a user or note.
function authenticate(request) {
  const match = /^Bearer (\S+)$/.exec(request.headers.get("Authorization") ?? "");
  return match ? USERS.get(match[1]) : undefined;
}

export default {
  async fetch(request) {
    const user = authenticate(request);
    if (!user) return json({ error: "unauthorised" }, 401);
    if (request.method !== "GET") return json({ error: "method not allowed" }, 405);

    const url = new URL(request.url);

    if (url.pathname.startsWith("/notes/")) {
      const id = url.pathname.slice("/notes/".length);
      const note = NOTES.get(id);
      // Missing and not-yours are deliberately the same response.
      if (!note || note.owner !== user) return notFound();
      return json({ id: Number(id), owner: note.owner, text: note.text });
    }

    if (url.pathname === "/preview") {
      const values = url.searchParams.getAll("url");
      if (values.length !== 1 || values[0] !== PREVIEW_URL) return json({ error: "url not allowed" }, 400);
      try {
        const res = await fetch(PREVIEW_URL, { redirect: "manual" });
        return json({ status: res.status });
      } catch {
        return json({ error: "preview failed" }, 502);
      }
    }

    return notFound();
  },
};
```

`test.mjs`:

```js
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
```

## Final prompt

```text
Rewrite this notes API as a Cloudflare Worker: 401 before anything else without a known Bearer token; identical 404 for missing and not-owned notes; /preview accepts only exactly https://example.com/, rejects the rest before any outbound request, no redirects followed. Look up users and notes in Maps. Add an offline test that counts outbound fetches.
```

- **Tool / model used:** Claude (Opus 5.5)

## Reproduction steps

```bash
node test.mjs
```

## Expected output

```
all checks passed
```

## Answer submitted

```
https://<word>-notes.<your-subdomain>.workers.dev
```
