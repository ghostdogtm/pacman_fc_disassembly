# Pac-Man (J) V1.1 - disassembly

Byte-exact ca65/ld65 disassembly of **Pac-Man (J) (V1.1) [!].nes** (Namco, Famicom, mapper 0 NROM-128: 16 KB PRG at
`$C000-$FFFF`, 8 KB CHR ROM). Vectors: NMI `$C0FA`, RESET `$C033`, IRQ `$C167`. Game knowledge and formats: `README.md`.

## Build and check

```
python tools/disasm.py --build    # labels -> src/, assemble, compare: must print IDENTICAL
python tools/lint_labels.py       # 0 problems
python tools/reloc_test.py        # 0 pointers that did not move
python tools/selftest.py          # OK
make test PYTHON=python           # all of them (on Windows plain python3 may be the Microsoft Store stub)
```

No graphics in git: `python tools/extract_graphics.py` takes them from the user's dump (`src/chr/`, `gfx/` are ignored).
The last three checks do not depend on each other and can run at the same time.

## Rules

- The hand-edited sources are `tools/labels/rom.txt`, `ram.txt` and `const.txt`. **`disasm.py` overwrites `src/`**;
  never edit `src/` by hand.
- The maze is edited in `maps/maze.txt` (`tools/maze_tool.py import`), texts in `texts/strings.txt` (`tools/text_tool.py import`);
  both write `src/maze/`, `src/text/`. Commit the original ones unless the user wants a hack.
- Run all checks after every change.
- No magic numbers: name immediates and data in `const.txt` (`@var`, `use`, `data`). What stays numeric is listed at the top
  of that file.
- `unknown` in `docs/coverage.txt` must stay 0. `(?)` marks an assumption in the label files; there are none at the moment.
- Language of docs, comments and labels: English. Answer the user in their language.
- git: commit after all checks pass. Never commit ROMs, extracted graphics, `.mhtml` pages, `soft/` or the
  emulator; push only when the user asks for it.
- Other versions differ: addresses in Data Crystal's ROM map belong to the Tengen (U) release, its RAM map fits this ROM.
- Emulator: `mcp__mesen__*` tools, one instance at a time; docs in `docs/mesen-agents/` (not in git) or `read_doc`.
  Coverage: `load_rom`, `load_cdl`, `get_cpu_state`, `run_lua` with `tools/mesen/bot.lua` (keep=true), `run_frames`
  (7000-11000 frames per call), `save_cdl`. Options are at the top of the bot. Scripts cannot open files: pass its text as `code`.
  README "Curiosities" explains the code that is still not in the CDL.
