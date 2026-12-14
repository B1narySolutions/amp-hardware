# Amp board: bring-up and test plan

For one assembled amp board, built from the order whose git tag is recorded in the log. Work through the stages in order
and stop at the first failure: each stage assumes the one before it passed. Record results in the log at the end, one copy
per board.

`1.4` → a step. A name in a table such as `R107.2` is a pad (part, pad number); `A1.n` is Daisy pin n, probed in the sockets
while the Daisy is out. `make points NET=AMP_PG` lists where else a net can be probed, and
`make diagnose READ="1.4=3.3k 2.4=3V"` lists the assembly faults that explain the readings you got.
`make check` holds every reading in backticked form to the schematic.

## Powering rule: 12 V on J101, never 5 V alone on J107

Every powered stage runs from a current-limited 12 V bench supply on J101 (centre positive), with the DFR0571 wired to J106
and J107 as in use. The reason is in DESIGN.md, "Decisions". The same applies to anything else that could lift `+5V_RAW`
while the battery is off:
- **R105** stays fitted whenever U101 is. Without it PVCC sits at 0 V while `+5V_RAW` is up.
- **The Daisy on USB:** step 5.0 confirms that its USB doesn't drive VIN before USB is used with the battery off.
- **The display:** if it has a USB port of its own, don't plug it into a computer while it is wired to J105 and the
  battery is off.
- **Jumpers:** change JP101–JP104 only with the power off. JP105 is shorted live on purpose in 3C.8 and 4C.7.

Bring up with JP101–JP105 open.

## Equipment

- Bench supply, 0–15 V, 2.5 A, whose limit holds at 20 mA, on a 5.5 × 2.1 mm barrel plug with its two wires free to swap
- A second, floating supply channel, 0–6 V, limit 10 mA
- DMM with diode mode; oscilloscope, 4 channels, with A − B math; signal generator (sine 20 Hz – 20 kHz, 2 Vpp)
- 4 Ω 25 W dummy load; 32 Ω and 16 Ω loads, one per headphone channel; a 47 Ω 1 W resistor; two 1 kΩ resistors
- The DFR0571 and its cables, the panel switch on SW101 (or a wire link), four 2.54 mm shunts
- A 3.3 V I2C master and a 3.3 V USB-serial adapter; a USB cable for the Daisy
- ¼" mono cable, 3.5 mm TRS cable, TS plug, headphones, the display, a 4 Ω speaker (Jensen MOD10-50 or Skar FSX10-4), an
  audio interface and a microphone
- Magnifier, flux, solder wick, hot air for U101's exposed pad

## Stage 0: Visual inspection (unpowered, no Daisy, no DFR0571)

| # | Check | Pass criteria |
|---|---|---|
| 0.1 | Every joint under magnification | No bridges, no cold joints, no solder balls. U101 pins 15–16 (SYNC to GND) can only be checked by eye |
| 0.2 | Pin 1 of U1, U2, U101, U103 | Matches the silkscreen. A rotated U101 can't be found by resistance |
| 0.3 | U101's exposed pad | Solder visible in the back-side mask opening and its vias |
| 0.4 | Polarised parts | Cathode bands and `+` marks match the silkscreen. C111 and C112 backwards fail at first power |
| 0.5 | Look-alikes | Q102 is the AO3401A, Q2 and Q103 are 2N7002. FB1's tape says BLM18HG601. Unmarked capacitors come straight from their tapes |
| 0.6 | F101 | Flat on its pads, both ends filleted |
| 0.7 | Connectors and sockets | Seated flat; wire openings face the board edge; the Daisy inserts with its USB connector at the rear |
| 0.8 | JP106–JP108 (back, left of U101) | Bridged in copper, none cut |

## Stage 1: Unpowered meter readings (no Daisy, no DFR0571)

Nothing on any terminal, switch off, every shunt off. DMM red lead on the first point, black on the second; let capacitors
charge (a minute or two on TP101). `diode` is diode mode: 0.1–0.8 V, and open with the leads swapped.

The readings are the resistor network with every IC open. A real board can read lower where an unpowered IC conducts, but
never below 100 Ω where the table says `open`. Together they find every single open, short, bridge, swap or wrong resistor
that a meter can. **Don't power a board that fails any of them.**

**Supplies**

