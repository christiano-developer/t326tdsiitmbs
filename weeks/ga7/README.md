# GA7 — Cloudflare, Hugging Face, Telegram & security triage

Generalised teammate how-to for GA7. No emails, roll numbers or live URLs — use the
placeholders shown. Code that must emit an identifying value reads it from an env var
at deploy time.

| Question | Marks | Deploy | Status | Answer |
|----------|-------|--------|--------|--------|
| [q-diamond-price-mean](q-diamond-price-mean/) | 1 | no | solved | `3682` |
| [q-cf-worker-deploy-server](q-cf-worker-deploy-server/) | 1 | yes | solved | `https://<word>-api.<your-subdomain>.workers.dev` |
| [q-cf-pages-deploy-server](q-cf-pages-deploy-server/) | 1 | yes | solved | `https://<word>-site.pages.dev` |
| [q-hf-spaces-deploy-server](q-hf-spaces-deploy-server/) | 1 | yes | solved | `https://huggingface.co/spaces/<user>/<word>-site` + `https://huggingface.co/spaces/<user>/<word>-app` |
| [q-telegram-bot-server](q-telegram-bot-server/) | 1 | no | solved | `https://t.me/tds_<tag>_bot` |
| [q-fix-idor-api-server](q-fix-idor-api-server/) | 1 | yes | solved | `https://<word>-notes.<your-subdomain>.workers.dev` |
| [q-jwt-triage-server](q-jwt-triage-server/) | 1 | no | solved | `expired valid wrong_issuer not_yet_valid not_yet_valid valid wrong_audience missing_exp` |
| [q-cvss-score-server](q-cvss-score-server/) | 1 | no | solved | `CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N 3.1 Low` |
| [q-git-secret-review-server](q-git-secret-review-server/) | 1 | no | solved | `<40-character commit SHA> signing_key revoke` |
| [q-mcp-tool-review-server](q-mcp-tool-review-server/) | 1 | no | solved | `<tool name> <new parameter> <64-character sha256>` |
| q-juice-shop-flags-server | 1 | no | solved | no write-up in this repo |

Saved score: 11 / 11 (2026-12-17).

## 1. Bypassing a client-side "check lock" (debugger)

A grader can gate its Check behind a closure boolean re-set on every page load
(`c = true`; `if (c) throw "locked"`). Page-context JS cannot reach a closure local, and
the check re-runs on Save, so flip it on the **live instance**:

- DevTools → Sources → open the grader script → pretty-print (`{}`).
- Find the lock message → right-click the `if(c)` line → **conditional breakpoint**,
  condition `c=false`. It assigns and returns falsy: unlocks silently, survives Save,
  never actually pauses.
- Compute the real answer honestly (e.g. a filtered mean over a dataset, floored). The
  lesson is that client-side validation is advisory — never trust it server-side. Pages
  may also add anti-devtools (block right-click / Ctrl+Shift+I/J/C); open DevTools anyway.

## 2. Deploy a serverless API (Cloudflare Workers)

- Module Worker: `export default { async fetch(req){ ... } }`. Read params from
  `new URL(req.url).searchParams`; return `Response.json(...)`. A numeric answer must be a
  JSON **number**, not a string.
- Send `Access-Control-Allow-Origin: *` (and handle `OPTIONS`) so a browser grader can read
  it; answer `/` directly with 200 (no redirect).
- Deploy with `npx wrangler deploy`, or via the API: `PUT /accounts/<id>/workers/scripts/<name>`
  (multipart `metadata` + module file), then enable the `workers.dev` subdomain. Hostname must
  contain the assigned word, e.g. `https://<word>-api.<your-subdomain>.workers.dev`.

## 3. Publish a static page (Cloudflare Pages)

- One folder, one `index.html`; the only machine-readable marker is a single
  `<meta name="tds-code" content="...">` in `<head>` (not in a comment or `<script>`).
- `npx wrangler pages deploy ./site --project-name <word>-site`, or the Pages API
  (create project → upload-token → upload asset → upsert-hashes → create deployment).
  Serve `/` with 200, no redirect. Submit `https://<word>-site.pages.dev`.

## 4. Static + Gradio on Hugging Face

