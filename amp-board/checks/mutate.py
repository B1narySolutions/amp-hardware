"""Breaks the design one fault at a time and lists the faults the tests miss: make mutate

A fault no test notices means a missing check, or a detail that doesn't matter. Nothing on disk changes.
"""
import copy
import io
import os
import re
import shutil
import tempfile
import unittest

import pcbnew

import design
import test_circuit
import test_docs
import test_layout
import test_parts
import test_rules


def fails(*cases):
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(c) for c in cases)
    return not unittest.TextTestRunner(stream=io.StringIO(), failfast=True).run(suite).wasSuccessful()


def circuit_faults(d):
    def faulty(change):
        f = copy.deepcopy(d)
        change(f)
        return f
    for p in d.parts.values():
        if not p.on_board:
            continue
        if p.fitted and p.kind not in ("TP", "A"):
            yield f"{p.ref} left out", faulty(lambda f: f[p.ref].flags.add("dnp"))
        if p.kind in "RC" and design.quantity(p.value):
            for k in (3, 1 / 3):
                value = f"{design.quantity(p.value) * k:.12f}".rstrip("0")
                yield f"{p.ref} {'x' if k > 1 else '/'} 3", faulty(lambda f: setattr(f[p.ref], "value", value))
        pads = [x for x in p.pins if p.pins[x]]
        for pad in pads if p.kind in "AJQU" else pads[:1]:
            def rewire(f):
                f[p.ref].pins[pad] = "WRONG"
                nets = f[p.ref].names[p.functions[pad]]
                nets[nets.index(p.pins[pad])] = "WRONG"
            yield f"{p.ref}.{pad} on the wrong net", faulty(rewire)


def document_faults():
    """Each number, part and net in the board's documents, changed."""
    for name in ("amp-board/DESIGN.md", "amp-board/TEST_PLAN.md"):
        text = test_docs.DOCS[name]
        for kind, pattern, change in (("part", rf"(?<![\w.-]){test_docs.REF}\b(?!-)", lambda s: s + "99"),
                                      ("net", r"(?<=`)(?:\+5V\w*|[A-Z0-9]+_[A-Z0-9_]+)(?=`)", lambda s: s + "X"),
                                      ("reading", r"(?<=\| )[\d.]+(?= (?:[kM]?Ω|V) \|$)", lambda s: str(float(s) * 1.5 + 1)),
                                      ("step", r"(?<=TEST_PLAN )\d[A-D]?\.\d+", lambda s: s + "7")):
            for m in re.finditer(pattern, text, re.M):
                line = text.count("\n", 0, m.start()) + 1
                yield kind, f"{name}:{line} {m[0]}", name, text[:m.start()] + change(m[0]) + text[m.end():]


def board_faults():
    """Tracks, vias and fields DRC has to refuse, as (description, edit)."""
    mm = pcbnew.FromMM

    def item(cls, net, layer, *points):
        def add(b):
            t = cls(b)
            t.SetNet(b.FindNet(net))
            if cls is pcbnew.PCB_VIA:
                t.SetPosition(pcbnew.VECTOR2I(mm(points[0][0]), mm(points[0][1])))
                t.SetWidth(mm(0.6))
                t.SetDrill(mm(0.35))
            else:
                t.SetStart(pcbnew.VECTOR2I(mm(points[0][0]), mm(points[0][1])))
                t.SetEnd(pcbnew.VECTOR2I(mm(points[1][0]), mm(points[1][1])))
                t.SetWidth(mm(0.5))
                t.SetLayer(layer)
            b.Add(t)
        return add
    pad = next(p for p in test_layout.BOARD.FindFootprintByReference("L101").Pads() if p.GetNetname() == "/Power/OUT_P")
    x, y = test_layout.mm(pad.GetPosition())
    yield "a ground track on In1", item(pcbnew.PCB_TRACK, "GND", pcbnew.In1_Cu, (x, y + 3), (x, y + 6))
    yield "a via on OUT_P", item(pcbnew.PCB_VIA, "/Power/OUT_P", None, (x, y))
    yield "OUT_P on B.Cu", item(pcbnew.PCB_TRACK, "/Power/OUT_P", pcbnew.B_Cu, (x, y), (x + 1, y))
    yield "R17's value changed on the board only", lambda b: b.FindFootprintByReference("R17").SetValue("1k")
    yield "C126 moved", lambda b: b.FindFootprintByReference("C126").Move(pcbnew.VECTOR2I(mm(1.5), 0))


def report(title, results):
    missed = [name for name, caught in results if not caught]
    print(f"{title}: {len(results) - len(missed)} of {len(results)} caught")
    for name in missed:
        print(f"  missed: {name}")


def main():
    good = design.D
    results = []
    for name, faulty in circuit_faults(good):
        design.D = faulty
        results.append((name, fails(*vars_of(test_circuit), test_parts.Parts)))
    design.D = good
    report("Circuit", results)

    results = {}
    originals = dict(test_docs.DOCS)
    for kind, where, name, text in document_faults():
        for docs in (test_docs.DOCS, test_docs.BOARD_DOCS):
            docs[name] = text
        test_docs.Docs.steps = test_docs.bench.steps(test_docs.DOCS["amp-board/TEST_PLAN.md"])
        test_docs.Docs.test_stage_1_finds_assembly_faults = lambda self: None      # slow, and not about the text
        results.setdefault(kind, []).append((where, fails(test_docs.Docs)))
        for docs in (test_docs.DOCS, test_docs.BOARD_DOCS):
            docs[name] = originals[name]
    for kind, found in results.items():
        report(f"Documents, {kind}s", found)

    results = []
    for ref in dict.fromkeys(near[0] for near in test_layout.NEAR):
        part, away = test_layout.BOARD.FindFootprintByReference(ref), pcbnew.VECTOR2I(pcbnew.FromMM(15), pcbnew.FromMM(15))
        part.Move(away)
        results.append((f"{ref} 21 mm away", fails(test_layout.Layout)))
        part.Move(pcbnew.VECTOR2I(0, 0) - away)
    report("Placement", results)

    results, stem = [], design.STEM
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(design.BOARD_DIR, os.path.join(d, "b"), ignore=shutil.ignore_patterns("fab", "render", "checks"))
        design.STEM = os.path.join(d, "b", "amp-board")
        clean = fails(test_rules.Rules)
        for name, edit in board_faults():
            board = pcbnew.LoadBoard(stem + ".kicad_pcb")
            edit(board)
            pcbnew.SaveBoard(design.STEM + ".kicad_pcb", board)
            results.append((name, fails(test_rules.Rules)))
    design.STEM = stem
    report("Board rules", results)
    if clean:
        print("The unbroken copy fails DRC too, so the board results mean nothing.")


def vars_of(module):
    return [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, unittest.TestCase)
            and v is not module.Circuit]


if __name__ == "__main__":
    main()
