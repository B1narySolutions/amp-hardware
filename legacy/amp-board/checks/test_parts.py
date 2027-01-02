"""The schematic's fields are the only parts list, so the order files are only as good as they are."""
import collections
import unittest

import design

BOUGHT_SEPARATELY = {"A1"}


class Parts(unittest.TestCase):
    d = property(lambda self: design.D)

    def bought(self):
        return [p for p in self.d.parts.values() if "exclude_from_bom" not in p.flags]

    def test_every_bought_part_can_be_ordered(self):
        for p in self.bought():
            for field in ("MPN", "Manufacturer", "DigiKey"):
                self.assertTrue(p.fields.get(field), f"{p.ref} has no {field}")

    def test_only_the_daisy_and_bare_copper_are_left_out(self):
        for p in self.d.parts.values():
            if p not in self.bought():
                self.assertTrue(p.ref in BOUGHT_SEPARATELY or p.kind == "TP" or "SolderJumper" in p.footprint, p.ref)

    def test_jlc_can_place_every_smd_part(self):
        for p in self.bought():
            hand = any(x in p.footprint for x in ("THT", "TO-220", "Jack", "PinHeader", "TerminalBlock", "JST"))
            if p.on_board and not hand and "exclude_from_pos_files" not in p.flags:
                self.assertRegex(p.fields.get("LCSC", ""), r"^C\d+$", p.ref)

    def test_one_part_number_per_job(self):
        """Parts with one value and footprint share a part number, and one LCSC number means one part."""
        by_job, by_lcsc = collections.defaultdict(set), collections.defaultdict(set)
        for p in self.bought():
            by_job[p.value, p.footprint, p.fields.get("Voltage")].add(p.fields["MPN"])
            by_lcsc[p.fields.get("LCSC")].add(p.fields["MPN"])
        by_lcsc.pop(None, None)
        for key, mpns in [*by_job.items(), *by_lcsc.items()]:
            if key != ("SPST", "", None):
                self.assertEqual(len(mpns), 1, f"{key}: {mpns}")

    def test_capacitors_carry_their_rating_in_a_field(self):
        for p in self.d.parts.values():
            if p.kind in "RC":
                self.assertRegex(p.value, r"^[\d.]+(p|n|u|k|M|R)?F?$", f"{p.ref}: a bare value")
            if p.kind == "C":
                self.assertRegex(p.fields.get("Voltage", ""), r"^\d+(\.\d+)?V$", p.ref)

    def test_designators_tell_the_sheet(self):
        for p in self.d.parts.values():
            number = int(p.ref[len(p.kind):])
            self.assertEqual(number > 100, p.sheet != "/", f"{p.ref} is on sheet {p.sheet}")

    def test_accessories_are_ordered(self):
        """Loose parts are symbols too, one per piece: sockets, the J106 cable, shunts, the switch, the buck."""
        loose = collections.Counter(p.fields["MPN"] for p in self.d.parts.values() if not p.on_board)
        self.assertEqual(loose, {"PPTC201LFBN-RC": 2, "XHP-2": 1, "ASXHSXH22K305": 1, "M7567-05": 4, "S1B": 1,
                                 "DFR0571": 1})


if __name__ == "__main__":
    unittest.main()
