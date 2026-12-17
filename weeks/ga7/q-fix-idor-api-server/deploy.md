# Deploy guide — q-fix-idor-api-server

| Field | Value |
|-------|-------|
| Platform | Cloudflare Workers |
| Public URL | `https://<word>-notes.<your-subdomain>.workers.dev` |
| Required env | none |

1. Deploy with the numbered steps in [final.md](final.md). Code is in `src/`; replace the placeholders first.
2. Test the public URL from a private window before pressing Check.
3. Keep it running until the GA closes: Save re-checks the live URL.

## Teardown (after grading)

```bash
npx wrangler delete --name <word>-notes
```
