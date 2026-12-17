# Final — q-cf-pages-deploy-server

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-cf-pages-deploy-server](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-cf-pages-deploy-server)

## How to solve (for a teammate)

1. Make a folder `site` and save the page below as `site/index.html` with your code.
2. Run `npx wrangler login`, then `npx wrangler pages deploy ./site --project-name <word>-site` and accept creating the project.
3. Open `https://<word>-site.pages.dev` and view the source: one `tds-code` tag.
4. Submit that URL (not the per-deployment preview URL).

`index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="tds-code" content="TDSP-XXXXXX">
    <title>My page</title>
  </head>
  <body>
    <h1>Hello from Cloudflare Pages</h1>
  </body>
</html>
```

## Final prompt

```text
Write a minimal index.html with exactly one <meta name="tds-code" content="<CODE>"> in <head>, and the wrangler command to publish it on Cloudflare Pages.
```

- **Tool / model used:** Claude (Opus 5.5)

## Reproduction steps

```bash
npx wrangler pages deploy ./site --project-name <word>-site
```

## Expected output

```
HTTP 200 with the meta tag in the HTML
```

## Answer submitted

```
https://<word>-site.pages.dev
```
