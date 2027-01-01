# CLAUDE.md

KiCad 10 hardware for a capstone guitar amp. `make check` runs every check; `make help` lists the rest.

- `combined-board/` is the only live design, not ordered yet. Change its parts and circuits freely.
- `legacy/` is **frozen**: the audio and power boards as ordered (2026-11-05), and `legacy/amp-board/`, an earlier
  combined design that was never ordered. Don't edit it unless the user asks or a bring-up result has to go into a test
  plan. Nothing in `combined-board/` has to match it.

## Where each fact lives

Each fact has one home; point to it, don't copy it.
- **The schematic and board** are the design, and the schematic's fields are the only parts list.
- **`combined-board/DESIGN.md`** holds what those can't: the requirements, reasons, datasheet limits, decisions, firmware
  needs, open items and the first power-up steps. When a claim can be a `.kicad_dru` rule, write that, not prose.
- **`combined-board/fab/`** is generated and ignored by git. Never edit it.

## Working on the board

- **Before every commit** run `make check`.
- **The user doesn't open KiCad.** Edit through `kicad-cli`, jobsets and the IPC API with the skills in
  [roccoagain/kicad-agent-skills](https://github.com/roccoagain/kicad-agent-skills) (`kicad-schematic`, `kicad-board`,
  `kicad-check`, `kicad-export`, `kicad-review`, `kicad-bringup`), installed per machine. If they're missing, offer
  `npx skills add roccoagain/kicad-agent-skills -g -a claude-code codex --skill '*' -y`. Improve a skill there, not here.
  **Don't use KiStack's skills:** its `layout-placement` empties footprints on this KiCad.
- **Never commit an edit script:** replaying it later would undo newer work. Schematic changes reach the board with the
  skill's `board.py sync`, run with the board closed. Run it too after an API session that rotated a part, which drops
  its 3D model.
- **Don't accept a finding on your own.** A review finding or a DRC exclusion is accepted only when the user agrees or
  DESIGN.md records it.
- **Datasheet claims cite the table or figure.** Before writing that a datasheet doesn't state something, read its figures
  too: text extraction skips them.
- **DigiKey API credentials** are in `~/.config/digikey/credentials`; never print them.

## Git

Commit straight to `main` and push; no PRs. Parallel sessions in worktrees each use a short-lived branch, then rebase and
fast-forward `main`. KiCad files merge badly, so only one session at a time may touch a board or schematic.

## When the user orders the board

Only the user places an order.
1. `make order BOARDS=N` checks the board, writes `combined-board/fab/` and checks JLC's stock.
2. `make render` redraws `combined-board/render/`.
3. Commit, tag it `combined-board-vN` (N = the schematic's title-block revision), push the tag, and attach
   `combined-board/fab/` to a GitHub release of it. Raise the revision in the next commit.
