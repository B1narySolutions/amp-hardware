# Combined amp board: design

What the schematic and layout can't show. Circuit values and pins are in the schematic; its notes explain each circuit.

One 100 × 90 mm, 4-layer board with everything except the battery, speaker, touchscreen, on/off switch and Daisy Seed3.
JLCPCB makes the board and solders every part, all on the top side. The Daisy plugs into its two sockets by hand.

## Connections

| Connector | Wire to |
|---|---|
| 12 V IN | Talentcell pack's 12 V output, 5.5 × 2.1 mm plug, center positive |
| SWITCH | On/off switch. Closed is on, so with no switch fitted, join the two terminals with a wire |
| SPK+ / SPK− | 4 Ω speaker. Neither wire may touch ground |
| DISPLAY | Waveshare ESP32-S3-Touch-LCD-7B, with its SW1 on UART2: 5V to J9 pin 2, GND to J9 pin 1, TX to H3 pin 3, RX to H3 pin 4. Leave H3 pin 1 (3.3 V) unconnected |
| GUITAR, AUX IN, PHONES | 6.35 mm, 3.5 mm and 3.5 mm jacks |
| LINE OUT | 6.35 mm mono cable to a mixer, interface or another amp, or to GUITAR for a loopback test |

## Decisions
- **The rev 2 audio board's firmware runs unchanged:** pins 14–19, 22, 23, 25 and 28 have the same jobs and scaling.
  Pins 26 (`HP_MUTE`) and 27 (`AMP_FAULT_N`) are new and optional.
- **The battery switches off at 9.4 V and back on at 9.9 V** (LTC4365), so the pack isn't run flat. The 1 µF on that
  divider has a 53 ms time constant, so a bass note's voltage dip doesn't trip it. Above 15.7 V, or reversed, the input
  stays off.
- **The 5 V converter is on the board** (LMR33630B, 3 A). It runs at 1.4 MHz, well away from the class D's 400 kHz.
  4.7 µH gives 0.44 A of ripple, 15% of its rating.
- **A speaker amp fault latches** until the power is switched off and on: retrying would keep pulsing a shorted wire.
- **Each supply goes to one place:** the class D takes the battery directly; the analog parts, the Daisy and the
  touchscreen each have their own filtered or fused 5 V branch.
- **The touchscreen takes 5 V on its "5V output" header (J9).** On Waveshare's schematic that header is the same net as its
  native USB-C port's VBUS, with no diode or switch between them. So never plug that port into a computer while DISPLAY is
  wired: the two supplies would fight. Its USB-to-UART port has an ideal diode (Q10) that keeps this board's 5 V out of the
  computer, but the computer can still power this board's 5 V, so unwire DISPLAY's 5V before using that port too.
- **LINE OUT carries the speaker signal** (`AUDIO_OUT_2`) through its own buffer, so a short on the cable doesn't reach the
  Daisy or the speaker. It has no hardware mute: it plays whenever the Daisy does. In `make hwtest`, LINE OUT to GUITAR
  takes the place of the rev 2 board's J5 to J1 cable, with about the same gain (−3 dB).
- **Layers:** signals and power on top, an unbroken ground plane under it, then a plane split into VBAT, +5V, +5VA and
  ground, then ground with a few signals.
- **`silk_edge_clearance` is ignored:** the connectors' outlines run past the board edge, and JLC trims them.
- **LTC4365 pads sit 0.15 mm apart** in its standard footprint; `combined-board.kicad_dru` allows that part only.

## Open items
- **Nothing here has been built or measured.** Check the first board with a current-limited supply before the battery.
- **The Daisy's USB-C faces the left edge,** and the enclosure isn't designed yet, so this board sets the jack positions.
- **The 3D models named `standin` are simple shapes** drawn for this board: J101, J301–J304, F101 and the Daisy. Their
  plan outlines follow the footprints, but heights and the jacks' axis heights are estimates. Take panel hole heights
  from the real parts or the datasheet drawings.
- **MAX9722AEUE+ and SJ1-3535NG had the least stock** (74 and 43 on 2026-12-29).

## First power-up
1. Daisy, speaker and touchscreen unplugged. 12 V at a 0.3 A limit, switch terminals joined.
2. TP101 (BATTERY 12V) reads the supply voltage, TP102 (MAIN 5V) 5.0 V ± 0.1 V, TP103 (ANALOG 5V) the same. Clip the
   meter's black lead to TP104 (GND). The green light is on.
3. Lower the supply slowly: TP101 drops out near 9.4 V. Raise it: back near 9.9 V.
4. Power off, plug in the Daisy with its USB end at the left edge, power on, then run the rev 2 firmware's hardware tests.
5. Add headphones, the touchscreen, and the speaker last, at low volume.

## Ordering
`KICAD_CLI=kicad-cli python3 export.py` checks the schematic and board, then writes the Gerbers (zip), BOM and CPL to
`fab/`. On a Mac, leave out `KICAD_CLI`.

- 4 layers, 1.6 mm, stackup JLC04161H-7628, assembly on the top side, through-hole parts included.
- `jlc-offsets.csv` turns KiCad's part positions into JLC's, worked out by matching pads against EasyEDA's footprint for
  each part number. J102, J302 and J404 have no EasyEDA footprint, so theirs copy a sibling part's.
- In JLC's preview, check every connector's position and the direction of the chips, D102 and the round capacitors.
