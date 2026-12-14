"""What the circuit has to do, checked on the schematic's netlist.

Each limit names the document it comes from. SLOS708G is the TPA3118D2's datasheet.
"""
import math
import re
import unittest

import design
from design import quantity

PLAY = {"+5V": 5.0, "+5V_RAW": 5.0, "VBAT_PROTECTED": 12.0, "3V3_D": 3.3}
U101_INPUT = [("AMP_INP", "GND", 60e3), ("AMP_INN", "GND", 60e3)]       # SLOS708G Table 1 at 20 dB, ±20 %
U2_INPUT = [("Net-(U2-LEFTINM)", "GND", 18.5e3),                        # TPA6130A2 9.2.2.1, at the highest gain
            ("Net-(U2-RIGHTINM)", "GND", 18.5e3)]
CODEC_INPUT = 5e3                                                       # TAC5242 7.3, ±20 %; assumed at the module pin
SPEAKER = [("SPK+", "SPK-", 4.0)]


def db(x):
    return 20 * math.log10(abs(x))


class Circuit(unittest.TestCase):
    d = property(lambda self: design.D)

    def within(self, x, lo, hi, why=""):
        self.assertTrue(lo <= x <= hi, f"{x:.4g} is outside {lo:g}..{hi:g}. {why}")

    def nets(self, **pins):
        """nets(U101_MUTE='AMP_MUTE') asserts the net on each pin (name or pad number)."""
        for pin, net in pins.items():
            ref, _, name = pin.partition("_")
            self.assertEqual(self.d.net(ref, name), net, f"{ref} pin {name}")

    def gain(self, src, dst, freq, loads=(), without=()):
        return db(self.d.solve({src: 1.0}, freq, loads, without)[dst])

    def corner(self, src, dst, mid, lo, hi, loads=()):
        """The -3 dB frequency between lo and hi, relative to the gain at mid."""
        ref = self.gain(src, dst, mid, loads)
        rising = self.gain(src, dst, lo, loads) < ref - 3
        for _ in range(40):
            f = math.sqrt(lo * hi)
            passes = self.gain(src, dst, f, loads) > ref - 3.01
            lo, hi = (lo, f) if passes == rising else (f, hi)
        return lo


class Assembly(Circuit):
    def test_only_the_options_are_unfitted(self):
        self.assertEqual({p.ref for p in self.d.parts.values() if not p.fitted},
                         {"C104", "C106", "R115", "C131", "R116", "C132"})

    def test_options_are_wired_for_bringup(self):
        for jumper, rail, cap in (("JP102", "+5V", "C104"), ("JP104", "+5V_DISPLAY", "C106")):
            self.assertEqual({self.d.net(jumper, "1"), self.d.net(jumper, "2")}, {rail, self.d.net(cap, "1")})
            self.assertEqual(self.d.net(cap, "2"), "GND")
        for r, c, net in (("R115", "C131", "SPK+"), ("R116", "C132", "SPK-")):
            self.assertEqual((self.d.net(r, "1"), self.d.net(r, "2"), self.d.net(c, "2")), (net, self.d.net(c, "1"), "GND"))
            self.assertEqual((self.d[r].value, self.d[c].value), ("3.3", "10nF"), "TI's snubber")

    def test_every_rail_is_bypassed(self):
        for rail, least in (("+5V_RAW", 10e-6), ("+5V", 47e-6), ("+5V_DISPLAY", 100e-9), ("HP_5V", 10e-6)):
            caps = self.d.between("C", rail, "GND")
            self.assertGreaterEqual(sum(quantity(c.value) for c in caps), least, rail)
            self.assertIn(True, [50e-9 <= quantity(c.value) <= 2e-6 for c in caps], f"{rail}: a small ceramic too")
        self.assertEqual(len(self.d.between("C", "+5V_RAW", "GND")), 3, "Entry, J105 side and U103: 40 mm apart")
        self.assertEqual(len(self.d.between("C", "+5V", "GND")), 4, "Entry pair, FB101 and U1")

    def test_test_points(self):
        named = {p.ref: p.value for p in self.d.parts.values() if p.kind == "TP"}
        named["TP1"] = "HP_DETECT"
        for ref, net in named.items():
            self.assertEqual(self.d.net(ref, "1"), net, ref)


