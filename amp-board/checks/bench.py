"""The multimeter readings in TEST_PLAN.md, worked out from the netlist.

    make readings                          what every step with a pad in backticks should read
    make diagnose READ="1.4=3.3k 2.4=3V"   the single assembly faults that explain the readings you got
    make points NET=AMP_PG                 where to probe a net

Resistances and diode mode are red → black with ICs open; voltages are a pad to GND in that stage's power state.
"""
import copy
import itertools
import math
import os
import re
import sys

import design
from design import quantity

PLAN = os.path.join(design.BOARD_DIR, "TEST_PLAN.md")
OPEN = 5e6          # at or above this a meter shows nothing useful


RAILS = {"VBAT_PROTECTED": 12.0, "+5V_DFR": 5.0, "+5V_RAW": 5.0, "Net-(U1A--)": 2.5}
STATES = {"2": {"VBAT_PROTECTED": 12.0},                                # stage: ideal sources, in volts
          "3B": {**RAILS, "AMP_PG": 0.0, "AMP_MR": 0.0},                # JP105 shunted
          "3C": RAILS}


def steps(text):
    """[(step, red, black, expected)] for every row like | 1.4 | `A1.39` → `GND` | 10 kΩ | or | 2.1 | `TP101` | 12 V |."""
    pad = r"`((?:[A-Z]+\d+)(?:\.\w+)?|GND)`"
    rows = re.findall(rf"^\| (\d[A-D]?\.\d+) \| {pad}(?: → {pad})? \| ([^|]+?) \|", text, re.M)
    return [(step, red, black or "GND", want) for step, red, black, want in rows]


def net_of(d, point):
    """'R101.1', 'TP104' (one pad) or 'GND'."""
    ref, _, pad = point.partition(".")
    return d[ref].pins[pad or "1"] if ref in d.parts else point


def read(d, step, red, black, want):
    """Volts in a powered stage; ohms in stage 1, or 'diode', 'short' or 'open' where the step uses diode mode."""
    a, b = net_of(d, red), net_of(d, black)
    if want.endswith("V"):
        return d.solve(STATES[step.split(".")[0]]).get(a, 0.0)
    if want != "diode":
        return d.resistance(a, b) if a and b else math.inf
    if not a or not b:
        return "open"
    if d.resistance(a, b) < 1:
        return "short"
    hit = any(d.resistance(a, anode) < 1 and d.resistance(cathode, b) < 1 for anode, cathode in junctions(d))
    return "diode" if hit else "open"


def junctions(d):
    """(anode net, cathode net) of the diodes and MOSFET body diodes."""
    for p in d.parts.values():
        if not p.fitted:
            continue
        if p.kind == "D" and "PESD" not in p.value:
            yield p.names["A"][0], p.names["K"][0]
        elif p.kind == "Q":
            drain, source = p.names["D"][0], p.names["S"][0]
            yield (source, drain) if p.value == "2N7002" else (drain, source)


def parse(text, want=""):
    """'7.5 kΩ', '3.3k', '12 V', '< 1 Ω', 'open', 'short', 'diode' as a number or, in diode mode, a word."""
    if text == "diode" or want == "diode":
        return text
    if text in ("open", "short") or text.startswith("<"):
        return math.inf if text == "open" else 0.0
    return quantity(text.replace(" ", ""))


def same(x, y):
    if isinstance(x, str) or isinstance(y, str):
        return x == y
    if min(x, y) >= OPEN:
        return True
    return max(x, y) < math.inf and abs(x - y) <= max(0.08 * max(x, y), 1)


def same_volts(x, y):
    return abs(x - y) <= max(0.03 * max(abs(x), abs(y)), 0.05)


def agree(x, y, want):
    return (same_volts if want.endswith("V") else same)(x, y)


def faults(d):
    """(description, faulty copy) for each single assembly fault a meter could find."""
    def faulty(change):
        f = copy.deepcopy(d)
        change(f)
        return f

    def unfit(ref):
        return lambda f: f[ref].flags.add("dnp")

    def value(ref, v):
        return lambda f: setattr(f[ref], "value", v)

    def bridge(a, b):
        return lambda f: f.shorts.append((a, b))

    def reverse(ref):
        return lambda f: f[ref].names.update(A=f[ref].names["K"], K=f[ref].names["A"])

    def swap(one, two):
        return lambda f: (value(one, d[two].value)(f), value(two, d[one].value)(f))

    def cut(ref, pad):
        return lambda f: f[ref].pins.update({pad: None})

    resistors = [p for p in d.parts.values() if p.kind == "R" and p.fitted and quantity(p.value)]
    for p in d.parts.values():
        if not p.fitted or not p.on_board or p.kind == "TP":
            continue
        ends = list(p.pins.values())
        real_diode = p.kind == "D" and "PESD" not in p.value
        if p.kind in ("R", "L", "FB", "F", "Q") or real_diode:
            yield f"{p.ref} missing or open", faulty(unfit(p.ref))
        if real_diode:
            yield f"{p.ref} reversed", faulty(reverse(p.ref))
        if len(ends) == 2 and p.kind in ("R", "C", "D") and ends[0] != ends[1] and p.value != "0R":
            yield f"{p.ref} shorted", faulty(bridge(*ends))
        if p in resistors:
            for v in sorted({q.value for q in resistors} - {p.value}, key=quantity):
                yield f"{v} fitted as {p.ref}", faulty(value(p.ref, v))
        if p.kind in ("U", "Q", "A", "J") and p.ref != "J101":
            pads = sorted((x for x in p.pins if x.isdigit()), key=int)
            for x, y in zip(pads, pads[1:]):
                a, b = p.pins[x], p.pins[y]
                if a and b and a != b and (p.ref, x) != ("A1", "20"):       # the Daisy's two rows end at 20
                    yield f"{p.ref} pins {x}-{y} bridged", faulty(bridge(a, b))
        if p.kind in ("J", "SW", "A"):
            for pad, net in p.pins.items():
                if net and net != "GND":
                    yield f"{p.ref} pin {pad} joint open", faulty(cut(p.ref, pad))
    for one, two in itertools.combinations(resistors, 2):
        if one.value != two.value and set(one.pins.values()) & set(two.pins.values()) - {"GND"}:
            yield f"{one.ref} and {two.ref} swapped", faulty(swap(one.ref, two.ref))


def show(x, want):
    if isinstance(x, str):
        return x
    if want.endswith("V"):
        return f"{x:.3g} V"
    return "open" if x >= OPEN else "< 1 Ω" if x < 1 else next(
        f"{x / m:.3g} {u}Ω" for m, u in ((1e6, "M"), (1e3, "k"), (1, "")) if x >= m * 0.9995)


def main(argv):
    d = design.D
    with open(PLAN, encoding="utf-8") as f:
        plan = {row[0]: row for row in steps(f.read())}
    if argv[:1] == ["points"]:
        for ref, pad in sorted(d.on(argv[1]), key=lambda x: (d[x[0]].kind not in ("TP", "J", "JP", "A"), x)):
            print(f"{ref}.{pad}")
        return
    if not argv:
        for row in plan.values():
            print(f"{row[0]:6}{row[1]:>9} → {row[2]:9}{show(read(d, *row), row[3])}")
        return
    got = [(plan[step], parse(v, plan[step][3])) for step, v in (a.split("=") for a in argv)]
    names = [name for name, f in itertools.chain([("no fault", d)], faults(d))
             if all(agree(read(f, *row), v, row[3]) for row, v in got)]
    print("\n".join(names) or "No single fault explains that: more than one, or an IC conducting or pulling a pin.")


if __name__ == "__main__":
    main(sys.argv[1:])
