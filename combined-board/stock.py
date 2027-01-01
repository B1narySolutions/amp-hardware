#!/usr/bin/env python3
"""Looks up every line of fab/combined-board-bom.csv in JLCPCB's part list: stock.py BOARDS fails on a short or wrong part."""
import csv
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BOM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fab", "combined-board-bom.csv")
# The search behind jlcpcb.com/parts. It is undocumented, so it can change without notice.
URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList/v2"


def look_up(number):
    body = json.dumps({"currentPage": 1, "pageSize": 5, "keyword": number, "searchSource": "search"}).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        found = json.load(reply)["data"]["componentPageInfo"]["list"] or []
    return next((p for p in found if p["componentCode"] == number), None)


boards = int(sys.argv[1]) if len(sys.argv) > 1 else 5
with open(BOM, newline="", encoding="utf-8") as f:
    lines = list(csv.DictReader(f))
with ThreadPoolExecutor(5) as pool:
    parts = list(pool.map(look_up, [line["JLCPCB Part #"] for line in lines]))

bad, cost, extended = [], 0, 0
for line, part in zip(lines, parts):
    name = f"{line['Designator']}: {line['JLCPCB Part #']} {line['MPN']}"
    need = int(line["Quantity"]) * boards
    if part is None:
        bad.append(f"{name} isn't in JLCPCB's list")
        continue
    if part["componentModelEn"] != line["MPN"]:
        bad.append(f"{name} is {part['componentModelEn']} at JLCPCB")
    if part["stockCount"] < need:
        bad.append(f"{name} has {part['stockCount']} in stock, {boards} boards need {need}")
    cost += int(line["Quantity"]) * part["componentPrices"][0]["productPrice"]
    extended += part["componentLibraryType"] == "expand"
if bad:
    sys.exit("\n".join(bad))
print(f"All {len(lines)} parts are in stock for {boards} boards: ${cost:.2f} of parts a board at single prices, {extended} extended.")