class Battery(Circuit):
    def test_path_is_jack_fuse_switch_mosfet(self):
        self.assertTrue(self.d.between("F", self.d.net("J101", "1"), self.d.net("SW101", "1")), "F101 is first")
        self.nets(J101_2="GND", SW101_2=self.d.net("Q101", "D"), Q101_S="VBAT_PROTECTED")

    def test_q101_blocks_a_reversed_battery(self):
        gate = self.d.net("Q101", "G")
        self.within(self.d.resistance(gate, "GND"), 1e3, 100e3, "The gate pulls to GND, not to the drain")
        self.nets(D101_A=gate, D101_K="VBAT_PROTECTED")
        self.assertEqual(self.d["D101"].value, "BZT52C12", "12 V keeps VGS inside the IRF4905's ±20 V")

    def test_dfr0571_cable(self):
        self.nets(J106_1="VBAT_PROTECTED", J106_2="GND", J107_1="+5V_DFR", J107_2="GND")

    def test_capacitors_survive_their_rail(self):
        """A 24 V adapter on J101 is the misuse the battery side must survive."""
        rails = {"VBAT_PROTECTED": 24, "AMP_PVCC": 24, "AMP_AVCC": 24, "GVDD": 7.4}
        for p in self.d.parts.values():
            if p.kind == "C":
                rail = max(rails.get(n, 5.5) for n in p.pins.values())
                self.assertGreaterEqual(quantity(p.fields.get("Voltage", "0V")), rail, p.ref)

    def test_batt_sense(self):
        out = {v: self.d.solve({"VBAT_PROTECTED": v})["BATT_SENSE"] for v in (12.6, 24)}
        self.assertAlmostEqual(12.6 / out[12.6], 11, places=6, msg="The firmware computes VBAT = 11 × V(pin 25)")
        self.assertLess(out[24], 3.3, "PA7 isn't 5 V tolerant")
        rs = 1 / sum(1 / self.d.val(r) for r in ("R102", "R103"))
        self.assertLess(rs, 10e3, "ADC source")
        self.assertEqual([self.d.net("C17", "1"), self.d.net("C17", "2")], ["BATT_SENSE", "GND"])
        self.within(1 / (2 * math.pi * rs * self.d.val("C17")), 50, 500, "C17 also supplies the ADC's sampling charge")


class FiveVolts(Circuit):
    def test_q102_blocks_a_reversed_5v_source(self):
        self.nets(Q102_D="+5V_DFR", Q102_S="+5V_RAW", Q102_G="GND")
        self.assertEqual(self.d["Q102"].value, "AO3401A")

    def test_two_filtered_branches(self):
        self.assertEqual([p.value for p in self.d.between("FB", "+5V_RAW", "+5V")], ["220R@100MHz"])
        self.assertEqual([p.value for p in self.d.between("FB", "+5V_RAW", "+5V_DISPLAY")], ["220R@100MHz"])
        self.nets(JP101_1="+5V_RAW", JP101_2="+5V", JP103_1="+5V_RAW", JP103_2="+5V_DISPLAY")
        self.nets(J105_1="+5V_DISPLAY", J105_2="GND", A1_VIN="+5V")
        self.assertEqual(self.d.net("U1", "V+"), "+5V")

    def test_vref(self):
        self.within(self.d.solve(PLAY)["VREF"], 2.45, 2.55)
        self.assertTrue(self.d.between("C", "VREF", "GND"))
        rs = 1 / sum(1 / self.d.val(r) for r in ("R6", "R7"))
        self.assertLess(1 / (2 * math.pi * rs * self.d.val("C7")), 2, "C7 keeps noise on +5V out of VREF")

    def test_5v_sense(self):
        self.assertAlmostEqual(self.d.solve({"+5V": 5.0})["5V_SENSE"], 2.5, msg="The firmware doubles it")


