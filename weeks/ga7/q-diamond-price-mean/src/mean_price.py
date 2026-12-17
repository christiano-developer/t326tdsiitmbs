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
