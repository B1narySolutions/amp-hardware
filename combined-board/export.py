#!/usr/bin/env python3
"""Checks the board and writes JLCPCB's order files to fab/: Gerbers and drill files (zip), BOM and placement (CPL)."""
import csv
import json
import math
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAB = os.path.join(HERE, "fab")
CLI = os.environ.get("KICAD_CLI", "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")
SCH, PCB = "combined-board.kicad_sch", "combined-board.kicad_pcb"
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"


def cli(*args):
    subprocess.run([CLI, *args], cwd=HERE, check=True, stdout=subprocess.DEVNULL)


def findings(report):
    with open(report, encoding="utf-8") as f:
        d = json.load(f)
    groups = [s["violations"] for s in d.get("sheets", [])]
    groups += [d.get(k, []) for k in ("violations", "unconnected_items", "schematic_parity")]
    return [v["description"] for g in groups for v in g]


def check():
    erc, drc = (os.path.join(FAB, n) for n in ("erc.json", "drc.json"))
    cli("sch", "erc", "--severity-all", "--format", "json", "-o", erc, SCH)
    cli("pcb", "drc", "--severity-all", "--schematic-parity", "--format", "json", "-o", drc, PCB)
    bad = findings(erc) + findings(drc)
    if bad:
        sys.exit("\n".join(bad))


def gerbers():
    out = os.path.join(FAB, "gerbers")
    cli("pcb", "export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "-o", out + "/", PCB)
    cli("pcb", "export", "drill", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", "-o", out + "/", PCB)
    with zipfile.ZipFile(os.path.join(FAB, "combined-board-gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(os.listdir(out)):
            z.write(os.path.join(out, n), n)


def bom():
    out = os.path.join(FAB, "combined-board-bom.csv")
    cli("sch", "export", "bom", "--fields", "Value,Reference,Footprint,LCSC,MPN,Manufacturer,${QUANTITY}",
        "--labels", "Comment,Designator,Footprint,JLCPCB Part #,MPN,Manufacturer,Quantity",
        "--group-by", "Value,Footprint,LCSC", "--ref-range-delimiter", "", "--exclude-dnp", "-o", out, SCH)
    with open(out, newline="", encoding="utf-8") as f:
        return {r: row["JLCPCB Part #"] for row in csv.DictReader(f) for r in row["Designator"].split(",")}


def cpl(parts):
    """JLC's own footprints have other origins and zero angles than KiCad's; jlc-offsets.csv holds the differences."""
    with open(os.path.join(HERE, "jlc-offsets.csv"), newline="", encoding="utf-8") as f:
        offsets = {r["LCSC"]: tuple(float(r[k]) for k in ("Rotation", "X", "Y")) for r in csv.DictReader(f)}
    raw = os.path.join(FAB, "kicad-pos.csv")
    cli("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "-o", raw, PCB)
    placed = set()
    with open(raw, newline="", encoding="utf-8") as f, \
            open(os.path.join(FAB, "combined-board-cpl.csv"), "w", newline="", encoding="utf-8") as g:
        w = csv.writer(g)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in csv.DictReader(f):
            if r["Ref"] not in parts:
                continue
            turn, dx, dy = offsets.get(parts[r["Ref"]], (0, 0, 0))
            a = float(r["Rot"])
            t = math.radians(a)
            x = float(r["PosX"]) + dx * math.cos(t) + dy * math.sin(t)
            y = float(r["PosY"]) + dx * math.sin(t) - dy * math.cos(t)
            w.writerow([r["Ref"], f"{x:.3f}mm", f"{y:.3f}mm", r["Side"].capitalize(), f"{(a + turn) % 360:g}"])
            placed.add(r["Ref"])
    return placed


shutil.rmtree(FAB, ignore_errors=True)
os.makedirs(FAB)
check()
gerbers()
parts = bom()
placed = cpl(parts)
bad = [f"{r}: no LCSC number" for r in sorted(parts) if not parts[r]]
bad += [f"{r}: in the BOM but not placed" for r in sorted(set(parts) - placed)]
if bad:
    sys.exit("\n".join(bad))
print(f"Checks clean. fab/ has the Gerbers, BOM and CPL for {len(placed)} parts.")
