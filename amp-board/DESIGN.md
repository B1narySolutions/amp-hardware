# Amp board: design

What the schematic, the layout and `checks/` can't show: reasons, limits found in datasheets, decisions and open
questions. Circuit values, pins and calculated levels are in the schematic, and `make check` holds them to what the
circuit needs. Write the design as it stands, not its history.

Sheet 1 (`amp-board.kicad_sch`) is the audio circuit. Sheet 2 (`power.kicad_sch`) is the battery input, 5 V
distribution and speaker amp, first designed by William Anderson as a separate board. The 5 V buck, a DFR0571 module,
stays off the board. Volume, tone and mute come from the touchscreen, so the board has no pots.

## Why the circuits are this way

### Guitar and AUX inputs
- **RF filtering at J1** is there for the display's ESP32: its Wi-Fi bursts would be rectified by U1 into a buzz.
- **Passive pickups only:** the Daisy's full scale is 3.9 Vpp at J1, 12 dB above a hard strum.
- **R20** limits the current into the Daisy if U1 exceeds the input's ±1.8 V absolute maximum (Seed3 datasheet, Table 1).

### Speaker send and mute
- **A hung Daisy can loop its last audio buffer at full level,** so every output must go silent when audio stops. The
  firmware feeds the STM32's watchdog (IWDG) only from the audio callback. If that stops, the chip resets, its pins float,
  Q2 lets `SPK_MUTE` rise and R34 shuts U2 down. The codec powers down without clocks, but not while a DMA loops a stale
  buffer.

### Battery and 5 V
- **The battery** is a Talentcell power bank's 12 V output, assumed 9.0 V empty to 12.6 V full: the listing doesn't say.
- **F101** is rated 125 V DC, 2 kA interrupting, melting I²t 16.9 A²s against an estimated 0.2 A²s inrush (0683G
  datasheet).
- **`+5V` has to stay within 4.75–5.25 V.** Q102 and FB101 drop 45 mV, so the DFR0571 may give 4.85 V at the least.
- **The DFR0571** (DFRobot datasheet, 2018-08-07) names no continuous rating and no short-circuit, overcurrent or reverse
  protection, so the design counts on none. The board draws about 0.75 A from it. Its two grounds are one node.
- **The bead bypass and bulk jumpers (JP101–JP104)** are experiments for bring-up.
- **AM0–AM2 low put U101 at 400 kHz,** near U2's charge pump. If a steady tone shows up with no signal, cut one of
  JP106–JP108 to move it.

### Running from USB alone
USB doesn't drive the Daisy's VIN pin (Seed3 datasheet, Figure 1.0). So with USB in and the battery off, the Daisy runs
while `+5V`, `+5V_RAW` and PVCC are at 0 V, and any pin that is high or carries audio drives an unpowered part.
- **U101's inputs** are rated −0.3 V (SLOS708G, 6.1), so the firmware keeps `AUDIO_OUT_2` silent while `+5V` is off. U2's
  inputs tolerate full-scale audio unpowered.

## What each connector can see
The outside world the board is designed for. Misuse may stop the board working, but must not damage it.