| # | Red → black | Reads |
|---|---|---|
| 1.1 | `TP101.1` → `GND` | 110 kΩ |
| 1.2 | `TP101.1` → `TP103.1` | < 1 Ω |
| 1.3 | `TP103.1` → `C115.1` | 10 Ω |
| 1.4 | `A1.39` → `GND` | 10 kΩ |
| 1.5 | `TP106.1` → `J105.1` | < 1 Ω |
| 1.6 | `C12.1` → `C5.1` | 2.2 Ω |
| 1.7 | `JP105.1` → `GND` | 20 kΩ |
| 1.8 | `C124.1` → `GND` | 22.2 kΩ |
| 1.9 | `TP104.1` → `TP109.1` | 17.9 kΩ |
| 1.10 | `C124.1` → `R107.2` | 2.2 kΩ |
| 1.11 | `TP104.1` → `R110.1` | 2.16 kΩ |

**Battery entry**

| # | Red → black | Reads |
|---|---|---|
| 1.12 | `J101.1` → `SW101.1` | < 1 Ω |
| 1.13 | `SW101.2` → `TP101.1` | diode |
| 1.14 | `R101.1` → `TP101.1` | diode |
| 1.15 | `GND` → `R101.1` | 10 kΩ |
| 1.16 | `R101.1` → `SW101.2` | open |
| 1.17 | `J106.1` → `TP101.1` | < 1 Ω |
| 1.18 | `J107.1` → `TP106.1` | diode |
| 1.19 | `J107.1` → `GND` | open |

**Clamps and switches**

| # | Red → black | Reads |
|---|---|---|
| 1.20 | `TP104.1` → `TP103.1` | diode |
| 1.21 | `C124.1` → `TP103.1` | diode |
| 1.22 | `GND` → `R107.2` | diode |
| 1.23 | `GND` → `JP105.1` | diode |

**Guitar and AUX inputs**

| # | Red → black | Reads |
|---|---|---|
| 1.24 | `J1.T` → `GND` | open |
| 1.25 | `U1.3` → `C2.2` | 1 kΩ |
| 1.26 | `U1.3` → `GND` | 1.01 MΩ |
| 1.27 | `A1.16` → `U1.1` | 470 Ω |
| 1.28 | `A1.16` → `GND` | open |
| 1.29 | `J2.3` → `J2.2` | 20 kΩ |
| 1.30 | `A1.17` → `GND` | 470 Ω |

**Headphone amp**

| # | Red → black | Reads |
|---|---|---|
| 1.31 | `A1.18` → `C9.1` | 3.3 kΩ |
| 1.32 | `C9.1` → `C10.2` | open |
| 1.33 | `C9.1` → `C11.2` | open |
| 1.34 | `C10.2` → `C22.2` | open |
| 1.35 | `C22.2` → `GND` | open |
| 1.36 | `C11.2` → `C23.2` | open |
| 1.37 | `C23.2` → `GND` | open |
| 1.38 | `A1.27` → `C11.2` | open |
| 1.39 | `C13.1` → `C13.2` | open |
| 1.40 | `C13.1` → `GND` | open |
| 1.41 | `C13.2` → `C14.1` | open |
| 1.42 | `C14.1` → `GND` | open |
| 1.43 | `J4.3` → `C14.1` | open |
| 1.44 | `J4.3` → `GND` | open |
| 1.45 | `J4.2` → `GND` | open |
| 1.46 | `J4.3` → `J4.2` | open |

**Daisy pins and display**

| # | Red → black | Reads |
|---|---|---|
| 1.47 | `A1.38` → `GND` | open |
| 1.48 | `A1.12` → `A1.38` | 2.2 kΩ |
| 1.49 | `A1.12` → `A1.13` | 4.4 kΩ |
| 1.50 | `A1.13` → `A1.14` | open |
| 1.51 | `A1.27` → `GND` | 100 kΩ |
| 1.52 | `A1.28` → `GND` | 100 kΩ |
| 1.53 | `A1.26` → `GND` | 100 kΩ |
| 1.54 | `A1.22` → `GND` | 52.5 kΩ |
| 1.55 | `A1.25` → `GND` | 10 kΩ |
| 1.56 | `A1.32` → `TP109.1` | 1 kΩ |
| 1.57 | `TP1.1` → `GND` | open |
| 1.58 | `TP1.1` → `A1.23` | < 1 Ω |
| 1.59 | `A1.17` → `A1.18` | open |
| 1.60 | `J3.2` → `A1.14` | 10 kΩ |
| 1.61 | `J3.2` → `GND` | open |
| 1.62 | `J3.3` → `A1.15` | 10 kΩ |
| 1.63 | `J3.3` → `GND` | 110 kΩ |

