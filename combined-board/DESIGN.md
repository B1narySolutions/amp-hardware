# Combined amp board: design

What the schematic and layout can't show. Circuit values and pins are in the schematic; its notes explain each circuit.

One 85 × 74 mm, 4-layer board with everything except the battery, speaker, touchscreen, on/off switch and Daisy Seed3.
JLCPCB makes the board and solders every part, all on the top side. The Daisy plugs into its two sockets by hand.

## Connections

| Connector | Wire to |
|---|---|
| 12 V IN | Any 12 V pack that can supply 4 A, 5.5 × 2.1 mm plug, center positive. See "Battery" |
| SWITCH | On/off switch. Closed is on, so with no switch fitted, join the two terminals with a wire |
| SPK+ / SPK− | 4 Ω speaker. Neither wire may touch ground |
| DISPLAY | Waveshare ESP32-S3-Touch-LCD-7B, with its SW1 on UART2: 5V to J9 pin 2, GND to J9 pin 1, TX to H3 pin 3, RX to H3 pin 4. Leave H3 pin 1 (3.3 V) unconnected |
| GUITAR, AUX IN, PHONES | 6.35 mm, 3.5 mm and 3.5 mm jacks |
| LINE OUT | 6.35 mm mono cable to a mixer, interface or another amp, or to GUITAR for a loopback test |

## Battery

| J103 | Packs | Switches off | Switches on |
|---|---|---|---|
| Jumper on | 3-cell lithium-ion or lithium-polymer (12.6 V full), the Talentcell included, and 12 V adapters | 9.4 V | 10.2 V |
| No jumper | 4-cell LiFePO4, 12 V lead-acid | 10.8 V | 11.7 V |

- **With no jumper the amp switches off early, never late,** so a lost jumper can't drain a pack too far. JLCPCB fits the
  header; the 2.54 mm jumper cap is bought separately.
- **One setting covers LiFePO4 and lead-acid.** 10.8 V is above the 10.0 V where a LiFePO4 pack's own protection acts
  (Rolls S12-100LFP) and the 9.6 to 10.5 V end of discharge for lead-acid (Yuasa NP7-12, 1 hour to 20 hour rates).
- **Tolerance:** with 1% resistors and the LTC4365's 492.5 to 507.5 mV trip point, the cutoffs fall in 9.1 to 9.8 V and
  10.4 to 11.1 V.
- **The gap before it switches back on** is wider than the LTC4365's own 5%, because a tired pack's voltage climbs back once
  the amp stops. R104 makes it, through the FAULT pin. The same higher voltage applies each time the switch turns on, and
  without the jumper it can be as high as 12.3 V, so a 12 V adapter needs the jumper.
- **Not supported:** 2-cell packs, which are below the cutoff, and 4-cell lithium-ion, because 10.8 V is too low for it.
- **The pack needs its own charger and a fuse or protection circuit** for faults in its own wiring, before F101.

## Requirements
Every part has to answer to one of these. A part that answered to none was deleted (2027-01-01, 151 parts to 113).

| Requirement | Set by |
|---|---|
| One 4-layer board with the audio and power boards' jobs, made and assembled by JLCPCB | Asked for |
| LINE OUT on a 6.35 mm jack, for loopback tests and recording, also with headphones in | Asked for |
| The touchscreen's power and data on one connector, and labeled test points | Asked for |
| Guitar, AUX and headphone jacks, a 4 Ω speaker, battery level, mute with headphones in | rev 2 audio board |
| Any 12 V pack, switched off before it is drained too far | Asked for |
| A reversed plug, a wrong adapter or a shorted wire does no lasting damage | This design |
| No thump at power-up, and silence if the Daisy hangs | rev 2 audio board |

Deleted, and what would bring each back:
- **The 15.7 V limit** on the LTC4365. Everything after Q101 is rated for 25 V or more, so a 24 V adapter does no damage.
- **The LINE OUT buffer.** R322 (1 kΩ) keeps a shorted cable away from the speaker signal, and D306 takes static.
  A mixer's 10 kΩ input loses 0.8 dB. Bring it back for cables longer than about 50 m.
- **The speaker amp's snubbers.** TI lists them as optional (SLOS708 7.3.14). Bring them back if it upsets a radio.
- **The touchscreen's polyfuse.** A shorted wire trips the 5 V converter's own current limit.
- **Transistors that only inverted a signal** (speaker mute, shutdown, headphone detect). The firmware does that now.
- **Second copies:** a 470 µF capacitor, two 5 V filters, and static diodes on pins already rated for it.

## Decisions
- **It needs its own firmware.** See "Firmware requirements".
- **Headphone amp: TPA6130A2,** not rev 2's MAX9722A, which had 74 in stock at nearly five times the price. It sets the volume
  over I2C and starts muted, so it can't pop while the Daisy boots.
- **The 5 V converter is on the board** (LMR33630B, 3 A) and runs at 1.4 MHz, well away from the class D's 400 kHz. At
  light load it slows down once the coil's peak current would fall below 0.69 A (typical, datasheet Table 7.5). With the
  datasheet's 2.2 µH (Table 9-2) that happens below about 0.25 A, calculated. 4.7 µH would raise it to about 0.5 A, and
  the Daisy alone could then pull it close to 400 kHz.
- **`AMP_READY` has two drivers,** the converter's power-good output and the Daisy. Both can only pull it low, which
  shuts the speaker amp down, so the amp runs only when both agree.