class Supervisor(Circuit):
    def test_wiring(self):
        self.nets(U103_VDD="+5V_RAW", U103_SENSE="+5V_RAW", U103_GND="GND", U103_MR_N="AMP_MR", U103_RESET_N="AMP_PG",
                  JP105_1="AMP_MR", JP105_2="GND")
        self.assertIsNone(self.d.net("U103", "CT"), "CT open: 20 ms")
        self.assertTrue(self.d["U103"].value.startswith("TPS3808EG50"), "4.65 V threshold, open drain")
        self.assertTrue(self.d.between("C", "+5V_RAW", "GND"))

    def test_shutdown_and_mute_clamps(self):
        """PVCC falls faster than C124 and C125 discharge; SLOS708G rates SDZ and MUTE to PVCC + 0.3 V."""
        self.nets(D102_A="AMP_SDZ", D102_K="AMP_PVCC", D103_A="AMP_MUTE", D103_K="AMP_PVCC")
        self.assertEqual({self.d[r].value for r in ("D102", "D103")}, {"BAT54H"}, "0.32 V at 1 mA")

    def test_sdz_discharges_without_u103(self):
        self.assertLess(self.d.resistance("AMP_SDZ", "GND"), 120e3)
        self.assertEqual([p.value for p in self.d.between("R", "AMP_SDZ", "GND")], ["100k"])
        self.assertTrue(self.d.between("R", "AMP_PG", "+5V_RAW") and self.d.between("R", "AMP_PG", "AMP_SDZ"))

    def test_sdz_high(self):
        v = self.d.solve({"+5V_RAW": 4.65})["AMP_SDZ"] - 50e-6 * 12.2e3
        self.assertGreater(v, 2.0, "SDZ's VIH with its 50 µA input current (SLOS708G)")

    def test_sdz_and_mute_edges(self):
        """SLOS708G: SDZ and MUTE move slower than 10 V/ms."""
        for part, ohms in (("C125", self.d.val("R110")), ("C124", self.d.val("R108"))):
            self.assertLess(5.0 / (ohms * self.d.val(part)), 10e3, part)
        self.nets(C125_1="AMP_SDZ", C124_1="AMP_MUTE")
        self.within(self.d.val("R110") * self.d.val("C125"), 1e-3, 5e-3, "JP105 pulls SDZ low within a few ms")
        self.within((self.d.val("R109") + self.d.val("R110")) * self.d.val("C125"), 5e-3, 50e-3, "SDZ after PVCC")
        self.assertGreater(self.mute_time(), 2e-3)
        self.assertLess(self.mute_time(), 10e-3, "A hung Daisy must go quiet fast")

    def mute_time(self):
        return (self.d.val("R107") + self.d.val("R108")) * self.d.val("C124") * math.log(5 / (5 - 2.0))

    def test_faultz_level_suits_the_daisy(self):
        for raw in (4.75, 5.5):
            self.within(self.d.solve({"+5V_RAW": raw})["AMP_FAULTZ"], 0.7 * 3.3, 3.6, "Daisy pin 32 isn't at 5 V")
        self.assertTrue(self.d.between("R", "AMP_FAULTZ", self.d.net("A1", "SAI2_SD_B")), "R30 limits pin 32 as an output")
        self.assertLess(3.3 / self.d.val("R30"), 5e-3)

    def test_daisy_absent_means_muted_headphones_off_speaker_amp_enabled(self):
        """With the Daisy out, booting or in reset, its pins float."""
        v = self.d.solve(PLAY)
        for net in ("SPK_EN", "SPK_OFF", "HP_SD"):
            self.assertEqual(v[net], 0, net)
            self.within(self.d.resistance(net, "GND"), 10e3, 200e3, net)
        self.assertGreater(v["AMP_MUTE"], 2.0, "MUTE's VIH (SLOS708G)")
        self.assertGreater(v["AMP_SDZ"], 2.0)

    def test_switches(self):
        self.nets(Q2_G="SPK_EN", Q2_D="SPK_MUTE", Q2_S="GND", Q103_G="SPK_OFF", Q103_D="AMP_MR", Q103_S="GND")
        self.assertEqual({self.d[q].value for q in ("Q2", "Q103")}, {"2N7002"})
        self.assertTrue(self.d.between("R", "+5V_RAW", "SPK_MUTE"),
                        "Muted whenever the battery is on; Q2 keeps that 5 V off an unpowered Daisy")
        self.assertTrue(self.d.between("R", "+5V_RAW", "AMP_MR"))