**Speaker send and speaker amp**

| # | Red → black | Reads |
|---|---|---|
| 1.64 | `C108.1` → `A1.19` | 1 kΩ |
| 1.65 | `C108.1` → `GND` | 100 kΩ |
| 1.66 | `C109.1` → `GND` | 1 kΩ |
| 1.67 | `C109.1` → `C109.2` | open |
| 1.68 | `TP109.1` → `C108.2` | open |
| 1.69 | `C108.2` → `C109.2` | open |
| 1.70 | `C109.2` → `C110.1` | open |
| 1.71 | `C110.1` → `R104.1` | open |
| 1.72 | `R104.1` → `GND` | 5.6 kΩ |
| 1.73 | `TP103.1` → `C120.1` | open |
| 1.74 | `TP103.1` → `C117.1` | open |
| 1.75 | `C117.1` → `C117.2` | open |
| 1.76 | `C118.1` → `C118.2` | open |
| 1.77 | `C119.1` → `C119.2` | open |
| 1.78 | `C120.1` → `C120.2` | open |
| 1.79 | `C118.1` → `GND` | open |
| 1.80 | `C119.1` → `GND` | open |
| 1.81 | `J102.2` → `L101.1` | < 1 Ω |
| 1.82 | `J102.1` → `L102.1` | < 1 Ω |
| 1.83 | `J102.1` → `J102.2` | open |
| 1.84 | `J102.1` → `GND` | open |
| 1.85 | `J102.2` → `GND` | open |

**With a plug or the switch**

| # | Do | Reads |
|---|---|---|
| 1.86 | J1 empty: C2 pad 1 → GND. Then plug in a cable: J1 tip → GND | < 1 Ω, then open |
| 1.87 | Plug in J4: TP1 → GND; plug's tip and ring → D4 and D5 pad 2 | < 1 Ω each |
| 1.88 | SW101 pin 1 → pin 2, switch off, then on | Open, then < 1 Ω |

## Stage 2: Battery side, DFR0571 disconnected

Nothing on J106 or J107, no display, no load on J102. U101 stays in shutdown. 12.0 V on J101, limit **20 mA**.

| # | Point | Reads |
|---|---|---|
| 2.1 | `TP101` | 12 V |
| 2.2 | `TP103` | 12 V |
| 2.3 | `C115.1` | 12 V |
| 2.4 | `A1.25` | 1.09 V |
| 2.5 | `R101.1` | 0 V |
| 2.6 | `TP106` | 0 V |
| 2.7 | `A1.39` | 0 V |
| 2.8 | `TP104` | 0 V |
| 2.9 | `C124.1` | 0 V |
| 2.10 | `TP109` | 0 V |

| # | Do | Expect |
|---|---|---|
| 2.11 | Supply current | < 1 mA. Stop if it hits the limit |
| 2.12 | J102.1 and J102.2 on the scope | No switching |
| 2.13 | Set 9.0 V, then 12.6 V | A1.25 follows at TP101 / 11, ±1.8 %; TP101 within 10 mV of the supply |
| 2.14 | Feel every part after 2 min | Nothing warm |
| 2.15 | **Reverse polarity at J101:** supply off, swap its wires, 12.0 V, limit 20 mA, switch on | 0 mA, TP101 at 0 V. Restore the polarity and repeat 2.1 |
| 2.16 | **Reverse 5 V on J107 (Q102):** keep 12.0 V on J101. The floating supply at 5.0 V, limit 10 mA: + to J107.2, − to J107.1. Don't use the DFR0571: its grounds are one node | 0 mA from it; TP106 within 50 mV of 0 V. Remove it at once if not |

## Stage 3: The DFR0571 and the 5 V rails, Daisy removed

**3A. The DFR0571 on its own (off the board)**

