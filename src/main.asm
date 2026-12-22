; Pac-Man (J) V1.1 - ca65 disassembly. Build: assemble.bat (or make)

.include "defines.inc"
.include "ram.inc"
.include "const.inc"
.include "maze/dots.inc"

.segment "HEADER"
  .incbin "../header.bin"

; PRG ROM, CPU $C000-$FFFF (16KB, NROM-128; the CPU also sees it at $8000-$BFFF), split into src/prg/*.asm (module lines in tools/labels/rom.txt).
; Line comments: flags C = code (CDL), T = code found by static tracing, D = data read (CDL),
;   J = jump target, S = subroutine entry; then file offset, CPU address, bytes.
; Data that neither the CDL nor the tracer reached is marked "unknown".
.segment "PRG"
.include "prg/boot.asm"         ; $C000 copyright text, reset, NMI
.include "prg/title.asm"        ; $C168 title screen and menu
.include "prg/attract.asm"      ; $C458 attract mode: names of the ghosts, chase
.include "prg/game.asm"         ; $C98A game loop and its modes: ready, play, pause, death, level clear, game over
.include "prg/level.asm"        ; $CE35 preparation of a level, side panel, palettes
.include "prg/timers.asm"       ; $D0EF blue ghosts, scatter / chase phases, release of ghosts, fruit
.include "prg/collision.asm"    ; $D20F Pac-Man against ghosts and fruit
.include "prg/pacman.asm"       ; $D2FB control and movement of Pac-Man, demo script
.include "prg/ghosts.asm"       ; $D4C2 ghost movement and AI, background sounds
.include "prg/sprites.asm"      ; $D8F9 animation, metasprites
.include "prg/vram.asm"         ; $DDC9 power pellet blinking, name table updates in NMI
.include "prg/score.asm"        ; $DEDF eating dots, score, extra life
.include "prg/maze.asm"         ; $E154 map tile queries, drawing of the maze, screen clearing
.include "prg/hud.asm"          ; $E379 scores, lives and fruit row
.include "prg/intermission.asm" ; $E655 the three intermissions
.include "prg/levels.asm"       ; $EB42 difficulty tables
.include "prg/mazedata.asm"     ; $EC78 the maze
.include "prg/sound.asm"        ; $EE18 sound engine
.include "prg/music.asm"        ; $F074 sound data

.include "chr.asm"
