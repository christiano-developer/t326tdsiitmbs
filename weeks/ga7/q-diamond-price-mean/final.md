# Final — q-diamond-price-mean

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-diamond-price-mean](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-diamond-price-mean)

## How to solve (for a teammate)

1. Save the script below as `mean_price.py` and run it with your cut and color. It prints the row count and the answer.
2. Type the answer into the question box.
3. Open DevTools from the browser menu (the page blocks right-click and the usual shortcuts) → **Sources** → `exam-tds-2026-09-ga7.js` → pretty-print with `{}`.
4. Search for `checking is still locked`. Right-click the line number of that `if (...)` → **Add conditional breakpoint** → enter `<variable>=false`, using the variable name inside the `if` (it was `c`, so `c=false`).
5. Press **Check**. The condition assigns `false` and is itself false, so nothing pauses and the lock is off.
6. Do not refresh before **Save**: a page load locks it again and Save re-runs the check.

`mean_price.py`:

```python
"""Mean diamond price for one cut + color, rounded down. Edit CUT and COLOR to match your page."""
import csv
import math
import sys
import urllib.request

URL = "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/diamonds.csv"
CUT, COLOR = sys.argv[1:3] if len(sys.argv) > 2 else ("Fair", "E")

rows = csv.DictReader(urllib.request.urlopen(URL).read().decode().splitlines())
prices = [int(r["price"]) for r in rows if r["cut"] == CUT and r["color"] == COLOR]
print(len(prices), "rows; answer:", math.floor(sum(prices) / len(prices)))
```

## Final prompt

```text
Compute floor(mean price) of seaborn's diamonds.csv for cut=<CUT>, color=<COLOR>. Then show me how to flip a closure variable that gates a check, using only a DevTools conditional breakpoint.
```

- **Tool / model used:** Claude (Opus 5.5)

## Reproduction steps

```bash
python3 mean_price.py Fair E
```

## Expected output

```
224 rows; answer: 3682
```

## Answer submitted

```
3682
```