| # | Do | Expect |
|---|---|---|
| 3A.1 | 12.0 V into its input, limit 50 mA, output open | 4.90–5.10 V out. Above 5.25 V: don't connect it |
| 3A.2 | Repeat at 9.0 V and 12.6 V, then with 47 Ω on the output | 4.90–5.10 V each time |
| 3A.3 | Make its input cable: cut the lead (X104) in half and crimp it into the housing (X103), VIN+ in position 1. Mark VIN+: both wires are black. Check it unpowered, then the module's output polarity with it powered | Housing position 1 → module VIN+ and position 2 → module GND, < 1 Ω. Position 1 on GND is crimped backwards: fix it before it goes near J106 |

**3B. On the board, U101 held in shutdown**

Nothing on J105, J3 or J102. Put a shunt on JP105: it holds U101 in shutdown.

| # | Do | Expect |
|---|---|---|
| 3B.1 | Supply off, module wired to J106 and J107: TP101 → GND, J107.1 → GND, TP101 → J107.1 | None is a short. TP101 → GND short: the input cable's wires are swapped. J107.1 → GND short: J107's wires are |
| 3B.2 | 12.0 V on J101, limit **50 mA**, switch on | 2–5 mA. Stop if it hits the limit |

| # | Point | Reads (for 5.0 V from the module, which may give 4.9–5.1 V) |
|---|---|---|
| 3B.3 | `TP106` | 5 V |
| 3B.4 | `J105.1` | 5 V |
| 3B.5 | `TP4` | 5 V |
| 3B.6 | `TP5` | 5 V |
| 3B.7 | `TP6` | 2.5 V |
| 3B.8 | `A1.22` | 2.5 V |
| 3B.9 | `A1.16` | 2.5 V |
| 3B.10 | `A1.27` | 0 V |
| 3B.11 | `TP2` | 0 V |
| 3B.12 | `C124.1` | 5 V |
| 3B.13 | `TP104` | 0 V |
| 3B.14 | `TP109` | 3.21 V |

| # | Do | Expect |
|---|---|---|
| 3B.15 | J107.1 − TP106 | < 10 mV. 0.4–0.7 V: Q102's channel is off |
| 3B.16 | TP4 − TP5 (R29) | < 2 mV: U2 is shut down |
| 3B.17 | J4 tip and ring, CPVSS (C14 pad 1) | Within ±10 mV of 0 V |
| 3B.18 | **5 V on a signal terminal:** the second supply at 5.0 V, limit 50 mA, on J3.3 | A1.15 at 4.55 V. Remove it |
| 3B.19 | Feel every part after 2 min, U2 included | Nothing warm |

**3C. U101 enabled, muted**

Supply off. Take the shunt off JP105. Limit **70 mA**.

| # | Point | Reads |
|---|---|---|
| 3C.1 | `TP104` | 4.46 V |
| 3C.2 | `R110.1` | 4.55 V |
| 3C.3 | `TP109` | 3.21 V |

| # | Do | Expect |
|---|---|---|
| 3C.4 | Scope TP103 (PVCC), TP106, TP104 (SDZ) and C124 pad 1 (MUTE), trigger on TP106, switch on | PVCC first, then `+5V_RAW`. SDZ stays low for 20 ms after `+5V_RAW` passes 4.65 V. **Stop** if SDZ or MUTE goes more than 0.3 V above PVCC |
| 3C.5 | Supply current | 3B.2's plus U101's 20 mA typical (35 mA at most). SDZ's own input current may pull 3C.1 0.5 V low |
| 3C.6 | GVDD (C110 pad 1); U101's inputs (C108 and C109 pad 2) | 6.4–7.4 V (SLOS708G); 3 V each, within 0.1 V of each other |
| 3C.7 | J102.1 and J102.2 on the scope | No switching: muted |
| 3C.8 | **JP105 reset:** short it for 1 s | TP104 below 0.8 V, back 26 ms after release. TP109 stays high |
| 3C.9 | **Shutdown from the Daisy pin:** pull A1.26 (`SPK_OFF`) to 3.3 V through 1 kΩ, then release | TP104 < 0.8 V and the current drops by U101's share. Both recover on release |
| 3C.10 | **Power-off:** 3C.4's probes, trigger on TP103 falling, switch off | MUTE and SDZ at most 0.35 V above PVCC as it falls (D103, D102 clamp them). Record the largest |
| 3C.11 | Feel every part after 5 min | U101 at most warm |

## Stage 4: Analog paths and speaker amp, Daisy removed