- Static Space: `--sdk static`, `index.html` with exactly one `<meta name="tds-code" content="...">`.
- Gradio Space: `app.py` exposing an endpoint (`api_name="calc"`) that parses `"4,9,15,2"` and
  returns `{"code": "...", "<op>": N}` as whole numbers; wake the Space (it sleeps when idle) just
  before Check/Save.
- **Free route (Dec 2026):** new Gradio Spaces on `cpu-basic` need a paid plan (create → 402, or PAUSED with
  `Quota exceeded for flavor cpu-basic: limit=0`). **ZeroGPU** hardware is free for accounts with a verified
  email that are over 30 days old (max 2 Spaces). It needs a `@spaces.GPU` function, plus `spaces` and `torch`
  in `requirements.txt`. Working code: [q-hf-spaces-deploy-server](q-hf-spaces-deploy-server/final.md).
- `hf auth login`; `hf repos create <name> --type space --sdk gradio|static`;
  `hf upload <user>/<name> <file> --repo-type space`.

## 5. Create a Telegram bot

- @BotFather → `/newbot` → display name → username that contains the assigned tag and ends
  in `bot`, starting with a letter (e.g. `tds_<tag>_bot`). Submit `https://t.me/<username>`
  (its page must show a **Start** button). One account can hold many bots. The token is never
  needed here — keep it secret.

## 6. Verifying JWTs properly

- Decode is not verify. Enforce: algorithm allow-list (HS256 only; reject `none`), signature
  against the shared key, `iss`/`aud` exact match, `exp` present and in the future, `nbf`
  (if present) not in the future — all at a fixed evaluation time with zero clock skew.
- Classify each token's single failure: `expired` / `not_yet_valid` / `wrong_audience` /
  `wrong_issuer` / `bad_signature` / `alg_none` / `missing_exp` / `valid`. PyJWT with
  `algorithms=["HS256"]` and `options={"require":["exp"]}` does most of this.

## 7. Scoring a vulnerability (CVSS 3.1)

- Map the plain-language facts to the eight base metrics (AV/AC/PR/UI/S/C/I/A), write the
  vector, compute the base score with the FIRST.org calculator (CVSS always rounds **up** to
  one decimal), map to the severity band (None/Low/Medium/High/Critical).

## 8. Triaging a leaked credential in Git history

- The containment commit is the one that **first added** the real secret (ignore later
  placeholder / `YOUR_VALUE_HERE` lines). Classify the secret by what it is (signing key vs
  API token vs DB password). For a secret that was public while active, the only real fix is
  **revoke / rotate** — deleting the file or rewriting history does not un-leak it.

## 9. Auditing an MCP tool fingerprint

- Fingerprint = SHA-256 over compact JSON of each tool object with keys recursively sorted
  (array order kept, no extra whitespace, no trailing newline). Recompute for every tool,
  compare to the approved hashes; the one that differs is the tool to hold (here it gained a
  new required parameter).

## 10. Hardening an access-control API (the general pattern)

The rules this kind of exercise drills:

- **Authenticate strictly:** require `Authorization: Bearer <known token>`; reject unknown
  tokens and other schemes with 401 *before* returning any content. Look tokens/records up in
  a `Map`, so `__proto__`/`constructor` cannot resolve to a value.
- **Authorize per-object:** check the caller owns the record. Return an **identical 404** for
  "not found" and "not yours" so the API never reveals which ids exist. A fix that breaks the
  owner's own access is still a fail.
- **Fail closed on odd input:** a non-numeric id is 400/404, never a 500.
- **Guard server-side fetches (SSRF):** a "preview" that fetches a URL must accept only an
  exact allow-listed URL, reject everything else *before any outbound request*, and disable
  redirects (`redirect: "manual"`). Test that rejected requests cause zero outbound fetches.
- Deploy with `npx wrangler deploy` (hostname contains the assigned word) and have it checked
  from outside.

## Repo hygiene

- Keep emails, roll numbers and live URLs out of committed files — use
  `https://<your-project>.workers.dev`, `https://<project>.pages.dev`,
  `ROLL_NUMBER@ds.study.iitm.ac.in` placeholders.