| Pin | Normal | Misuse that must not damage anything |
|---|---|---|
| J101 (12 V jack) | 9.0–12.6 V | Reversed; a 19–24 V adapter |
| J106 (to the DFR0571's input) | The module's keyed cable | A cable crimped backwards shorts the battery through the module: F101 stops it, the module may not survive (accepted) |
| J107 (from the DFR0571's output) | 5.0 V ± 0.1 V | Its wires swapped short the module's output (accepted). A reversed bench supply: Q102 blocks. Swapped with J105's pair: still works |
| J105 (display 5 V) | Up to 0.5 A | Shorted: limited only by the DFR0571 |
| J102 (speaker) | A 4 Ω speaker, bridged: neither wire grounded | Shorted, or one wire to GND: U101 latches off |
| J3.2 TX | The display's RX, clamped to −0.5…3.8 V, 1 mA at most | A 5 V wire |
| J3.3 RX | The display's TX, 3.3 V logic | A 5 V wire |
| J1 tip (guitar) | Passive pickups, 1.5 V peak | An 18 V boost pedal, 9 V peak from 1 kΩ |
| J2 tip/ring (AUX) | A 2 Vrms laptop | Pro line out, ±5 V from 10 Ω (see "Open items") |
| J4 tip/ring | Headphones, 16 Ω or more | — |

Power states: on; Daisy out; USB only; off while a guitar or phone still plays; reversed.

## Firmware requirements
- **IWDG:** start it early in boot, 10 ms timeout, fed **only** from the audio callback, never from the main loop.
- **Outputs:** speaker on output 2, headphones on output 1. Start at digital silence and ramp up. End the chain with a
  limiter and a NaN/Inf guard. Cap the speaker 5 dB below full scale: full scale is 9.7 Vrms at U101's output, which
  clips on the battery.
- **`SPK_EN` (pin 28):** low at start; high after the first audio callback; low while headphones are in.
- **`HP_DETECT` (pin 23):** internal pull-up on, debounced, **low = headphones in**. Going in: ramp `AUDIO_OUT_2` down,
  then `SPK_EN` low. Coming out: `SPK_EN` high, then ramp up.
- **`SPK_OFF` (pin 26):** low at start. To shut U101 down, take `SPK_EN` low, wait 20 ms, then `SPK_OFF` high. To restart,
  `SPK_OFF` low, wait 200 ms (the 20 ms reset, then C108/C109 charging) and only then `SPK_EN` high.
- **`5V_SENSE` (pin 22):** longest ADC sample time (a 50k source, no capacitor). Before starting audio, require more than
  2.35 V for 10 ms. While running, sample it every block: below 2.2 V, write silence from that block on and drive `HP_SD`
  low until the start condition is met again. This applies on USB alone too.
- **U2 (I2C1, address 0x60):** `HP_SD` (pin 27) low at start. Once `5V_SENSE` is good, drive it high, wait 5 ms, write
  register 1 = 0xC0 and register 2 = the volume with the mute bits clear, ramping from a low word. Shutdown clears the
  registers. Volume word ≤ 0x35 until TEST_PLAN 8.6. Mute before changing modes and before `HP_SD` low. If a write gets
  no ACK, keep `HP_SD` low and report it. U2 inverts.
- **`AMP_FAULTZ` (pin 32):** an input with no pull, **low = speaker amp fault**, valid once `+5V` has been good for 50 ms.
  On a fault: mute the speaker send, `SPK_EN` low, show it on the display. Clear it only when the user asks: `SPK_OFF`
  high for 100 ms, then the restart above. Never retry on its own. Never set pin 32 as an output.
- **`BATT_SENSE` (pin 25):** VBAT = 11 × V(pin 25). Warn when low.
- **Display UART:** 230400 baud or less (10k in series with the line's capacitance); PB7's pull-up off; a line held low is
  "no display"; restart reception after a framing error.
- **AUX:** mix `AUDIO_IN_2` in after the amp model and cabinet EQ, with up to 22 dB of make-up gain, set by the
  display's AUX volume. The default is about 18 dB, where a 2 Vrms source just reaches full scale.
- **Settings:** save when they change (debounced), not at shutdown. The power switch can cut the power at any time.

## Decisions
Accepted by the user.
- **Never 5 V alone on J107: bench supply on J101 only.** With PVCC at 0 V and 5 V on `+5V_RAW`, D102 and D103 charge PVCC
  through R107–R110 to about 4.5 V, U101's minimum supply, with SDZ high, and it may start and stop.
- **FAULTZ latches** until a power cycle, JP105 or `SPK_OFF`: an automatic retry would pulse a shorted speaker wire.
- **`SPK_OFF` defaults to enabled,** so a Daisy that never drives pin 26 still gets a working speaker. It saves 20 mA with
  headphones in and lets the display clear a fault.
- **J106 is a keyed JST XH header:** with two identical screw terminals side by side, a swap could put 12 V on `+5V`.
- **Vias in U2's and U101's exposed pads** may wick solder; ask JLC to plug or tent them if the order offers it.
- **The VBAT branch to J106 runs on In2** (0.5 oz): it carries only the DFR0571's current.
- **0.8 mm silkscreen text** where space is short (JLC recommends 1.0 mm).
- **Solid ground pads on U101, C110 and U2:** no room for thermal spokes, and the ICs are reflowed.
- **Order without waiting for the legacy boards (2026-11-10).** The cost is a possible respin if they turn up a fault in a
  shared circuit.

## Open items
- **The Daisy outputs' DC level** is probably 0 V (Seed3 Figure 3.9), not confirmed. If TEST_PLAN 6.16 finds DC and the
  speaker clicks, put 10 µF in series between C16 and `LINE_OUT`.
- **AUX at pro line level with the board off** reaches the unpowered codec at ±0.4 V, past its rating, with 0.3 mA. R5 at
  330 Ω fixes it for 3 dB less level.
- **No low-battery cutoff.** The pack's protection or the DFR0571's dropout ends it. Measure the pack's real range.
- **Q2's gate drive:** 3.3 V against a 2.1 V maximum threshold, from a distributor's listing. TEST_PLAN 6.9 records it.
- **Headphones into 16 Ω:** check clipping before raising the cap above 0x35 (TEST_PLAN 8.6).
- **Mechanical:** no enclosure drawing yet. The Seed3's USB-C overhangs the rear edge by 1.55 mm; the NRJ4HF's nut needs a
  front panel under 3 mm; hold the Daisy in its sockets against vibration.
- **3D models:** J101 and L101/L102 have none.

## Layout
- The Daisy stands upright in the middle: audio on its left and in front, the battery entry along the rear edge, the
  class D at the right. The battery-to-speaker current loop never passes under the Daisy or the audio side, and display
  current never flows in the audio's 5 V branch.
- **U2's inputs are the closest audio to the class D** because the left column is full. TEST_PLAN stage 7 checks the noise.
- **Around the Daisy's USB end** its pins fill all four layers, so each supply crossing there uses its own: `+5V` on F.Cu,
  the VBAT branch on In2, `+5V_RAW` on B.Cu. The module stands 8 mm off the board, so tracks, but no parts, run under it.

## Ordering
- On JLC's page choose the JLC04161H-7628 stackup, ENIG, and black mask. Check every polarised part in JLC's preview.
- JLC places the SMD parts. The through-hole parts and F101 are soldered by hand from the DigiKey order.
