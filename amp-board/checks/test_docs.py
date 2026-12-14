"""What the documents say about the board has to be true of the schematic."""
import os
import re
import subprocess
import unittest

import bench
import design

ROOT = os.path.dirname(design.BOARD_DIR)
DOCS = {}
for _name in ("CLAUDE.md", "README.md", "amp-board/DESIGN.md", "amp-board/TEST_PLAN.md"):
    with open(os.path.join(ROOT, _name), encoding="utf-8") as _f:
        DOCS[_name] = _f.read()
NOTES = {}                                                             # the notes drawn on the schematic's sheets
for _name in ("amp-board.kicad_sch", "power.kicad_sch"):
    with open(os.path.join(design.BOARD_DIR, _name), encoding="utf-8") as _f:
        NOTES[_name] = "\n\n".join(t.replace("\\n", " ") for t in re.findall(r'^\t\(text "((?:[^"\\]|\\.)*)"', _f.read(), re.M))
BOARD_DOCS = {**NOTES, **{n: t for n, t in DOCS.items() if n.startswith("amp-board/")}}
REF = r"(?:TP|FB|JP|SW|[ACDFJLQRUXH])\d+"
UNSEEN = (r"FB1 missing|J1 pin T joint|J4 pin \d joint"          # found by the steps that need a plug
          r"|U101 pins 1[34]-1[45] bridged")                     # both pins are at GND


def problems(pattern, check, docs=BOARD_DOCS):
    """'file: match' for every match of pattern that check(d, *groups) rejects."""
    return [f"{name}: {m[0]}" for name, text in docs.items() for m in re.finditer(pattern, text)
            if not check(design.D, *m.groups())]


class Docs(unittest.TestCase):
    maxDiff = None

    def test_parts_exist(self):
        def known(d, ref):
            return ref in d.parts or ref.startswith("H") or ref == "D25"     # holes; a Daisy GPIO
        self.assertEqual(problems(rf"(?<![\w.-])({REF})\b(?!\w|-)", known), [])

    def test_pads_exist(self):
        self.assertEqual(problems(rf"(?<![\w.-])({REF})(?:\.| pad | pin )(\d+)\b",
                                  lambda d, ref, pad: ref in d.parts and pad in d[ref].pins), [])

    def test_values(self):
        """'R17 (100k)', 'R6/R7 (10k/10k)', 'C2 (47 nF C0G)'."""
        def right(d, refs, values):
            refs, values = re.findall(REF, refs), values.split("/")
            if len(values) == 1:
                values *= len(refs)
            return all(design.quantity(d[r].value) == design.quantity(v.replace(" ", "").replace("µ", "u"))
                       for r, v in zip(refs, values))
        unit = r"[\d.]+ ?(?:[kM](?![\w])|[pnµ]F|µH|Ω)"
        self.assertEqual(problems(rf"((?:{REF}(?:/|, ))*{REF}) \(({unit}(?:/{unit})*)", right), [])

    def test_nets_on_pins(self):
        """'`SPK_EN` (pin 28)' and '`SPK_EN` (Daisy pin 28' name a Daisy pin; 'TP104 `AMP_SDZ`' a test point."""
        self.assertEqual(problems(r"`(\w+)` \((?:Daisy )?pin (\d+)",
                                  lambda d, net, pin: d["A1"].pins[pin] == net or net == "AMP_FAULTZ" and pin == "32"), [])
        self.assertEqual(problems(r"(TP\d+) `([^`]+)`", lambda d, tp, net: d[tp].pins["1"] == net), [])

    def test_nets_exist(self):
        self.assertEqual(problems(r"`(\+5V\w*|[A-Z0-9]+_[A-Z0-9_]+)`", lambda d, net: net in d.nets), [])

    def test_steps_exist(self):
        plan = DOCS["amp-board/TEST_PLAN.md"]
        steps = set(re.findall(r"^\| (\d[A-D]?\.\d+[a-c]?) \|", plan, re.M)) | set(re.findall(r"\*\*(\d\.\d) ", plan))
        self.assertEqual([r for r in re.findall(r"TEST_PLAN (\d[A-D]?\.\d+[a-c]?)", "".join(DOCS.values()))
                          if r not in steps], [])
        loose = re.findall(r"(?<![\d.≈<>±−-])(?<![≈<>±] )\b(\d[A-D]\.\d+[a-c]?|[1-8]\.\d\d[a-c]?)\b(?! ?(?:[VAΩkmµ%]|MΩ|to|and \d))", plan)
        self.assertEqual([r for r in loose if r not in steps and not re.match(r"\d\.\d+$", r)], [])

    steps = bench.steps(DOCS["amp-board/TEST_PLAN.md"])

    def test_readings(self):
        self.assertGreater(len(self.steps), 100)
        wrong = []
        for row in self.steps:
            got = bench.read(design.D, *row)
            if not bench.agree(got, bench.parse(row[3]), row[3]):
                wrong.append(f"{row}: the schematic gives {bench.show(got, row[3])}")
        self.assertEqual(wrong, [])

    def test_stage_1_finds_assembly_faults(self):
        """Every single fault in bench.faults() has to change a stage 1 reading, or be listed here with a reason."""
        stage_1 = [(row, bench.read(design.D, *row)) for row in self.steps if row[0].startswith("1.")]
        missed = [name for name, f in bench.faults(design.D)
                  if all(bench.same(bench.read(f, *row), good) for row, good in stage_1)]
        self.assertEqual([m for m in missed if not re.match(UNSEEN, m)], [])

    def test_paths_and_targets_exist(self):
        with open(os.path.join(ROOT, "Makefile"), encoding="utf-8") as f:
            targets = set(re.findall(r"^([\w-]+):", f.read(), re.M))
        for name, text in DOCS.items():
            here = os.path.dirname(os.path.join(ROOT, name))
            for code in re.findall(r"`([^`\n]+)`", text) + re.findall(r"^(make .*)", text, re.M):
                make = re.match(r"make ([a-z-]+)", code)
                if make:
                    self.assertIn(make[1], targets, name)
                elif re.match(r"^\w[\w.-]*(/[\w.-]+)*/?$", code) and re.search(r"(\.(md|py|csv|kicad_\w+|pretty)|/)$", code):
                    ignored = subprocess.run(["git", "check-ignore", "-q", code], cwd=here).returncode == 0
                    self.assertTrue(ignored or any(os.path.exists(os.path.join(b, code)) for b in
                                                   (here, ROOT, design.BOARD_DIR)), f"{name}: {code}")

    def test_headings_quoted_exist(self):
        heads = {h for t in DOCS.values() for h in re.findall(r"^#+ (.+)$", t, re.M)}
        for name, text in DOCS.items():
            text = re.sub(r"\s+", " ", text)
            for h in re.findall(r"(?:DESIGN\.md,? |see |See |in )\(?[\"“]([^\"”]+)[\"”]", text):
                self.assertTrue(any(x.startswith(h) or h in x for x in heads) or f"**{h}" in "".join(DOCS.values()),
                                f"{name}: no section \"{h}\"")


if __name__ == "__main__":
    unittest.main()
