# Final — q-cf-worker-deploy-server

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-cf-worker-deploy-server](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-cf-worker-deploy-server)

## How to solve (for a teammate)

1. Make a folder and save the code below as `worker.js`. Put in your code, and change the key and filter to your operation.
2. Run `npx wrangler login`, then `npx wrangler deploy worker.js --name <word>-api --compatibility-date 2026-12-01`.
3. Open `https://<word>-api.<your-subdomain>.workers.dev/?nums=4,9,15,2` and check the JSON.
4. Submit the URL without the query string. Keep the Worker up until the deadline.

`worker.js`:

```js
// Count the even numbers in ?nums=. Change the key and the filter to your assigned operation.
const CODE = "TDS-XXXXXX"; // your code from the exam page
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, OPTIONS",
  "Access-Control-Allow-Headers": "*",
};

export default {
  async fetch(request) {
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
    const raw = new URL(request.url).searchParams.get("nums") ?? "";
    const nums = raw.split(",").map((s) => s.trim()).filter(Boolean).map(Number);
    const count_even = nums.filter((n) => Number.isInteger(n) && n % 2 === 0).length;
    return Response.json({ code: CODE, count_even }, { headers: { ...CORS, "Cache-Control": "no-store" } });
  },
};
```

## Final prompt

```text
Write a Cloudflare module Worker: GET /?nums=<comma list> returns {"code":"<CODE>","<op>":<number>}, CORS *, OPTIONS handled, 200 on /, no redirect.
```

- **Tool / model used:** Claude (Opus 5.5)

## Reproduction steps

```bash
npx wrangler deploy worker.js --name <word>-api --compatibility-date 2026-12-01
```

## Expected output

```
{"code":"TDS-XXXXXX","count_even":2}
```

## Answer submitted

```
https://<word>-api.<your-subdomain>.workers.dev
```
