"""KiCad's own checks. Every warning has to be one the design accepts."""
import json
import re
import unittest

import design

# Connectors whose silkscreen runs off the board edge on purpose: don't trim their footprints.
EDGE = {"J1", "J2", "J3", "J4", "J102", "J105", "J106", "J107", "SW101"}


def describe(v):
    return f"{v['severity']} {v['type']}: " + "; ".join(i["description"] for i in v["items"])


class Rules(unittest.TestCase):
    def test_erc(self):
        out = design.kicad("sch", "erc", "--format", "json", "--severity-error", "--severity-warning",
                           design.STEM + ".kicad_sch")
        self.assertEqual([describe(v) for s in json.loads(out)["sheets"] for v in s["violations"]], [])

    def test_drc(self):
        out = json.loads(design.kicad("pcb", "drc", "--format", "json", "--severity-error", "--severity-warning",
                                      "--refill-zones", "--schematic-parity", design.STEM + ".kicad_pcb"))
        bad = out["unconnected_items"] + out["schematic_parity"]
        for v in out["violations"]:
            refs = {r for i in v["items"] for r in re.findall(r"of (\w+)", i["description"])}
            if not (v["type"] == "silk_edge_clearance" and refs & EDGE):
                bad.append(v)
        self.assertEqual([describe(v) for v in bad], [])


if __name__ == "__main__":
    unittest.main()
