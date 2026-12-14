"""Checks the files the jobsets wrote to fab/, before they go to JLC and DigiKey."""
import csv
import os
import sys

FAB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fab")


def rows(name):
    with open(os.path.join(FAB, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


lcsc = {ref: r["JLCPCB Part #"] for r in rows("assembly/amp-board_bom.csv") for ref in r["Designator"].split(",")}
placed = {r["Designator"] for r in rows("assembly/amp-board_cpl.csv")}
digikey = rows("amp-board-digikey.csv")

bad = [f"{ref}: JLC places it, but it has no LCSC number" for ref in sorted(placed) if not lcsc.get(ref)]
bad += [f"{ref}: has an LCSC number, but isn't placed" for ref in sorted(lcsc) if lcsc[ref] and ref not in placed]
bad += [f"{r['Customer Reference']}: no DigiKey number" for r in digikey if not r["Digi-Key Part Number"]]
bad += [f"{r['Customer Reference']}: over DigiKey's 48 characters" for r in digikey if len(r["Customer Reference"]) > 48]
print("\n".join(bad) or f"Order files: JLC places {len(placed)} parts, {len(digikey)} DigiKey lines")
sys.exit(bool(bad))
