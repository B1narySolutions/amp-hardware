"""What the board's layout has to keep, beyond what DRC and amp-board.kicad_dru enforce."""
import math
import re
import unittest

import design

try:
    import pcbnew
except ImportError:
    raise SystemExit("Run the checks with KiCad's Python: make check")

BOARD = pcbnew.LoadBoard(design.STEM + ".kicad_pcb")
SWITCHING = {"/Power/OUT_P", "/Power/OUT_N", "/Power/BSPL", "/Power/BSNL", "/Power/BSPR", "/Power/BSNR"}


# Part, net, the part it serves, and how far apart their pads on that net may be (mm).
NEAR = (
    ("C127", "/Power/AMP_PVCC", "U101", 3), ("C129", "/Power/AMP_PVCC", "U101", 4),
    ("C113", "/Power/AMP_PVCC", "U101", 4), ("C114", "/Power/AMP_PVCC", "U101", 6),
    ("C128", "/Power/AMP_PVCC", "U101", 6), ("C130", "/Power/AMP_PVCC", "U101", 8),
    ("C111", "/Power/AMP_PVCC", "U101", 12), ("C112", "/Power/AMP_PVCC", "U101", 12),
    ("C116", "/Power/AMP_AVCC", "U101", 5), ("C110", "/Power/GVDD", "U101", 5),
    ("C126", "/Power/+5V_RAW", "U103", 4), ("C6", "+5V", "U1", 3), ("C18", "Net-(U1A-+)", "U1", 5),
    ("C12", "/HP_5V", "U2", 5), ("C15", "/HP_5V", "U2", 5), ("C13", "Net-(U2-CPP)", "U2", 5),
    ("C14", "Net-(U2-CPVSS)", "U2", 5), ("C1", "/GTR_TIP", "J1", 12), ("D1", "/GTR_TIP", "J1", 12),
    ("D2", "/AUX_TIP", "J2", 12), ("D3", "/AUX_RING", "J2", 12), ("D4", "/HP_L", "J4", 12),
    ("D5", "/HP_R", "J4", 12), ("C5", "+5V", "C4", 8), ("R21", "/LINE_REF", "R11", 5))


def mm(v):
    return (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))


class Layout(unittest.TestCase):
    board = property(lambda self: BOARD)

    def pads(self, ref=None, net=None):
        return [p for f in self.board.GetFootprints() if ref in (None, f.GetReference()) for p in f.Pads()
                if net in (None, p.GetNetname())]

    def copper(self, nets):
        """Every point of the nets' pads and tracks."""
        points = [mm(p.GetPosition()) for n in nets for p in self.pads(net=n)]
        for t in self.board.GetTracks():
            if t.GetNetname() in nets:
                points += [mm(t.GetStart()), mm(t.GetEnd())]
        return points

    def apart(self, a, b):
        return min(math.dist(p, q) for p in a for q in b)

    def test_noise_stays_away_from_audio(self):
        """The class D's switching nodes against each audio input, as laid out; don't let them drift closer."""
        loud = self.copper(SWITCHING)
        u2_inputs = [f"Net-(U2-{n})" for n in ("LEFTINM", "LEFTINP", "RIGHTINM", "RIGHTINP")]
        for nets, least in (({"Net-(U1A-+)", "Net-(C2-Pad2)"}, 55), ({"/AUDIO_IN_1"}, 48), ({"/AUDIO_IN_2"}, 36),
                            (u2_inputs, 18)):
            self.assertGreater(self.apart(loud, self.copper(nets)), least, nets)
        display = [mm(p.GetPosition()) for ref in ("J3", "J105") for p in self.pads(ref)]
        self.assertGreater(self.apart(display, self.copper({"Net-(U1A-+)", "Net-(C2-Pad2)"})), 24)

    def test_switching_nodes_are_short(self):
        u101 = [mm(p.GetPosition()) for p in self.pads("U101")]
        for p in self.copper(SWITCHING):
            self.assertLess(self.apart([p], u101), 18)

    def test_parts_sit_at_the_pins_they_serve(self):
        for a, net, b, limit in NEAR:
            mine = [mm(p.GetPosition()) for p in self.pads(a, net)]
            theirs = [mm(p.GetPosition()) for p in self.pads(b, None if a == "R21" else net)]
            self.assertTrue(mine and theirs, f"{a} and {b} share {net}")
            self.assertLess(self.apart(mine, theirs), limit, f"{a} to {b}")

    def test_outline(self):
        box = self.board.GetBoardEdgesBoundingBox()
        self.assertLessEqual(max(pcbnew.ToMM(box.GetWidth()), pcbnew.ToMM(box.GetHeight())), 100.1,
                             "JLC's 4-layer price break is 100 x 100 mm")

    def test_stackup(self):
        """JLC04161H-7628: the In1 plane 0.21 mm under F.Cu is the reference for every audio net and switching node."""
        with open(design.STEM + ".kicad_pcb", encoding="utf-8") as f:
            text = f.read()
        stack = re.findall(r'\(layer "([^"]+)"\s*\(type "(?:copper|prepreg|core)"\)\s*\(thickness ([\d.]+)\)', text)
        self.assertEqual([t for _, t in stack], ["0.035", "0.2104", "0.0152", "1.065", "0.0152", "0.2104", "0.035"])
        self.assertIn('(copper_finish "ENIG")', text, "Flat pads for U2 (0.5 mm pitch) and U101 (0.65 mm)")

    def test_jlc_assembles_one_side(self):
        for f in self.board.GetFootprints():
            if not f.GetReference().startswith("JP10"):
                self.assertEqual(f.GetLayerName(), "F.Cu", f.GetReference())

    def test_silkscreen_is_legible(self):
        texts = [t for t in self.board.GetDrawings() if isinstance(t, pcbnew.PCB_TEXT)]
        texts += [t for f in self.board.GetFootprints() for t in [*f.GetFields(), *f.GraphicalItems()]
                  if isinstance(t, pcbnew.PCB_TEXT) and t.IsVisible()]
        silk = [t for t in texts if t.GetLayerName() in ("F.Silkscreen", "B.Silkscreen", "F.SilkS", "B.SilkS")]
        self.assertGreater(len(silk), 100)
        for t in silk:
            self.assertGreaterEqual(round(pcbnew.ToMM(t.GetTextHeight()), 2), 0.8, t.GetText())


if __name__ == "__main__":
    unittest.main()
