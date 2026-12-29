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
- **It needs new firmware for the headphones and speaker level.** Pins 14–19, 22, 23, 25 and 28 keep the rev 2 audio
  board's jobs and scaling, so the rest of that firmware carries over. See "Firmware requirements".
- **Headphone amp: TPA6130A2,** not rev 2's MAX9722A, which had 74 in stock at nearly five times the price. It sets the volume
  over I2C and starts muted, so it can't pop while the Daisy boots.
- **The battery switches off at 9.4 V and back on at 9.9 V** (LTC4365), so the pack isn't run flat. The 1 µF on that
  divider has a 53 ms time constant, so a bass note's voltage dip doesn't trip it. Above 15.7 V, or reversed, the input
  stays off.
- **The 5 V converter is on the board** (LMR33630B, 3 A) and runs at 1.4 MHz, well away from the class D's 400 kHz. At
  light load it slows down once the coil's peak current would fall below 0.69 A (typical, datasheet Table 7.5). With the
  datasheet's 2.2 µH (Table 9-2) that happens below about 0.25 A, calculated. 4.7 µH would raise it to about 0.5 A, and
  the Daisy alone could then pull it close to 400 kHz.
- **A speaker amp fault latches** until the firmware pulses `SPK_OFF` or the power is switched off and on: retrying
  automatically would keep pulsing a shorted wire.
- **Each supply goes to one place:** the class D takes the battery directly; the analog parts, the Daisy and the
  touchscreen each have their own filtered or fused 5 V branch.
- **The touchscreen takes 5 V on its "5V output" header (J9).** On Waveshare's schematic that header is the same net as its
  native USB-C port's VBUS, with no diode or switch between them. D103 keeps a computer on either of its USB ports from
  powering this board. It also leaves the header at about 4.6 V, below USB's 4.75 V minimum, so this board doesn't feed a
  computer that is switched on.
- **J405 is an empty footprint** for a 2 × 8 header, with 3.3 V, ground, I2C and eleven spare Daisy pins. All are 3.3 V only.
- **LINE OUT carries the speaker signal** (`AUDIO_OUT_2`) through its own buffer, so a short on the cable doesn't reach the
  Daisy or the speaker. It has no hardware mute: it plays whenever the Daisy does. In `make hwtest`, LINE OUT to GUITAR
  takes the place of the rev 2 board's J5 to J1 cable, with about the same gain (−3 dB).
- **Layers:** signals and power on top, an unbroken ground plane under it, then a plane split into VBAT, +5V, +5VA and
  ground, then ground with a few signals.
- **`silk_edge_clearance` is ignored:** the connectors' outlines run past the board edge, and JLC trims them.
- **LTC4365 pads sit 0.15 mm apart** in its standard footprint; `combined-board.kicad_dru` allows that part only.

## Firmware requirements
`amp-board/DESIGN.md` describes the same parts on the same pins in more detail.
- **Headphones:** `HP_SD` (pin 27) low at start. Once `5V_SENSE` is good, drive it high, wait 5 ms, then turn U302 on over
  I2C (pins 12 and 13, address 0x60) and ramp the volume up. Shutdown clears its registers. It inverts the signal.
- **Speaker amp:** `SPK_OFF` (pin 26) low is on. Mute with `SPK_EN` before raising it. `AMP_FAULT_N` (pin 32) low is a
  fault: show it, and pulse `SPK_OFF` only when the user asks.
- **Speaker level:** rev 2's cap, 5 dB below full scale, gives about 7 W here. About 17 W is there on a full pack, so set
  the cap from `BATT_SENSE`.

## Open items
- **Nothing here has been built or measured.** Check the first board with a current-limited supply before the battery.
- **The Daisy's USB-C faces the left edge,** and the enclosure isn't designed yet, so this board sets the jack positions.
- **The 3D models named `standin` are simple shapes** drawn for this board: J101, J301–J304, F101 and the Daisy. Their
  plan outlines follow the footprints, but heights and the jacks' axis heights are estimates. Take panel hole heights
  from the real parts or the datasheet drawings.
- **SJ1-3535NG had the least stock** (43 on 2026-12-29).

## First power-up
1. Daisy, speaker and touchscreen unplugged. 12 V at a 0.3 A limit, switch terminals joined.
2. TP101 (BATTERY 12V) reads the supply voltage, TP102 (MAIN 5V) 5.0 V ± 0.1 V, TP103 (ANALOG 5V) the same. Clip the
   meter's black lead to TP104 (GND). The green light is on.
3. Lower the supply slowly: TP101 drops out near 9.4 V. Raise it: back near 9.9 V.
4. Power off, plug in the Daisy with its USB end at the left edge, power on, then run the firmware's hardware tests.
5. Add headphones, the touchscreen, and the speaker last, at low volume.

## Ordering
`KICAD_CLI=kicad-cli python3 export.py` checks the schematic and board, then writes the Gerbers (zip), BOM and CPL to
`fab/`. On a Mac, leave out `KICAD_CLI`.

- 4 layers, 1.6 mm, stackup JLC04161H-7628, assembly on the top side, through-hole parts included.
- `jlc-offsets.csv` turns KiCad's part positions into JLC's, worked out by matching pads against EasyEDA's footprint for
  each part number. J102, J302 and J404 have no EasyEDA footprint, so theirs copy a sibling part's.
- In JLC's preview, check every connector's position and the direction of the chips, D102 and the round capacitors.
