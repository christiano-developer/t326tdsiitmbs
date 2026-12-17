# q-cf-worker-deploy-server

| Field     | Value |
|-----------|-------|
| Section   | weeks/ga7 |
| Marks     | 1 |
| Status    | solved |
| Deploy?   | yes |
| Started   | |
| Closed    | 2026-12-17 |

## Question

**Deploy an API on Cloudflare Workers (1 mark)** — summarised, with your own values shown as placeholders.

Deploy a Worker whose hostname contains your assigned word. `GET /?nums=4,9,15,2` returns JSON with your code and your assigned operation as a number (here `count_even`). Browser-readable (CORS), no redirect.

## Inputs / given data

Assigned values are seeded per email (`ROLL_NUMBER@ds.study.iitm.ac.in`) and shown on the exam page.

## Final answer

```
https://<word>-api.<your-subdomain>.workers.dev
```

## Files

- [prompts.md](prompts.md) — prompt log
- [approaches.md](approaches.md) — approaches considered, chosen one and why
- [final.md](final.md) — teammate how-to and reproduction steps
- [deploy.md](deploy.md) — commands + guide to deploy
