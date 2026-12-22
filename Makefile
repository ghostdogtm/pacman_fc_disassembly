# Build and verify the disassembly (needs ca65/ld65 and Python 3 in PATH; works on Linux, macOS and Windows)
# Python is called 'python3' on most Linux systems: make PYTHON=python3 (the default tries python3, then python)
PYTHON ?= $(shell command -v python3 2>/dev/null || command -v python)
ROM = Pac-Man (J) (V1.1) [!].nes
CHR = src/chr/chr_0.chr src/chr/chr_1.chr

.PHONY: all graphics gen maze texts check test clean

all: game.nes

game.nes: $(wildcard src/*.asm src/prg/*.asm src/*.inc src/text/*.inc src/maze/*.inc) $(CHR) config.cfg
	ca65 -g src/main.asm -o src/main.o
	ld65 -C config.cfg -Ln game_labels.txt -m game.map -o game.nes src/main.o

# the graphics are not in the repository: they come from your own dump of the game
$(CHR):
	$(PYTHON) tools/extract_graphics.py

graphics:
	$(PYTHON) tools/extract_graphics.py

# regenerate src/ from the ROM, CDL and tools/labels/*.txt (overwrites src/!)
gen:
	$(PYTHON) tools/disasm.py --build

# maps/maze.txt -> src/maze/*.inc -> game.nes ("make gen" brings the original maze back into src/)
maze:
	$(PYTHON) tools/maze_tool.py import
	$(MAKE) game.nes

# texts/strings.txt -> src/text/*.inc -> game.nes
texts:
	$(PYTHON) tools/text_tool.py import
	$(MAKE) game.nes

# byte-for-byte comparison with the original ROM
check: game.nes
	$(PYTHON) tools/compare.py --original "$(ROM)"

test: check
	$(PYTHON) tools/lint_labels.py
	$(PYTHON) tools/reloc_test.py
	$(PYTHON) tools/selftest.py

clean:
	rm -f game.nes game.map game_labels.txt src/main.o
