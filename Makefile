# The amp board's checks and order files, all through KiCad's own tools.
KICAD ?= /Applications/KiCad/KiCad.app/Contents
PYTHON ?= $(KICAD)/Frameworks/Python.framework/Versions/Current/bin/python3 -B
export KICAD_CLI ?= $(KICAD)/MacOS/kicad-cli
QUIET = 2>&1 | { grep -v -e Fontconfig -e stdpbase -e "Debug: Adding" || true; }
SHELL = /bin/bash -o pipefail
B = amp-board
SKILLS ?= $(HOME)/dev/kicad-agent-skills/skills
ASSEMBLY = fab/assembly/amp-board
.DEFAULT_GOAL := help
.PHONY: check mutate readings diagnose points order render combined-order help
BOARDS ?= 5

check: ## ERC, DRC with parity, and the tests of the circuit, parts, layout and documents
	cd $(B)/checks && $(PYTHON) -m unittest $(QUIET)

mutate: ## Break the design in every way mutate.py knows and list the faults the tests miss
	cd $(B)/checks && $(PYTHON) mutate.py $(QUIET)

readings: ## What each meter reading in TEST_PLAN.md should be
	cd $(B)/checks && $(PYTHON) bench.py $(QUIET)

diagnose: ## The assembly faults that explain meter readings: make diagnose READ="1.4=3.3k 1.9=open"
	cd $(B)/checks && $(PYTHON) bench.py $(READ) $(QUIET)

points: ## Where to probe a net: make points NET=AMP_PG
	cd $(B)/checks && $(PYTHON) bench.py points "$(NET)" $(QUIET)

order: check ## Check the board against JLC's limits and write every order file to amp-board/fab/
	cd $(B) && python3 $(SKILLS)/kicad-check/check.py amp-board.kicad_pro
	cd $(B) && for set in jlc-fab jlc-assembly digikey-order; do \
	  $(KICAD_CLI) jobset run --stop-on-error -f $$set.kicad_jobset amp-board.kicad_pro || exit 1; done $(QUIET)
	cd $(B) && python3 $(SKILLS)/kicad-export/jlc_asm.py cpl $(ASSEMBLY)_cpl-all-pos.csv $(ASSEMBLY)_cpl.csv jlc-rotations.csv
	python3 -B $(B)/checks/order_files.py

render: ## Redraw the pictures in amp-board/render/
	cd $(B) && $(KICAD_CLI) pcb render --use-board-stackup-colors --background transparent --side top --quality high \
	  --width 1600 --height 1250 -o render/top.png amp-board.kicad_pcb $(QUIET)
	# High quality's floor shadows would show the top side's parts through the bottom view.
	cd $(B) && $(KICAD_CLI) pcb render --use-board-stackup-colors --background transparent --side bottom --quality basic \
	  --width 1600 --height 1250 -o render/bottom.png amp-board.kicad_pcb $(QUIET)

combined-order: ## Check combined-board/, write its JLC order files and check the parts are in stock (BOARDS=5)
	cd combined-board && python3 -B export.py && python3 -B stock.py $(BOARDS)

help: ## List these commands
	@awk -F ':.*## ' '/^[a-z-]+:.*## / { printf "make %-15s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)