12.0 V on J101 with the DFR0571, limit **70 mA** except in 4C.

**4A. Guitar input:** 1 kHz, 1 Vpp into J1. Scope on A1.16.

| # | Check | Expect |
|---|---|---|
| 4A.1 | Level | 1 Vpp riding on 2.5 V |
| 4A.2 | Add 1 MΩ in series with the generator | Half |
| 4A.3 | Unplug J1 | Quiet |
| 4A.4 | Raise the level until it clips | Symmetrical, 4.8 Vpp. Record the input level |
| 4A.5 | Sweep 20 Hz – 20 kHz | Flat within 1 dB |

**4B. Headphone amp:** I2C master on A1.12 (SCL), A1.13 (SDA) and A1.20 (GND), its 3.3 V on A1.38. Pull A1.27 (`HP_SD`) to
3.3 V through 1 kΩ. 32 Ω on J4's tip and ring.

| # | Check | Expect |
|---|---|---|
| 4B.1 | CPVSS (C14 pad 1) | −4.6 to −5.0 V |
| 4B.2 | Scan the bus; read register 4 | 0x60 answers; bits 3:0 read 0010 |
| 4B.3 | Register 1 = 0xC0, register 2 = 0x35. 1 kHz, 1 Vpp into A1.18 | J4 tip and ring: 0.75–0.8 Vpp, inverted, equal within 0.5 dB, within 1 mV of 0 V DC |
| 4B.4 | Register 2 = 0x2E, then 0xF5 | 3 dB lower, then silent |
| 4B.5 | Register 2 = 0x35; sweep 20 Hz – 20 kHz; listen on headphones | Flat; no hum, hiss or HF ringing |
| 4B.6 | Release A1.27, then pull it up again | Silent within a few ms; register 1 then reads 0x00 |

**4C. Speaker amp:** power off and connect the 4 Ω load to J102. 1 kHz into A1.19, ground at A1.20, no DC offset. Measure J102
with two probes, CH1 (J102.2) − CH2 (J102.1), grounds on TP105 or TP107. **Never ground J102:** both terminals sit at 6 V.
Unmute by pulling A1.28 (`SPK_EN`) to 3.3 V through 1 kΩ. Limit **200 mA**.

| # | Do | Expect |
|---|---|---|
| 4C.1 | Muted, 0.1 Vrms in | TP2 0.097 Vrms; J102 silent |
| 4C.2 | Unmute | J102 0.97 Vrms, 19–21 dB above TP2 − TP3 |
| 4C.3 | Generator off | J102.1 and J102.2 each at 6.0 V DC with 376–424 kHz ripple, within 15 mV of each other. Record the idle current |
| 4C.4 | Sweep 20 Hz – 20 kHz at 0.1 Vrms | −0.3 dB at 20 Hz, −1.4 dB at 20 kHz, no peaking |
| 4C.5 | Scope A1.28, C124 pad 1 and J102; connect and remove the 3.3 V | Unmutes in 4 ms, mutes in 6 ms. Record any click |
| 4C.6 | Maximum output: limit **2.5 A**, a few seconds at a time | Clips at 11 V peak with 0.81 Vrms in, drawing 1.5 A. Much earlier: TP103 is sagging |
| 4C.7 | **Speaker short:** 0.1 Vrms in, limit 500 mA. Short J102.1 to J102.2 for 1 s | TP109 < 0.8 V and silence, latched after the short is gone. Wait 2 s, short JP105 for 1 s: the tone returns |
| 4C.8 | No input, unmuted: FFT of J4 and of J102 | Hiss only. A tone that drifts as the board warms is U101 beating with U2's charge pump: cut one of JP106–JP108 |
| 4C.9 | Feel every part after 5 min at 0.1 Vrms | U101 at most warm, L101/L102 cool |

**4D. AUX input:** 1 kHz, 2 Vpp into J2, the same on tip and ring. Scope on A1.17.

| # | Check | Expect |
|---|---|---|
| 4D.1 | Tip and ring | 0.17 Vpp centred on 0 V (no Daisy load) |
| 4D.2 | Tip only, ring grounded | 0.09 Vpp |
| 4D.3 | Sweep 20 Hz – 20 kHz | Flat |

## Stage 5: Power-up with the Daisy fitted

