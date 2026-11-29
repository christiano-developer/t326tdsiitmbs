# Deployment desk files (GitHub Pages)

The desk only accepts a `https://<you>.github.io/<repo>/` address (a Vercel URL gets `bad_url`).
Levels seen in the ROE, each verified with `mz.lab("<deploy-spot>", "verify", { base })`:

1. `index.html` with `<meta name="tds-maze" content="<code>">` in `<head>`.
2. `maze/data.json` = `{code, orders, revenue, top_item}` computed from the task's `sales.csv`
   (revenue = Σ qty × price; top_item = item with the most revenue). `python3 compute.py sales.csv`.
3. `404.html`: status 404 (GitHub Pages serves it for any missing path), shows the code, links to the home page.
4. `report.json` = `[{region, revenue}]` sorted by revenue, largest first, plus `report.html` with the same table.
5. Changed spec: add `"version": 2, "currency": "INR"` to **maze/data.json** (not report.json; that mix-up cost
   the last level), and everything from 1–4 must still pass.

Each commit takes ~30–60 s to go live. Poll the file (`fetch(url + "?x=" + Date.now(), {cache: "no-store"})`)
before calling verify.