- **A speaker amp fault latches** until the firmware pulses `AMP_READY` low or the power is switched off and on: retrying
  automatically would keep pulsing a shorted wire.
- **The touchscreen takes 5 V on its "5V output" header (J9).** On Waveshare's schematic that header is the same net as its
  native USB-C port's VBUS, with no diode or switch between them. D103 keeps a computer on either of its USB ports from
  powering this board. It also leaves the header at about 4.6 V, below USB's 4.75 V minimum, so this board doesn't feed a
  computer that is switched on.
- **J405 is an empty footprint** for a 2 × 8 header, with 3.3 V, ground, I2C and eleven spare Daisy pins. All are 3.3 V only.
- **LINE OUT carries the speaker signal** (`AUDIO_OUT_2`) and has no hardware mute: it plays whenever the Daisy does. In
  `make hwtest`, LINE OUT to GUITAR takes the place of the rev 2 board's J5 to J1 cable, with about the same gain (−3 dB).
- **C302 is C0G and C304 electrolytic** because other ceramic capacitors turn cabinet vibration into noise, and the
  guitar input's gain would make it audible.
- **The size is set by the parts that can't shrink.** The depth is the speaker terminal, filter coils, speaker amp and LINE
  OUT jack in one column. The width is the Daisy, the speaker amp and the 5 V converter side by side.
- **The smaller board runs warmer.** Calculated, not measured: about 30 °C above the air around it with 17 W of steady
  sine into the speaker, where a 100 × 90 mm board would be at about 20 °C. Music averages far less. Give the enclosure
  some airflow, and feel U201 and U102 on the first long test.
- **The guitar input, up to its buffer, stays over 25 mm from every switching node,** across an unbroken ground plane.
- **Layers:** signals and power on top, an unbroken ground plane under it, then a plane split into VBAT, +5V, +5VA and
  ground, then ground with a few signals.
- **`silk_edge_clearance` is ignored:** the connectors' outlines run past the board edge, and JLC trims them.
- **LTC4365 pads sit 0.15 mm apart** in its standard footprint; `combined-board.kicad_dru` allows that part only.

## Firmware requirements
amp-firmware's `BOARD=combined` build does all of this. Pins 14, 15, 22 and 25 match the rev 2 audio board's.
- **Without +5V** (`5V_SENSE`, pin 22), hold pins 26, 27 and 28 low: a high level would feed the unpowered amps.
- **Headphones:** `HP_SD` (pin 27) low at start. Once +5V is good, drive it high, wait 5 ms, then turn U302 on over
  I2C (pins 12 and 13, address 0x60) and ramp the volume up. Shutdown clears its registers. It inverts the signal.
- **Headphone detect:** `HP_DETECT` (pin 23) high is plugged in. No pull in the pin.
- **Speaker mute:** `SPK_MUTE` (pin 28) high is muted, which is also where it sits while the Daisy boots.
- **Speaker amp:** `AMP_READY` (pin 26) is an open-drain output. Released is on, low is off. Never drive it high: the
  converter pulls it low. `AMP_FAULT_N` (pin 32) low is a fault, and needs the pin's pull-up. Show it, mute, and pulse
  `AMP_READY` only when the user asks.
- **Speaker level:** rev 2's cap, 5 dB below full scale, gives about 7 W here. About 17 W is there on a full pack, so set
  the cap from `BATT_SENSE` (pin 25).

## Open items
- **Nothing here has been built or measured.** Check the first board with a current-limited supply before the battery.
- **The Daisy's USB-C faces the left edge,** and the enclosure isn't designed yet, so this board sets the jack positions.
- **The 3D models named `standin` are simple shapes** drawn for this board: J101, J301–J304, F101 and the Daisy. Their
  plan outlines follow the footprints, but heights and the jacks' axis heights are estimates. Take panel hole heights
  from the real parts or the datasheet drawings.
- **SJ1-3535NG, the headphone jack, has the least stock** (40 on 2027-01-01). Buy it early if the order waits.

## First power-up
1. Daisy, speaker and touchscreen unplugged. J103 jumper on, switch terminals joined, 12 V at a 0.3 A limit.
2. TP101 (BATTERY 12V) reads the supply voltage, TP102 (MAIN 5V) 5.0 V ± 0.1 V, TP103 (ANALOG 5V) the same. Clip the
   meter's black lead to TP104 (GND). The green light is on.
3. Lower the supply slowly: TP101 drops to 0 V near 9.4 V. Raise it: back near 10.2 V. Without the jumper, 10.8 V and
   11.7 V.
4. Power off, plug in the Daisy with its USB end at the left edge, power on, then run `make hwtest BOARD=combined` in
   amp-firmware's `seed/`. It checks the supply, and with each loopback cable the jacks and headphone detect.
5. Add headphones, the touchscreen, and the speaker last, at low volume.

## Ordering
`make combined-order BOARDS=5` checks the schematic and board, writes the Gerbers (zip), BOM and CPL to `fab/`, then
checks that JLCPCB has every part in stock for that many boards. Off a Mac, add `KICAD_CLI=kicad-cli`.

- 4 layers, 1.6 mm, stackup JLC04161H-7628, assembly on the top side, through-hole parts included.
- `jlc-offsets.csv` turns KiCad's part positions into JLC's, worked out by matching pads against EasyEDA's footprint for
  each part number. J102, J302 and J404 have no EasyEDA footprint, so theirs copy a sibling part's.
- In JLC's preview, check every connector's position and the direction of the chips, D102 and the round capacitors.