class SpeakerAmp(Circuit):
    def test_pbtl(self):
        """SLOS708G 7.4.1: mono PBTL, BD mode, no power limit."""
        self.nets(U101_LINP="GND", U101_LINN="GND", U101_MODSEL="GND", U101_PLIMIT="GVDD", U101_OUTPR="OUT_P",
                  U101_OUTNR="OUT_P", U101_OUTPL="OUT_N", U101_OUTNL="OUT_N", U101_PVCC="AMP_PVCC", U101_AVCC="AMP_AVCC",
                  U101_SDZ="AMP_SDZ", U101_MUTE="AMP_MUTE", U101_FAULTZ="AMP_FAULTZ", U101_RINP="AMP_INP",
                  U101_RINN="AMP_INN", U101_GND="GND", U101_PowerPAD="GND", U101_GVDD="GVDD", J102_1="SPK-", J102_2="SPK+")
        for boot, out in (("BSPR", "OUT_P"), ("BSNR", "OUT_P"), ("BSPL", "OUT_N"), ("BSNL", "OUT_N")):
            caps = self.d.between("C", self.d.net("U101", boot), out)
            self.assertEqual([quantity(c.value) for c in caps], [220e-9], boot)

    def test_gain_is_20_db(self):
        self.assertEqual(self.d["R104"].value, "5.6k", "SLOS708G Table 1: 20 dB, master")
        self.assertAlmostEqual(self.d.resistance(self.d.net("U101", "GAIN/SLV"), "GND"), 5600)

    def test_switching_at_400_khz(self):
        for pin in ("AM0", "AM1", "AM2"):
            self.assertLess(self.d.resistance(self.d.net("U101", pin), "GND"), 1, f"{pin}'s jumper is bridged")

    def test_supplies(self):
        """SLOS708G 10.1: 1 nF, 100 nF and 10 µF ceramics per PVCC side, and bulk."""
        caps = [quantity(c.value) for c in self.d.between("C", "AMP_PVCC", "GND")]
        for farads in (1e-9, 100e-9, 10e-6, 100e-6):
            self.assertEqual(caps.count(farads), 2, f"{farads:g} F on PVCC")
        self.assertLess(self.d.resistance("VBAT_PROTECTED", "AMP_PVCC"), 0.01)
        self.assertAlmostEqual(self.d.resistance("AMP_PVCC", "AMP_AVCC"), 10)
        self.assertEqual(sorted(c.value for c in self.d.between("C", "AMP_AVCC", "GND")), ["100nF", "1uF"])
        self.assertEqual([quantity(c.value) for c in self.d.between("C", "GVDD", "GND")], [1e-6])

    def test_output_filter(self):
        for out, spk in (("OUT_P", "SPK+"), ("OUT_N", "SPK-")):
            (coil,), caps = self.d.between("L", out, spk), self.d.between("C", spk, "GND")
            f = 1 / (2 * math.pi * math.sqrt(quantity(coil.value) * sum(quantity(c.value) for c in caps)))
            self.within(f, 40e3, 100e3, "Above audio and well below 400 kHz")
        for r in ("R115", "C131", "R116", "C132"):
            self.assertFalse(self.d[r].fitted, f"{r} is a damping option")

    def test_send_is_matched(self):
        """Rejecting the ground difference depends on equal impedances in both legs."""
        self.assertEqual(self.d.val("R11"), self.d.val("R21"))
        self.assertEqual(self.d["C108"].fields["MPN"], self.d["C109"].fields["MPN"])
        self.assertEqual(self.d["C108"].value, self.d["C109"].value)
        self.assertTrue(self.d.between("R", "LINE_REF", "GND"))
        self.within(self.d.resistance("LINE_OUT", "GND"), 47e3, 200e3, "A DC return that doesn't load the codec")
        self.assertTrue(self.d.between("C", "LINE_OUT", "AMP_INP") and self.d.between("C", "LINE_REF", "AMP_INN"))

    def test_response(self):
        src = "AUDIO_OUT_2"
        self.within(self.gain(src, "AMP_INP", 1e3, U101_INPUT), -0.5, 0, "R11 into R12 and U101")
        self.within(self.corner(src, "AMP_INP", 1e3, 1, 1e3, U101_INPUT), 3, 8, "A cone's low end")
        self.within(self.corner(src, "LINE_OUT", 1e3, 1e3, 1e6), 30e3, 80e3, "DAC noise")
        v = self.d.solve({"OUT_P": 0.5, "OUT_N": -0.5}, 20e3, SPEAKER)
        self.within(db(v["SPK+"] - v["SPK-"]), -1.5, 0.5, "20 kHz into 4 Ω")
        self.assertGreater(self.d.val("R11"), 600, "The codec's line-out minimum (TAC5242 Table 7-10)")


