# CLAUDE.md

KiCad 10 hardware for a capstone guitar amp. `make check` runs every check; `make help` lists the rest.

- `amp-board/` is the only live design, not ordered yet. Change its parts and circuits freely.
- `legacy/` holds the two boards it grew out of, **frozen as ordered** (2026-11-05). Don't edit it unless the user asks or
  a bring-up result has to go into its test plan. Nothing in `amp-board/` has to match it.

## Where each fact lives

Each fact has one home; point to it, don't copy it.
- **The schematic and board** are the design, and the schematic's fields are the only parts list. Parts that are ordered
  but aren't on the board are symbols too (X101–X109, U102).
- **`amp-board/checks/`** says what the design has to do. When a claim can be a test or a `.kicad_dru` rule, write that,
  not prose. Put the reason in the assertion's message.
- **`amp-board/DESIGN.md`** holds only what those can't: reasons, datasheet limits, decisions, open items.
- **`amp-board/TEST_PLAN.md`**: `make check` recomputes its meter readings; recheck the others by hand after a change.
- **`amp-board/fab/`** is generated and ignored by git. Never edit it.

## Working on the board

- **Before every commit** run `make check`. After adding a check, run `make mutate`: it breaks the design on purpose and
  lists what the tests miss.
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
1. `make order` checks the board against JLC's limits and writes `amp-board/fab/`. Then check stock.
2. `make render` redraws `amp-board/render/`.
3. Commit, tag it `amp-board-vN` (N = the schematic's title-block revision), push the tag, and attach `amp-board/fab/` to a
   GitHub release of it. Raise the revision in the next commit.