**5.0 Before fitting it:** power the Daisy from USB alone and measure VIN (pin 39) to GND. Expect < 0.5 V. Near 5 V, USB
would lift `+5V_RAW` with PVCC at 0 V: then use USB on this board only while the battery is on, and skip 6.13 and 6.17.

Power off and insert the Daisy, checking that no pins are offset by one. 12.0 V on J101 with the DFR0571, limit **300 mA**,
USB unplugged.

| # | Check | Expect |
|---|---|---|
| 5.1 | Supply current | 3C.5's plus 50–100 mA |
| 5.2 | TP4; TP6; `3V3_D` (pin 38, on top of the module) | Within 30 mV of TP106; half of TP4; 3.3 V ± 5 % |
| 5.3 | Hold RESET | J4 quiet, A1.27 and CPVSS at 0 V, C124 pad 1 at 5 V (muted), J102 not switching |
| 5.4 | Feel every part after 5 min | Nothing hot |
| 5.5 | **Back-power:** switch off, disconnect the DFR0571 from J106 and J107, limit 20 mA, 12.6 V, switch on | Current as 2.11; `3V3_D` near 0 V. If it rises, pin 25 is back-powering the Daisy. Rewire the module and repeat 3B.1 |

Then plug in USB with the board powered from J101: nothing should jump.

## Stage 6: Functional tests with test firmware

The firmware passes input 1 to both outputs, mixes in input 2 and logs peaks; sets `SPK_EN`, `SPK_OFF` and the speaker level
over USB serial, capped 5 dB below full scale; prints `HP_DETECT`, `5V_SENSE`, `BATT_SENSE` and `AMP_FAULTZ`; echoes bytes on
J3 and sends a heartbeat; and meets DESIGN.md's firmware requirements. Limit 300 mA; 2.5 A from 6.12 on and for loud tests.
Use the dummy load until 6.19.

| # | Check | Expect |
|---|---|---|
| 6.1 | USB flashing | Enumerates and flashes |
| 6.2 | 1 kHz into J1 → J4 and J102 | Clean on both |
| 6.3 | J1 unplugged, firmware gain at maximum | Low-level hiss only. Record the noise at J4 and across J102 |
| 6.4 | Guitar into J1; the hottest passive guitar, played hard | Clean. Record the logged peaks: below full scale (3.9 Vpp at J1) |
| 6.5 | Phone into J2 at full volume | Heard on both outputs. Record the logged peak |
| 6.6 | `HP_DETECT` | High with J4 empty, low with a plug in, no chatter |
| 6.7 | Hold RESET while playing, then release | J4 goes silent and recovers. Note any click |
| 6.8 | Speaker fault: short TP109 to GND, then repeat 4C.7 with the firmware playing | "Speaker fault" while low; after 4C.7 it stays until JP105 or `SPK_OFF` high for 100 ms clears it |
| 6.9 | Toggle `SPK_EN`; then, muted, `SPK_OFF` | R107 pad 2 < 0.1 V while `SPK_EN` is high (record it); TP104 < 0.8 V while `SPK_OFF` is high. No pop |
| 6.10 | Change a setting, wait, pull the J101 plug, restore it | The setting is kept |
| 6.11 | `BATT_SENSE` at 9.0, 11.1 and 12.6 V | The printed VBAT within 3 % of TP101. UART: heartbeat and echo on J3 through a 3.3 V adapter; unplugged, the firmware reports no display |
| 6.12 | Display on J3 and J105, after confirming its TX idles at 3.3 V or less. Scope TP106, J105.1 and TP4 while its Wi-Fi and backlight run | No buzz that follows the Wi-Fi. Record the ripple and the noise at J4 and J102 with the beads in, bypassed (JP101, JP103), and with bulk (JP102, JP104) if C104 and C106 are fitted |
| 6.13 | USB alone: battery off, display unplugged, 1 kHz into J1, `SPK_EN` high | TP4 and TP106 at 0 V (unplug USB at once if above 0.5 V). No signal on A1.18 or TP2. Switch on: the tone returns without a click |
| 6.14 | J107's load: record the display's supply current and TP106 at full brightness | Above 4.75 V |
| 6.15 | AUX level: 1 kHz, 2 Vpp into J2, tip and ring | A1.17 at 0.155–0.160 Vpp. 0.17 means the module adds almost no load; much lower means well below 4 kΩ |
| 6.16 | Digital silence: DC at A1.18, A1.19 and TP2. Then hold RESET and release with the speaker unmuted | Within 20 mV of 0 V. More, or a thump: DESIGN.md, "Open items" |
| 6.17 | Battery switched off and on with USB in, full-scale 1 kHz to 32 Ω. Scope TP5, CPVSS, A1.27 and C10 pad 2 | `HP_SD` falls as `5V_SENSE` passes 2.2 V; C10 pad 2 stays within −2.5…+3.6 V; audio returns without a click |
| 6.18 | Speaker cap: full-scale 1 kHz at 12.0 V and at 9.0 V | 5.5 Vrms, no clipping at either |
| 6.19 | Speaker on J102 (+ to pin 2) | Clean, no whine at idle. Record the speaker used |
| 6.20 | Low battery: speaker muted, lower J101 to 6.0 V over a minute, then back | Record where TP106 falls below 4.9 V, SDZ goes low and the firmware goes silent. Everything restarts at 12 V |

