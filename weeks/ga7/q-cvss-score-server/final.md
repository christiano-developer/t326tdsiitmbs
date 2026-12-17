# Final — q-cvss-score-server

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-cvss-score-server](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-cvss-score-server)

## How to solve (for a teammate)

1. Map each fact on the page to a metric: AV (where from), AC (special conditions), PR (login needed), UI (victim must act), S (reaches another component), and C/I/A (data read / changed / service down).
2. Save the script below as `cvss31.py` and run it with your vector, or use the FIRST.org CVSS 3.1 calculator.
3. Submit `<vector> <score> <severity>` on one line.

`cvss31.py`:

```python
"""CVSS 3.1 base score. Usage: python3 cvss31.py CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N"""
import math
import sys

W = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "CIA": {"H": 0.56, "L": 0.22, "N": 0.0},
}
PR = {"U": {"N": 0.85, "L": 0.62, "H": 0.27}, "C": {"N": 0.85, "L": 0.68, "H": 0.5}}


def roundup(x):  # spec appendix A: round UP to one decimal, without float noise
    n = round(x * 100000)
    return n / 100000 if n % 10000 == 0 else (math.floor(n / 10000) + 1) / 10


def score(vector):
    m = dict(p.split(":") for p in vector.split("/")[1:])
    changed = m["S"] == "C"
    iss = 1 - math.prod(1 - W["CIA"][m[k]] for k in "CIA")
    impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if changed else 6.42 * iss
    exploit = 8.22 * W["AV"][m["AV"]] * W["AC"][m["AC"]] * PR[m["S"]][m["PR"]] * W["UI"][m["UI"]]
    if impact <= 0:
        return 0.0
    return roundup(min((1.08 if changed else 1) * (impact + exploit), 10))


def severity(s):
    return "None" if s == 0 else "Low" if s < 4 else "Medium" if s < 7 else "High" if s < 9 else "Critical"


if __name__ == "__main__":
    s = score(sys.argv[1])
    print(sys.argv[1], s, severity(s))
```

## Final prompt

```text
Map these facts to the eight CVSS 3.1 base metrics, one line of reasoning each, then give the vector, score and severity: <facts>
```

- **Tool / model used:** Claude (Opus 5.5)

## Reproduction steps

```bash
python3 cvss31.py CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N
```

## Expected output

```
CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N 3.1 Low
```

## Answer submitted

```
CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N 3.1 Low
```
