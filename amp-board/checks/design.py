"""The amp board as data: the schematic's netlist, read through kicad-cli, and a solver for its passive network.

Run the checks with KiCad's own Python (make check): only it has pcbnew.
"""
import math
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_DIR = os.path.dirname(HERE)
STEM = os.path.join(BOARD_DIR, "amp-board")
KICAD_CLI = os.environ.get("KICAD_CLI", "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")


def kicad(*args):
    """Runs kicad-cli with an output file and returns that file's text."""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "out")
        r = subprocess.run([KICAD_CLI, *args[:-1], "-o", out, args[-1]], capture_output=True, text=True)
        if not os.path.exists(out):
            raise RuntimeError(f"kicad-cli {' '.join(args)}:\n{r.stdout}{r.stderr}")
        with open(out, encoding="utf-8") as f:
            return f.read()


def quantity(text):
    """'2.2k', '470nF', '0R', '10uH', '1M' as a number, or None."""
    m = re.match(r"([\d.]+)\s*([pnumkM]?)", text)
    return float(m[1] + {"p": "e-12", "n": "e-9", "u": "e-6", "m": "e-3", "": "", "k": "e3", "M": "e6"}[m[2]]) if m else None


class Part:
    def __init__(self, ref, value, footprint, fields, flags, sheet):
        self.ref, self.value, self.footprint, self.fields, self.flags = ref, value, footprint, fields, flags
        self.sheet = sheet
        self.pins = {}      # pad number -> net
        self.names = {}     # pin name -> [nets], several pins may share a name
        self.functions = {} # pad number -> pin name
        self.kind = re.match(r"[A-Z]+", ref)[0]

    fitted = property(lambda self: "dnp" not in self.flags)
    on_board = property(lambda self: "exclude_from_board" not in self.flags)


class Design:
    def __init__(self, xml):
        root = ET.fromstring(xml)
        self.parts = {}
        self.shorts = []    # (net, net) bridged by a fault
        for c in root.findall("components/comp"):
            fields = {f.get("name"): f.text or "" for f in c.findall("fields/field")}
            flags = {p.get("name") for p in c.findall("property") if not p.get("value")}
            self.parts[c.get("ref")] = Part(c.get("ref"), c.findtext("value"), c.findtext("footprint") or "", fields,
                                            flags, c.find("sheetpath").get("names"))
        for net in root.findall("nets/net"):
            name = net.get("name").split("/")[-1]           # '/Power/AMP_SDZ' -> 'AMP_SDZ'
            if name.startswith("unconnected-"):
                name = None
            for node in net.findall("node"):
                part, pad = self.parts[node.get("ref")], node.get("pin")
                part.pins[pad] = name
                func = re.sub(rf"_{re.escape(pad)}$", "", node.get("pinfunction") or pad)
                part.names.setdefault(func, []).append(name)
                part.functions[pad] = func

    @classmethod
    def load(cls):
        return cls(kicad("sch", "export", "netlist", "--format", "kicadxml", STEM + ".kicad_sch"))

    def __getitem__(self, ref):
        return self.parts[ref]

    def val(self, ref):
        return quantity(self.parts[ref].value)

    def net(self, ref, pin):
        """The net on a pad number or pin name; for a name several pins share, they must agree."""
        p = self.parts[ref]
        if pin in p.names:
            nets = set(p.names[pin])
            assert len(nets) == 1, f"{ref} {pin} pins are on different nets: {nets}"
            return nets.pop()
        return p.pins[pin]

    def on(self, net):
        """{(ref, pad)} on a net."""
        return {(p.ref, pad) for p in self.parts.values() for pad, n in p.pins.items() if n == net}

    nets = property(lambda self: {n for p in self.parts.values() for n in p.pins.values() if n})

    def between(self, kind, a, b):
        """Fitted two-pin parts of a kind joining nets a and b."""
        return [p for p in self.parts.values() if p.kind == kind and p.fitted and len(p.pins) == 2
                and set(p.pins.values()) == {a, b}]

    def graph(self, freq=0, loads=(), without=()):
        """{net: [(net, conductance)]} of every fitted R, C, L, bead, fuse and bridged jumper. 0 Ω counts as 1 mΩ."""
        w, edges = 2 * math.pi * freq, [*loads, *((a, b, 1e-3) for a, b in self.shorts)]
        for p in self.parts.values():
            if not p.fitted or len(p.pins) != 2 or p.ref in without:
                continue
            a, b = p.pins.values()
            if p.kind == "R":
                edges.append((a, b, max(quantity(p.value), 1e-3)))
            elif p.kind == "C" and w:
                edges.append((a, b, 1 / (1j * w * quantity(p.value))))
            elif p.kind == "L":
                edges.append((a, b, 1e-3 + 1j * w * quantity(p.value)))
            elif p.kind in ("FB", "F") or "Bridged" in p.footprint:
                edges.append((a, b, 1e-3))
        adj = {}
        for a, b, z in edges:
            if a and b and a != b:
                adj.setdefault(a, []).append((b, 1 / z))
                adj.setdefault(b, []).append((a, 1 / z))
        return adj

    def solve(self, sources, freq=0, loads=(), without=()):
        """Node voltages with ideal sources {net: volts} and GND at 0 V. Nets nothing drives are left out.

        loads: extra (net, net, ohms), e.g. an IC's input. without: parts to leave out."""
        v = nodal(self.graph(freq, loads, without), {"GND": 0.0, **sources})
        return v if freq else {n: x.real for n, x in v.items()}

    def resistance(self, a, b):
        """What an ohmmeter reads between two nets with every IC and diode open; inf if nothing joins them."""
        if a == b:
            return 0.0
        adj = self.graph()
        v = nodal(adj, {a: 1.0, b: 0.0})
        amps = sum(((1 - v[m]) * g).real for m, g in adj.get(a, []))
        return 1 / amps if amps > 1e-12 else math.inf


def nodal(adj, fixed):
    """Solves the conductance graph for the nets that the fixed ones reach."""
    reach, todo = set(fixed), list(fixed)
    while todo:
        for m, _ in adj.get(todo.pop(), []):
            if m not in reach:
                reach.add(m)
                todo.append(m)
    free = sorted(reach - set(fixed))
    ix = {n: i for i, n in enumerate(free)}
    rows = [[0j] * (len(free) + 1) for _ in free]
    for n, row in zip(free, rows):
        for m, g in adj[n]:
            row[ix[n]] += g
            if m in ix:
                row[ix[m]] -= g
            else:
                row[-1] += g * fixed[m]
    return {**fixed, **dict(zip(free, gauss(rows)))}


def gauss(rows):
    n = len(rows)
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(rows[r][c]))
        rows[c], rows[p] = rows[p], rows[c]
        for r in range(c + 1, n):
            f = rows[r][c] / rows[c][c]
            if f:
                rows[r] = [x - f * y for x, y in zip(rows[r], rows[c])]
    x = [0.0] * n
    for r in reversed(range(n)):
        x[r] = (rows[r][n] - sum(rows[r][k] * x[k] for k in range(r + 1, n))) / rows[r][r]
    return [complex(v) for v in x]


D = Design.load()      # the design under test; mutate.py swaps faulty copies in here
