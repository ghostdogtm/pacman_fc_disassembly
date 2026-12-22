#!/usr/bin/env python3
"""The maze <-> text file.

  python tools/maze_tool.py export [--rom ROM] [--maps FILE] [--force]   ROM -> maps/maze.txt
  python tools/maze_tool.py import [--maps FILE] [--out DIR]             maps/maze.txt -> src/maze/*.inc

import checks that the game can be played in the maze (see check()). export does not overwrite an edited file without --force.
tools/disasm.py writes the original src/maze/*.inc again: run import after it.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ROM_NAME = 'Pac-Man (J) (V1.1) [!].nes'
ROWS, COLS = 27, 22
AT_MAZE = 0xEC78 - 0xC000
MAX_BYTES = 2048                              # sanity limit; the free space of the ROM is 3026 bytes
FILES = ('maze/maze.inc', 'maze/dots.inc')

# character -> tile. The arms (u d l r) of the wall pieces are used to choose the piece for "+"
WALLS = {'─': (0x10, 'lr'), '│': (0x11, 'ud'), '┴': (0x12, 'ulr'), '┬': (0x13, 'dlr'), '┤': (0x14, 'udl'),
         '├': (0x15, 'udr'), '[': (0x16, 'r'), ']': (0x17, 'l'), '╴': (0x18, 'l'), '╶': (0x19, 'r'), '╵': (0x1A, 'u'),
         '╷': (0x1B, 'd'), '┘': (0x1C, 'ul'), '┐': (0x1D, 'dl'), '└': (0x1E, 'ur'), '┌': (0x1F, 'dr'),
         '>': (0x21, 'l'), '<': (0x22, 'r')}
TILES = {' ': 0x00, 'O': 0x01, '.': 0x03, '_': 0x08, ',': 0x09, '#': 0x20, '=': 0x2C, ':': 0x2D,
         'a': 0x04, 'b': 0x05, 'c': 0x06}
TILES.update({c: t for c, (t, _) in WALLS.items()})
CHARS = {t: c for c, t in TILES.items()}
PIECES = {frozenset(arms): t for c, (t, arms) in WALLS.items() if c not in '[]<>'}
STEP = {'u': (-1, 0), 'd': (1, 0), 'l': (0, -1), 'r': (0, 1)}
OPPOSITE = {'u': 'd', 'd': 'u', 'l': 'r', 'r': 'l'}

PELLET, DOTS, NO_ENTRY = 0x01, (0x01, 0x03, 0x09), (0x08, 0x09)
WALL_FROM = 0x10                              # tiles below are free for Pac-Man
PAC_START, FRUIT, ABOVE_DOOR, TUNNEL_ROW = (20, 11), (15, 11), (10, 12), 13
FIRST_FRUIT = 134                             # FRUIT1_DOTS
HEADER = '''; The maze of Pac-Man. Edit, then: python tools/maze_tool.py import, assemble.bat (or: make maze)
;
; .  dot                 O  power pellet (the four places are fixed in the program)
; space  corridor        ,  _  dot / corridor that ghosts enter only from above (their eyes: from everywhere)
; =  door of the house   #  nothing, inside of the walls    :  outside of the maze    a b c  ends of the tunnel
; walls: ─ │ ┌ ┐ └ ┘ ├ ┤ ┬ ┴   ends of a wall: ╴ ╶ ╵ ╷   beside the door: ] [   at the tunnel: < >
; +  a wall whose shape follows from the walls around it (use it when the line characters are hard to type)
;
; Fixed: the first column, the house, both ends of the tunnel, the power pellets. Ghosts do not turn back, so a dead
; end must be open at its lower side: a ghost without another way goes down. All dots must be reachable; there may be 1-255 of them. The first fruit appears when 134 dots are left.
; The script of the demo game was made for the original maze: in another one the demo Pac-Man takes other ways.
'''


class ToolError(Exception):
    pass


def read_prg(path):
    if not os.path.exists(path):
        raise ToolError('%s not found' % path)
    data = open(path, 'rb').read()
    if len(data) != 16 + 0x4000 + 0x2000 or data[:4] != b'NES\x1a':
        raise ToolError('%s is not a 16 KB PRG + 8 KB CHR NES ROM' % path)
    return data[16:16 + 0x4000]


def from_prg(prg):
    """-> (rows of tiles, their packed bytes)"""
    rows, packed, p = [], [], AT_MAZE
    for _ in range(ROWS):
        row, start = [], p
        while len(row) < COLS:
            row += [prg[p] & 0x3F] * ((prg[p] >> 6) + 1)
            p += 1
        if len(row) != COLS or any(t not in CHARS for t in row):
            raise ToolError('no maze at the original address of this ROM')
        rows.append(row)
        packed.append(list(prg[start:p]))
    return rows, packed


def pack(row):
    out, k = [], 0
    while k < COLS:
        n = 1
        while n < 4 and k + n < COLS and row[k + n] == row[k]:
            n += 1
        out.append((n - 1) << 6 | row[k])
        k += n
    return out


def drawing(row):
    return ''.join(CHARS[t] for t in row)


def to_text(rows):
    return HEADER + '\n' + '\n'.join(drawing(r) for r in rows) + '\n'


def from_text(text):
    lines = [(n, s.rstrip('\r\n')) for n, s in enumerate(text.lstrip('\ufeff').splitlines(), 1)]
    lines = [(n, s) for n, s in lines if s.strip() and not s.startswith(';')]
    if len(lines) != ROWS:
        raise ToolError('%d rows, expected %d' % (len(lines), ROWS))
    for n, s in lines:
        if len(s.rstrip()) > COLS:
            raise ToolError('line %d: %d characters, expected %d' % (n, len(s.rstrip()), COLS))
        bad = [c for c in s if c != '+' and c not in TILES]
        if bad:
            raise ToolError('line %d: unknown character %r' % (n, bad[0]))
    grid = [s[:COLS].ljust(COLS) for _, s in lines]

    def arm(y, x, d):
        """does the cell next to (y, x) in direction d have a wall that points to (y, x)?"""
        y, x = y + STEP[d][0], x + STEP[d][1]
        if not (0 <= y < ROWS and 0 <= x < COLS):
            return False
        c = grid[y][x]
        return c == '+' or c in WALLS and OPPOSITE[d] in WALLS[c][1]

    rows = []
    for y, (n, _) in enumerate(lines):
        row = []
        for x, c in enumerate(grid[y]):
            if c == '+':
                arms = frozenset(d for d in STEP if arm(y, x, d))
                if arms not in PIECES:
                    raise ToolError('line %d, column %d: there is no wall piece for this "+" (%s)' % (
                        n, x + 1, 'four walls meet' if arms else 'no wall beside it'))
                row.append(PIECES[arms])
            else:
                row.append(TILES[c])
        rows.append(row)
    return rows


def check(rows, original):
    """raises ToolError when the program cannot handle the maze -> list of warnings"""
    def place(y, x):
        return 'row %d, column %d' % (y + 1, x + 1)

    fixed = {(y, 0) for y in range(ROWS)}
    fixed |= {(y, x) for y in range(11, 15) for x in range(9, 16)}                          # the house
    fixed |= {(y, x) for y in (12, 13, 14) for x in (1, COLS - 1)}                          # the tunnel
    for y, x in sorted(fixed):
        if rows[y][x] != original[y][x]:
            raise ToolError('%s is fixed, it must be "%s"' % (place(y, x), CHARS[original[y][x]]))
    for y in range(ROWS):
        for x in range(COLS):
            if (rows[y][x] == PELLET) != (original[y][x] == PELLET):
                raise ToolError('%s: the power pellets must stay at their original places' % place(y, x))

    def free(y, x):
        return 0 <= y < ROWS and 0 <= x < COLS and rows[y][x] < WALL_FROM

    def around(y, x):
        out = []
        for dy, dx in STEP.values():
            ny, nx = y + dy, x + dx
            if y == TUNNEL_ROW:
                nx = (nx - 1) % (COLS - 1) + 1                                              # columns 1-21, column 0 hides
            if free(ny, nx) and (ny, nx) != (y, x):
                out.append((ny, nx))
        return out

    for name, cell in (('start of Pac-Man', PAC_START), ('fruit', FRUIT), ('exit of the house', ABOVE_DOOR)):
        if not free(*cell):
            raise ToolError('%s: a wall at the %s' % (place(*cell), name))
    seen, todo = {PAC_START}, [PAC_START]
    while todo:
        for c in around(*todo.pop()):
            if c not in seen:
                seen.add(c)
                todo.append(c)
    for name, cell in (('fruit', FRUIT), ('exit of the house', ABOVE_DOOR)):
        if cell not in seen:
            raise ToolError('%s: Pac-Man cannot reach the %s' % (place(*cell), name))
    for y, x in sorted(seen):
        if y in (0, ROWS - 1) or x in (0, 1, COLS - 1) and y != TUNNEL_ROW:
            raise ToolError('%s: the maze is open at its edge' % place(y, x))
        if rows[y][x] in NO_ENTRY:
            continue
        ways = around(y, x)                                     # without another way the game sends a ghost down
        for came in ways:
            if not free(y + 1, x) and not any(w != came and rows[w[0]][w[1]] not in NO_ENTRY for w in ways):
                raise ToolError('%s: a ghost that comes from %s cannot go on' % (place(y, x), place(*came)))
    dots = [(y, x) for y in range(ROWS) for x in range(COLS) if rows[y][x] in DOTS]
    for c in dots:
        if c not in seen:
            raise ToolError('%s: Pac-Man cannot reach this dot' % place(*c))
    if len(dots) > 255:
        raise ToolError('%d dots, the counter has one byte (255)' % len(dots))
    if sum(len(pack(r)) for r in rows) > MAX_BYTES:
        raise ToolError('the maze is too large')
    return [] if len(dots) > FIRST_FRUIT else ['only %d dots: the first fruit needs more than %d' % (len(dots), FIRST_FRUIT)]


def count_dots(rows):
    return sum(t in DOTS for r in rows for t in r)


def write_inc(rows, original, packed, out):
    """rows that were not changed keep the packing of the ROM (it is not always the shortest one)"""
    text = ['; Generated by tools/disasm.py (original) or tools/maze_tool.py import (maps/maze.txt)',
            '; one row of the maze per line: bits 7-6 = repeats - 1, bits 5-0 = tile', '']
    for r, o, p in zip(rows, original, packed):
        data = p if r == o else pack(r)
        for k in range(0, len(data), 11):
            line = '  .byte ' + ', '.join('$%02X' % b for b in data[k:k + 11])
            text.append('%-62s ; %s' % (line, drawing(r)) if k == 0 else line)
    dots = ['; Generated by tools/disasm.py (original) or tools/maze_tool.py import (maps/maze.txt)', '',
            '%-22s = %-14d ; dots and power pellets of the maze' % ('DOTS_TOTAL', count_dots(rows))]
    for path, lines in zip(FILES, (text, dots)):
        p = os.path.join(out, 'src', path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')


def export_file(path, text, force):
    if os.path.exists(path) and not force and open(path, encoding='utf-8').read() != text:
        raise ToolError('%s has other content; use --force to overwrite it' % path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('exported -> %s' % path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['export', 'import'])
    ap.add_argument('--rom', default=os.path.join(ROOT, ROM_NAME))
    ap.add_argument('--maps', default=os.path.join(ROOT, 'maps', 'maze.txt'))
    ap.add_argument('--out', default=ROOT)
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    original, packed = from_prg(read_prg(a.rom))
    if a.cmd == 'export':
        export_file(a.maps, to_text(original), a.force)
        return
    rows = from_text(open(a.maps, encoding='utf-8').read())
    for w in check(rows, original):
        print('warning: ' + w)
    write_inc(rows, original, packed, a.out)
    print('imported %s: %d dots -> src/maze/*.inc' % (a.maps, count_dots(rows)))


if __name__ == '__main__':
    try:
        main()
    except ToolError as e:
        sys.exit('maze_tool: %s' % e)
