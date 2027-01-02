# Amp hardware

The circuit board for our capstone guitar amp, designed in KiCad 10.

## The combined board

One 4-layer, 85 × 74 mm board, in `combined-board/`. It holds the Daisy Seed3 that does the audio processing, the guitar
and AUX inputs, the headphone and line outputs, the battery input, the 5 V converter and the class D speaker amp. JLCPCB
solders every part. It needs its own firmware, amp-firmware's `BOARD=combined`.

It is an entirely new board, not a third revision of the audio board, so its numbering starts at rev 1.

Status: laid out, not ordered.

## Where to look

- `combined-board/DESIGN.md`: the connections, requirements, decisions, firmware needs, open items, first power-up and
  how to order it
- `combined-board/combined-board.kicad_pro`: the KiCad project. It opens in KiCad 10 with no setup, because its own
  footprints, symbols and 3D models are in `combined-board/lib/`. Part numbers (LCSC) are fields on the schematic's parts
- `make check`: ERC, DRC and the order files, written to `combined-board/fab/`, which git ignores; `make help` lists the
  rest
- Each ordered revision will be a git tag (`combined-board-v1`, ...) with its order files attached to the GitHub release

## Legacy boards

`legacy/` holds the designs this board replaced, no longer developed: the audio board rev 2 and the power board rev 1,
as ordered on 2026-11-05, and an earlier combined design, `legacy/amp-board/`, that was never ordered.
`legacy/README.md` lists their files.