class GuitarInput(Circuit):
    tip = "GTR_TIP"
    u1in = "Net-(U1A-+)"

    def test_follower(self):
        self.assertEqual(self.d.net("U1", "1"), self.d.net("U1", "-"))
        self.assertTrue(self.d.between("R", self.d.net("U1", "1"), "AUDIO_IN_1"), "R20 limits current into pin 16")
        self.assertEqual(self.d.net("U1", "+"), self.u1in)
        self.nets(J1_TN="GND", A1_16="AUDIO_IN_1")
        self.assertEqual(self.d.net("U1", "V-"), "GND")
        self.assertLess(3.0 / self.d.resistance(self.d.net("U1", "1"), "AUDIO_IN_1"), 10e-3)

    def test_one_megohm_load(self):
        v = self.d.solve({"GTR_TIP": 1.0}, 1e3)
        amps = sum((1 - v[m]) * g for m, g in self.d.graph(1e3)["GTR_TIP"])
        self.within(1 / amps.real, 0.9e6, 1.1e6, "Passive pickups")

    def test_response(self):
        self.within(self.corner(self.tip, self.u1in, 1e3, 0.1, 1e3), 2, 6, "Low E is 82 Hz")
        self.within(self.corner(self.tip, self.u1in, 1e3, 1e4, 1e8), 1e6, 3e6, "RF stays out of U1")
        self.assertEqual(self.d["FB1"].fields["MPN"], "BLM18HG601SN1D", "600 Ω, still rising at 1 GHz")
        farads = sum(quantity(c.value) for c in self.d.between("C", self.tip, "GND")) + self.d.val("C18")
        self.assertLessEqual(farads, 250e-12, "A cable adds 500-1000 pF of its own")
        self.assertLess(self.d.resistance(self.d.net("U1", "1"), "AUDIO_IN_1") / CODEC_INPUT, 0.12, "About 0.8 dB")


class AuxInput(Circuit):
    def level(self, sources, codec=CODEC_INPUT):
        loads = [("AUDIO_IN_2", "GND", codec)] if codec else []
        return self.d.solve(sources, loads=loads)["AUDIO_IN_2"]

    def test_level(self):
        self.within(db(self.level({"AUX_TIP": 1.0, "AUX_RING": 1.0})), -22.5, -21.5, "The firmware adds it back")
        self.assertEqual(self.level({"AUX_TIP": 1.0, "AUX_RING": 0.0}), self.level({"AUX_TIP": 0.0, "AUX_RING": 1.0}))
        self.nets(A1_17="AUDIO_IN_2", J2_T="AUX_TIP", J2_R="AUX_RING")

    def test_protects_the_unpowered_codec(self):
        """TAC5242 6.1: inputs to AVDD + 0.3 V, and a phone may play into J2 with the board off."""
        peak = 2.0 * math.sqrt(2)
        self.assertLess(self.level({"AUX_TIP": peak, "AUX_RING": peak}, None) * 1.02 ** 2, 0.3)

    def test_rf_filter(self):
        self.within(self.corner("AUX_TIP", "AUDIO_IN_2", 1e3, 1e4, 1e7, [("AUX_RING", "GND", 1)]), 200e3, 800e3)