## Stage 7: Soak and robustness

| # | Check | Expect |
|---|---|---|
| 7.1 | 30 min of audio from the battery | No dropouts, resets or drift |
| 7.2 | Plug and unplug J1, J2, J4; wiggle every wire and the J101 plug; tap and flex the board | No crackle or resets; `HP_DETECT` reports every change. Every audio capacitor is C0G, so a knock shouldn't be heard |
| 7.3 | Full-level 1 kHz into 32 Ω on J4 for 10 min | U2 at most warm |
| 7.4 | Board off, a phone at full volume into J2. Scope A1.17 | At most 0.46 Vpp for a 2 Vrms source |
| 7.5 | Speaker at the capped level for 30 min | No thermal shutdown. Record U101's temperature |
| 7.6 | Switch on 20 times; plug the battery into J101, switch on, 10 times | F101 survives; U101 starts each time |

## Stage 8: Pops, hiss and mute

Needs the product firmware and an audio interface. Record J4 into 32 Ω or EarPods, and the speaker with a microphone.
**Never connect the interface to J102.** Pass: no audible click, and no spike more than 10 dB above the noise floor.

| # | Check | Expect |
|---|---|---|
| 8.1 | Power-on | No click on either output |
| 8.2 | Power-off at SW101; then pull the J101 plug while playing | Record it. A small click is acceptable when the plug is pulled |
| 8.3 | Plug and unplug headphones during a 1 kHz tone | The speaker mutes and returns. No click |
| 8.4 | Stop the audio callback in a debug build | Both outputs silent and C124 pad 1 above 2 V within 20 ms; the Daisy resets into silence |
| 8.5 | Hiss with EarPods, and ear near the speaker cone, J1 unplugged, at a quiet level and at maximum | None at a normal level. Record both |
| 8.6 | Full-scale 1 kHz, volume word 0x35, into 32 Ω; then 16 Ω on both channels, raising the word to 0x3F | 0.75 Vrms, no clipping. Set the firmware's cap 3 dB below the word where 16 Ω clips |

## Results log

Board: ______  Assembled by: ______  Date: ______  Order tag: ______  Firmware commit: ______  DFR0571: ______

| Stage | Pass / fail | Measured values, settings (JP101–JP108, C104/C106) and notes |
|---|---|---|
| 0 | | |
| 1 | | TP101 → GND ____ Ω, A1.39 → GND ____ Ω |
| 2 | | I = ____ mA, A1.25 = ____ V |
| 3A | | ____ V at 12 V, ____ V at 9 V, ____ V at 0.1 A |
| 3B | | I = ____ mA, TP106 = ____ V, TP109 = ____ V |
| 3C | | I = ____ mA, TP104 = ____ V, largest MUTE − PVCC ____ V |
| 4A | | Clips at ____ Vpp |
| 4B | | L ____ Vpp, R ____ Vpp, DC ____ / ____ mV |
| 4C | | Gain ____ dB, idle ____ mA, clips at ____ V peak |
| 4D | | ____ Vpp |
| 5 | | VIN on USB ____ V, I = ____ mA |
| 6 | | R107 pad 2 ____ V, AUX peak ____, display ____ mA, DFR0571 drops out at ____ V |
| 7 | | U101 ____ °C |
| 8 | | Mute time ____ ms, 16 Ω clips at word ____ |

Rework and open issues:
