"""Compute deploy-desk JSON from a task CSV: python3 compute.py sales.csv [--by region]"""
import csv, json, sys
rows = list(csv.DictReader(open(sys.argv[1])))
if "--by" in sys.argv:
    key = sys.argv[sys.argv.index("--by") + 1]
    agg = {}
    for r in rows: agg[r[key]] = agg.get(r[key], 0) + int(r["qty"]) * float(r["price"])
    print(json.dumps([{key: k, "revenue": round(v, 2)} for k, v in sorted(agg.items(), key=lambda kv: -kv[1])]))
else:
    by_item = {}
    for r in rows: by_item[r["item"]] = by_item.get(r["item"], 0) + int(r["qty"]) * float(r["price"])
    print(json.dumps({"orders": len({r["order"] for r in rows}), "revenue": round(sum(by_item.values()), 2),
                      "top_item": max(by_item, key=by_item.get)}))