class Headphones(Circuit):
    def test_wiring(self):
        """TPA6130A2 Figure 45: signal on the - inputs, + inputs AC-grounded."""
        self.nets(U2_VDD="HP_5V", U2_GND="GND", U2_EP="GND", U2_HPLEFT="HP_L", U2_HPRIGHT="HP_R", J4_T="HP_L", J4_R="HP_R",
                  J4_S="GND")
        caps = [self.d.between("C", "HP_SOURCE", self.d.net("U2", "LEFTINM")),
                self.d.between("C", "HP_SOURCE", self.d.net("U2", "RIGHTINM")),
                self.d.between("C", self.d.net("U2", "LEFTINP"), "GND"),
                self.d.between("C", self.d.net("U2", "RIGHTINP"), "GND")]
        self.assertEqual(len({(c.fields["MPN"], c.value) for (c,) in caps}), 1, "Four matched input capacitors")
        for a, b, n in ((self.d.net("U2", "CPP"), self.d.net("U2", "CPN"), 1), (self.d.net("U2", "CPVSS"), "GND", 1),
                        ("HP_5V", "GND", 3)):
            found = self.d.between("C", a, b)
            self.assertEqual(len(found), n)
            self.assertGreaterEqual(min(quantity(c.value) for c in found), 1e-6, "TPA6130A2's value")

    def test_response(self):
        out = "Net-(U2-LEFTINM)"
        self.within(self.gain("AUDIO_OUT_1", out, 1e3, U2_INPUT), -3, -1.5, "Full scale reaches U2 at 0.75 Vrms")
        self.within(self.corner("AUDIO_OUT_1", out, 1e3, 1, 1e3, U2_INPUT), 5, 20)
        self.within(self.corner("AUDIO_OUT_1", "HP_SOURCE", 1e3, 1e3, 1e6, U2_INPUT), 40e3, 80e3, "DAC noise")

    def test_supply_filter_damps_the_charge_pump(self):
        self.assertLess(self.gain("+5V", "HP_5V", 400e3), -30, "A bead is only a few ohms at 400 kHz")
        self.assertLess(self.d.resistance("+5V", "HP_5V"), 3, "0.2 V at full scale into 16 Ω")

    def test_detect_switch(self):
        self.nets(J4_5="GND", J4_6="HP_DETECT", A1_23="HP_DETECT", TP1_1="HP_DETECT")


class DaisyPins(Circuit):
    """The firmware's pin map. A change here is a change to amp-firmware."""
    MAP = {"USART1_TX": "DISPLAY_UART_TX", "USART1_RX": "DISPLAY_UART_RX", "AUDIO_IN_1": "AUDIO_IN_1",
           "AUDIO_IN_2": "AUDIO_IN_2", "AUDIO_OUT_1": "AUDIO_OUT_1", "AUDIO_OUT_2": "AUDIO_OUT_2", "I2C1_SCL": "I2C_SCL",
           "I2C1_SDA": "I2C_SDA", "3V3_D": "3V3_D", "AGND": "GND", "DGND": "GND", "VIN": "+5V"}
    BY_NUMBER = {"22": "5V_SENSE", "23": "HP_DETECT", "25": "BATT_SENSE", "26": "SPK_OFF", "27": "HP_SD", "28": "SPK_EN"}

    def test_map(self):
        for pin, net in {**self.MAP, **self.BY_NUMBER}.items():
            self.assertEqual(self.d.net("A1", pin), net, f"A1 {pin}")
        used = {pad for pad, net in self.d["A1"].pins.items() if net}
        self.assertEqual(len(used), len(self.MAP) + len(self.BY_NUMBER) + 1, "A pin the map doesn't know (32 is R30's)")

    def test_i2c(self):
        self.nets(U2_SCL="I2C_SCL", U2_SDA="I2C_SDA")
        self.assertEqual(self.d.net("U2", "~{SD}"), "HP_SD")
        for line in ("I2C_SCL", "I2C_SDA"):
            self.within(self.d.resistance(line, "3V3_D"), 1.1e3, 4.7e3, "400 kHz pull-ups, to the Daisy's own 3.3 V")


