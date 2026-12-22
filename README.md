# Pac-Man (J) V1.1 - disassembly

Commented ca65 sources of *Pac-Man* (Namco, Famicom) that assemble byte for byte into *Pac-Man (J) (V1.1) [!].nes*
(NROM-128, 16 KB PRG + 8 KB CHR), with named routines, variables and constants, an editable maze and
editable texts.

**No ROM and no graphics are included.** You need your own dump of the game; the graphics are extracted from it.

## Quick start

1. Install [cc65](https://cc65.github.io/) (`ca65` and `ld65`) and Python 3, both in PATH.
2. Copy your dump into this folder as `Pac-Man (J) (V1.1) [!].nes`
   (SHA-1 without the 16 byte header: `2716ea4476fd4c6cdcbbf184f94558b5f233b3ae`).
3. Extract the graphics and build:

```
python tools/extract_graphics.py   dump -> src/chr/*.chr, gfx/sheet_00.png (another path: add it to the command)
assemble.bat                       build game.nes; Linux, macOS: make
compare.bat                        build and compare with the dump: IDENTICAL; Linux, macOS: make check
```

`make` and `assemble.bat` extract the graphics themselves when they are missing. For work on the disassembly:

```
python tools/disasm.py --build     regenerate src/ and the graphics, assemble game.nes, compare with the dump
make test                          compare, label lint, relocation test, self-test
```

`src/` is generated from the ROM, the code/data log (`.cdl`) and the label files. Edit the label files, not `src/`.

## Label files (`tools/labels`)

- `rom.txt`: `AAAA Name ; comment`, `code|data|words|text AAAA-BBBB`, `table AAAA-BBBB n`, `include AAAA-BBBB path`,
  `fill AAAA-BBBB`, `dbyt`, `noimm`, `note`,
  `module AAAA name`. The full list is in the docstring of `load_rom_labels` in `tools/disasm.py`.
- `ram.txt`: `ADDR name [size] ; comment`
- `const.txt`: `NAME = EXPR [@variable]`, `enum`, `struct`, `use AAAA... EXPR` (operand of an instruction),
  `data AAAA EXPR, ...` (table bytes). Every expression is checked against the ROM byte.

Other tools: `xref.py` (callers and RAM use of each routine), `chr_tool.py png2chr` (edited PNG -> CHR), `mesen/bot.lua`
(plays the game in the emulator to fill the code/data log: hunts blue ghosts and fruit, avoids the others). `game.mlb` holds
the labels for Mesen.

Graphics: `tools/extract_graphics.py` (dump -> `gfx/sheet_00.png`, `src/chr/*.chr`); edit the PNG, keeping its four palette
indices, then `python tools/chr_tool.py png2chr` and `assemble.bat`.

## Editing the maze and the texts

| File | Import and build | Content |
|---|---|---|
| `maps/maze.txt` | `make maze` | the maze, one character per tile |
| `texts/strings.txt` | `make texts` | title, attract mode, side panel, READY!, GAME OVER, PLAYER ONE |

Without make: `python tools/maze_tool.py import` or `python tools/text_tool.py import`, then `assemble.bat`. The rules are at the
top of each file, and the import refuses what the program cannot handle. The unchanged files build the original ROM.

- `disasm.py` (`make gen`) writes the original maze and texts back into `src/`: import again after it.
- `export --force` brings the original text file back.
- The number of dots may change, `DOTS_TOTAL` follows. The colours of the maze (`MazeAttributes`), the points of the fruit
  and the script of the demo game do not follow the maze.
- New letters need a tile: draw it in `gfx/sheet_00.png`, run `python tools/chr_tool.py png2chr`, then name the tile with `char`.
- The 3026 free bytes at the end of the ROM are the room for longer texts and a maze that packs worse.

## Modules (`src/prg`)

| File | Content |
|---|---|
| boot | copyright text, reset, NMI |
| title, attract | title screen and menu; names of the ghosts and the chase |
| game | game loop and its modes |
| level, levels | preparation of a level; difficulty tables |
| timers, collision | blue ghosts, scatter / chase, release of ghosts, fruit; hits |
| pacman, ghosts | movement, demo script, ghost AI, background sounds |
| sprites, vram | animation, metasprites; name table updates in NMI |
| score, hud | dots, points, extra life; side panel |
| maze, mazedata | tile queries and drawing; the maze |
| intermission | the three scenes |
| sound, music | sound engine; sound data |

## How the game works

**Loops.** `TitleLoop` (scroll 0, menu 2, attract mode 4) and `GameLoop` share `gameMode`, which indexes a table of
addresses, so it is always even. Game modes: level init 0, ready 2, play 4, ghost eaten 6, death 8, game over 10, level
clear 12, intermission init 14, intermission 16. NMI does the drawing and the sound; the loops wait for it with `waitNmi`.

**Reset.** `bootSignature` keeps the text `HIROKI AOYAGI`, `$AA`, `$55`. When it is intact, a reset keeps the scores.

**Two players.** The 16 bytes from `lives` (`$67-$76`) are swapped with `$77-$86` when the player changes. Each player has a
name table (`$2000` and `$2800`), so the eaten dots need no copy.

**Positions** are X, fraction, Y, fraction (4 bytes) for Pac-Man, four ghosts and the fruit. Speeds are in 1/256 pixel per
frame. Directions: 0 up, 1 left, 2 down, 3 right.

**Maze tiles.** 0-7 are free for everybody. Tiles 8 and 9 (without and with a dot) are free for Pac-Man. Ghosts do not choose
them, but a ghost without another way always goes down, so they can be entered from above. Eyes ignore this. From `$10` on:
walls. `$2C` is the door of the house.

**Rules.**

- 192 dots, power pellets included. The fruit appears when 134 and 55 are left.
- One extra life at 10000 points.
- A hit is |dx| + |dy| < 5 pixels.
- Clearing levels 2, 5, 9, 13 and 17 starts an intermission. Levels count from 0 and stop at 22.

**Ghost targets** while chasing. During scatter each one goes to its corner:

| Ghost | Target |
|---|---|
| Blinky (red) | Pac-Man. With few dots left he gets faster, in two steps, and chases during scatter too |
| Pinky (pink) | 24 pixels in front of Pac-Man |
| Inky (blue) | Pac-Man + (Pac-Man - Blinky): Blinky's position mirrored at Pac-Man |
| Clyde (orange) | Pac-Man; moves at random within 32 pixels of him |

A ghost leaves the house after a number of eaten dots, or when no dot was eaten for `releaseTime` x 96 frames.

## Data formats

**Levels** (`LevelSettings`, 23 rows of 6 bytes): speed set, seconds the ghosts are blue (0 = half a second), set of
Blinky's speed-ups, set of the release dots, fruit, `releaseTime`. `SpeedSets` has 5 sets of 11 words, `PhaseTimeSets` 4 sets
of 8 times in seconds (scatter, chase, scatter...; `$FF` = until the end of the level).

**Maze** (`MazeData`): 27 rows of 22 tiles, run-length coded. Bits 7-6 = repeats - 1, bits 5-0 = tile.
The original does not always use the shortest packing; `maze_tool.py` keeps it for rows that were not changed.

**vramQueue**: address high, low, tiles; then `$00` and another address, or `$FF` = end.

**Metasprites**: numbers `$01-$4C` (`SPR_*` in `const.txt`).

**Sound.** 16 sounds (`SND_*`). A byte other than 0 in `sndRequest+n` plays sound n. A lower number has priority on its
channel. The state of a sound is a `Track` (8 bytes) in `sndTracks`. The data start with the channel and the values for APU
registers 0, 1 and 3; then:

| Byte | Meaning |
|---|---|
| `$00-$BF`, length | note: pitch << 4 \| octave; length in frames |
| `$C0-$EF`, length | rest |
| `$F0` | end |
| `$F1` - `$F6`, value | duty, envelope bits, volume, sweep, length counter, whole control register |

## Curiosities

- Speed set 4 (level 22 and later) has no phase times of its own. The game reads the following table, `ElroyDotSets`, so the
  phases last 20, 10, 30, 15, 40, 20, 50 and 25 seconds. Checked in the emulator.
- Never used: a routine that starts a two player game (`$C4E5`), a copy of `ReleaseGhost` (`$DFAC`), an entry that draws the
  high digit (`$E144`), a copy of the fruit sprite table (`$D1FD`) and text tiles at `$CBFF-$CC06`.
- Code that never ran in the emulator (besides the unused routines above: 154 bytes, listed in `docs/coverage.txt`).
  Reading it shows why for most of it: the sound commands `CmdDuty`, `CmdSweep` and `CmdControl` occur in no sound; sprite numbers from `$80` on do not exist;
  hexadecimal digits A-F are never printed; more than 6 life icons need more lives than the game gives; `ClearScreens` has a
  loop that would clear the attributes of the second name table too, but its counter starts at 1, so it ends after the first.
- V1.0 of the Japanese release differs in 8 PRG bytes.

## Legal

Pac-Man is a trademark and copyrighted work of its owner (Namco, today Bandai Namco Entertainment). This is an unofficial
project for study and preservation, not affiliated with or endorsed by them. The [MIT license](LICENSE) covers the original
work of this repository: the tools, the names, comments and documentation. It gives no rights to the game itself: its code,
maze, texts, music and graphics. Do not distribute ROMs built from these sources.
