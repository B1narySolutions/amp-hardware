# The combined board's checks and order files, all through KiCad's own tools.
KICAD ?= /Applications/KiCad/KiCad.app/Contents
export KICAD_CLI ?= $(KICAD)/MacOS/kicad-cli
SHELL = /bin/bash -o pipefail
BOARDS ?= 5
RENDER = cd combined-board && $(KICAD_CLI) pcb render --background opaque
.DEFAULT_GOAL := help
.PHONY: check order render help

check: ## ERC, DRC with parity, and JLC's Gerbers, BOM and placement file in combined-board/fab/
	cd combined-board && python3 -B export.py

order: check ## The checks and order files, then whether JLC has every part in stock (BOARDS=5)
	cd combined-board && python3 -B stock.py $(BOARDS)

render: ## Redraw the pictures in combined-board/render/
	$(RENDER) --side top --quality high -w 2000 -h 1400 -o render/top.png combined-board.kicad_pcb
	$(RENDER) --side top --rotate 305,0,0 --perspective --zoom 0.82 --quality high -w 2000 -h 1400 -o render/front.png combined-board.kicad_pcb
	$(RENDER) --side top --rotate 305,0,180 --perspective --zoom 0.82 --quality high -w 2000 -h 1400 -o render/back.png combined-board.kicad_pcb
	$(RENDER) --side bottom --quality basic -w 1700 -h 1400 --zoom 1.05 -o render/bottom.png combined-board.kicad_pcb

help: ## List these commands
	@awk -F ':.*## ' '/^[a-z-]+:.*## / { printf "make %-8s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)