class Connectors(Circuit):
    def test_every_signal_contact_on_a_jack_has_an_esd_diode(self):
        for jack in ("J1", "J2", "J4"):
            for pad, net in self.d[jack].pins.items():
                if net and net not in ("GND", "HP_DETECT"):
                    (diode,) = self.d.between("D", net, "GND")
                    self.assertEqual(diode.value, "PESD5V0S1BA", "Bidirectional, so audio's negative half is clean")

    def test_display_uart_survives_a_5v_wire(self):
        self.nets(J3_1="GND", J3_2="UART_TX_CONN", J3_3="UART_RX_CONN")
        self.assertLess(self.d.solve({"UART_RX_CONN": 5.25})["DISPLAY_UART_RX"], 5.0, "PB7 is 5 V tolerant")
        self.assertGreater(self.d.solve({"UART_RX_CONN": 3.3})["DISPLAY_UART_RX"], 0.7 * 3.3)
        self.assertLess(5.25 / self.d.resistance("UART_TX_CONN", "DISPLAY_UART_TX"), 1e-3, "The display's RX clamp: 1 mA")
        self.assertEqual(self.d.solve({"3V3_D": 3.3})["DISPLAY_UART_RX"], 0, "No display reads as a held-low line")
        self.assertEqual([self.d.net("R8", "1"), self.d.net("R8", "2")], ["DISPLAY_UART_TX", "UART_TX_CONN"])
        for line, ohms in (("DISPLAY_UART_TX", "R8"), ("DISPLAY_UART_RX", "R9")):
            (cap,) = self.d.between("C", line, "GND")
            self.assertGreaterEqual(quantity(cap.value), 5e-12, "RF filter")
            rise = 2.2 * self.d.val(ohms) * (quantity(cap.value) + 50e-12)
            self.assertLess(rise, 0.4 / 230400, "230400 baud with 50 pF of wiring")


class AudioPath(Circuit):
    RAILS = {"GND", "VREF", "+5V", "+5V_RAW", "AMP_PVCC", "HP_5V", "3V3_D"}

    def test_every_capacitor_is_c0g(self):
        """Class II ceramics are microphonic and distort with voltage. Walks out from every audio pin and jack."""
        todo = ["AUDIO_IN_1", "AUDIO_IN_2", "AUDIO_OUT_1", "AUDIO_OUT_2", "GTR_TIP", "AUX_TIP", "AUX_RING", "LINE_REF",
                self.d.net("U1", "+"), self.d.net("U2", "LEFTINP"), self.d.net("U2", "RIGHTINP")]
        seen, caps = set(), set()
        while todo:
            net = todo.pop()
            if net in seen or net in self.RAILS:
                continue
            seen.add(net)
            for ref, _ in self.d.on(net):
                p = self.d[ref]
                if p.kind in ("R", "C", "FB"):
                    todo += p.pins.values()
                    caps |= {p} if p.kind == "C" else set()
        self.assertEqual(len(caps), 12, "The walk lost part of the audio path, or a new capacitor joined it")
        for c in caps:
            self.assertRegex(c.fields["MPN"], C0G, c.ref)


C0G = r"^(CL\d\dC|C\d{4}C\d{3}[A-Z]\dG|GRM\w{3}5C)"      # Samsung, KEMET, Murata part numbers

if __name__ == "__main__":
    unittest.main()
