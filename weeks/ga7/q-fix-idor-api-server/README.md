# q-fix-idor-api-server

| Field     | Value |
|-----------|-------|
| Section   | weeks/ga7 |
| Marks     | 1 |
| Status    | solved |
| Deploy?   | yes |
| Started   | |
| Closed    | 2026-12-17 |

## Question

**Fix a leaky notes API (1 mark)** — summarised, with your own values shown as placeholders.

Redeploy a notes API without its holes. Valid Bearer tokens only. Users read only their own notes. `/preview` must not fetch arbitrary URLs. Owners must keep their access. The hostname contains your assigned word.

## Inputs / given data

Assigned values are seeded per email (`ROLL_NUMBER@ds.study.iitm.ac.in`) and shown on the exam page.

## Final answer

```
https://<word>-notes.<your-subdomain>.workers.dev
```

## Files

- [prompts.md](prompts.md) — prompt log
- [approaches.md](approaches.md) — approaches considered, chosen one and why
- [final.md](final.md) — teammate how-to and reproduction steps
- [deploy.md](deploy.md) — commands + guide to deploy
