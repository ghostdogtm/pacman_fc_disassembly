#!/usr/bin/env python3
"""Texts <-> text file.

  python tools/text_tool.py export [--rom ROM] [--texts FILE] [--force]   ROM -> texts/strings.txt
  python tools/text_tool.py import [--texts FILE] [--out DIR]             texts/strings.txt -> src/text/*.inc

import checks the characters, the places and the room of every text. Texts may become longer or shorter: they are referenced by
labels and the free space at the end of the ROM shrinks or grows. export does not overwrite an edited file without --force.
tools/disasm.py writes the original src/text/*.inc again: run import after it.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from maze_tool import ROOT, ROM_NAME, ToolError, export_file, read_prg  # noqa: E402

ASCII = {c: ord(c) for c in ' 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'}
ASCII.update({'-': 0x3A, '/': 0x3B, '.': 0x5B, '"': 0x5F, '©': 0x5D, '·': 0x2E})
FONTS = {                                     # character -> tile
    'normal': ASCII,
    'panel': {' ': 0x20, **{c: 0xB0 + k for k, c in enumerate('12PUHI-SCORE')}},
    'blue': {' ': 0x20, '·': 0x03, **{c: 0xC0 + k for k, c in enumerate('KIMAGURE"OS')}},
    'white': {' ': 0xBF, **{c: 0xB0 + k for k, c in enumerate('PLAYERONTWD!GMV') if c not in 'D!'}},
    'red': {' ': 0xBF, 'D': 0xBA, '!': 0xBB, **{c: 0xC0 + k for k, c in enumerate('GAMEOVRY')}},
}
SPRITE_FONTS = ('white', 'red')
ESCAPES = {'DOT': 0x03, 'PELLET': 0x01}
BLACK = 0x2D                                  # TILE_BLACK
END = 0xFF
MAX_COLS, MAX_ROWS = 32, 30

# name: (font, max length, can it be moved?, comment)
TEXTS = {
    'TxtTitleTop': ('panel', 22, 0, 'title, above the scores'),
    'Txt1Player': ('normal', 18, 0, 'title menu'),
    'Txt2Players': ('normal', 18, 0, 'title menu'),
    'TxtCopyright': ('normal', 30, 1, 'title'),
    'TxtAllRights': ('normal', 30, 1, 'title'),
    'TxtNameHeader': ('normal', 24, 1, 'attract mode'),
    'TxtRedCharacter': ('normal', 11, 1, 'attract mode'),
    'TxtRedNickname': ('normal', 11, 1, 'attract mode'),
    'TxtPinkCharacter': ('normal', 11, 1, 'attract mode'),
    'TxtPinkNickname': ('normal', 11, 1, 'attract mode'),
    'TxtBlueCharacter': ('blue', 11, 1, 'attract mode'),
    'TxtBlueNickname': ('blue', 11, 1, 'attract mode'),
    'TxtOrangeCharacter': ('normal', 11, 1, 'attract mode'),
    'TxtOrangeNickname': ('normal', 11, 1, 'attract mode'),
    'TxtDotPoints': ('normal', 8, 0, 'attract mode; removed before the chase'),
    'TxtPelletPoints': ('normal', 8, 0, 'attract mode; removed before the chase'),
    'TxtPause': ('normal', 8, 0, 'side panel'),
    'TxtHiScore': ('panel', 10, 0, 'side panel'),
    'Txt1Up': ('panel', 3, 0, 'side panel, blinking'),
    'Txt2Up': ('panel', 3, 0, 'side panel, blinking'),
    'TxtReady': ('red', 6, 1, 'sprites'),
    'TxtPlayer': ('white', 6, 1, 'sprites; before a game and after its end'),
    'TxtOne': ('white', 3, 1, 'sprites; TWO is at the same place'),
    'TxtTwo': ('white', 3, 0, 'sprites'),
    'TxtGame': ('white', 4, 1, 'sprites'),
    'TxtOver': ('white', 4, 1, 'sprites'),
}
FILES = ('text/title.inc', 'text/attract.inc', 'text/pause.inc', 'text/ready.inc', 'text/gameover.inc', 'text/blink1.inc',
         'text/blink2.inc', 'text/panel.inc')
MENU_PREFIX = {'Txt1Player': [0x5C, BLACK]}   # cursor and an empty tile, belong to the program
TITLE = [('TxtTitleTop', 0xC329), ('Txt1Player', 0xC341), ('Txt2Players', 0xC34E), (None, 0xC35A),
         ('TxtCopyright', 0xC366), ('TxtAllRights', 0xC37F)]
# (names of the strings in one vramQueue entry, label, address, with a ghost picture?)
ATTRACT = [
    (('TxtNameHeader',), None, 0xC5E7, 0),
    (('TxtRedCharacter',), 'AttractText1', 0xC5FF, 1), (('TxtRedNickname',), 'AttractText2', 0xC60E, 0),
    (('TxtPinkCharacter',), 'AttractText3', 0xC619, 1), (('TxtPinkNickname',), 'AttractText4', 0xC628, 0),
    (('TxtBlueCharacter',), 'AttractText5', 0xC632, 1), (('TxtBlueNickname',), 'AttractText6', 0xC641, 0),
    (('TxtOrangeCharacter',), 'AttractText7', 0xC64C, 1), (('TxtOrangeNickname',), 'AttractText8', 0xC65B, 0),
    (('TxtDotPoints', 'TxtPelletPoints', None), 'AttractText9', 0xC666, 0)]
PAUSE = 0xCA91
READY = (0xCBD2, ('TxtReady', 'TxtPlayer', 'TxtOne', 'TxtTwo'))
GAMEOVER = (0xCE01, ('TxtGame', 'TxtOver', 'TxtPlayer', 'TxtOne', 'TxtTwo'))
PANEL = (('TxtHiScore', 0xE4B6), ('Txt1Up', 0xE4C1), ('Txt2Up', 0xE4C7))
BLINK = (('Txt1Up', 0xD052), ('Txt2Up', 0xD05B))
PALETTES = {'TxtPlayer': 2, 'TxtOne': 2, 'TxtTwo': 2}                       # sprite palettes, others: 0
INDEX_LIMIT = 256                             # the title strings are read with an 8 bit index
HEADER = '''; Pac-Man texts. Edit, then: python tools/text_tool.py import, assemble.bat (or: make texts)
;
; The fonts have different characters ("·" is the small dot):
;   normal  A-Z 0-9 space - / . · " ©
;   panel   1 2 P U H I - S C O R E space           (white, side panel and title)
;   blue    K I M A G U R E " O S · space
;   white   P L A Y E R O N T W G M V space         (sprites)
;   red     G A M E O V R Y D ! space               (sprites)
; {DOT} {PELLET} = pictures, {$41} = any tile by number: background tiles (left half of gfx/sheet_00.png), sprite tiles for the
; sprite fonts (right half). Not $00 and $FF.
; New letters: draw the tile and name it before the texts, e.g.   char normal Ж = $80
; "at column,row" is the place of the first character on the title screens (32 columns, 30 rows); texts made of sprites: pixels.
; "at center,row" computes the column. Texts without "at" have a fixed place.
; "max" is the room for the text. Colours belong to areas of the screen and do not move with a text.
; Sprites: the console shows at most 8 of them on a line; shorter texts are filled with empty sprites.
; Not here because they are pictures: the logos PAC-MAN and namcot, the points of the ghosts and fruit.
'''


def u16(prg, a):
    return prg[a - 0xC000] << 8 | prg[a - 0xBFFF]


def until(prg, a, ends):
    out = []
    while prg[a - 0xC000] not in ends:
        out.append(prg[a - 0xC000])
        a += 1
    return out, a


def split_place(addr):
    if not 0x2000 <= addr < 0x23C0:
        raise ToolError('no texts at the original addresses of this ROM')
    return (addr - 0x2000) % 32, (addr - 0x2000) // 32


def strip(tiles, font):
    """without the empty tiles that fill a fixed slot"""
    tiles = list(tiles)
    while tiles and tiles[-1] == FONTS[font][' ']:
        tiles.pop()
    return tiles


def from_prg(prg):
    """-> ({name: tiles}, {name: (x, y)}); name None + address: kept as it is"""
    texts, places = {}, {}

    def put(name, a, tiles):
        key = name or 'raw%04X' % a
        texts[key], places[key] = tiles, split_place(u16(prg, a))

    def block(a, names):
        """sprite texts: tiles, attributes, positions, lengths"""
        sizes = [TEXTS[n][1] for n in names]
        p = a
        for n, size in zip(names, sizes):
            texts[n] = strip(prg[p - 0xC000:p - 0xC000 + size], TEXTS[n][0])
            p += size
        p += sum(sizes)
        for n in names[:-1]:
            places[n] = (prg[p - 0xC000], prg[p - 0xBFFF])
            p += 2

    for name, a in TITLE:
        tiles, _ = until(prg, a + 2, (END,))
        put(name, a, tiles[len(MENU_PREFIX.get(name, ())):])
    for names, _, a, _ in ATTRACT:
        for name in names:
            tiles, e = until(prg, a + 2, (0, END))
            put(name, a, tiles)
            a = e + 1
    texts['TxtPause'] = until(prg, PAUSE, (END,))[0]
    block(*READY)
    block(*GAMEOVER)
    for name, a in PANEL:
        put(name, a, strip(prg[a - 0xBFFD:a - 0xBFFD + prg[a - 0xBFFE]], 'panel'))
    return texts, places


def to_text(texts, places):
    out = [HEADER]
    font_now = None
    for name, (font, room, moves, comment) in TEXTS.items():
        back = {t: c for c, t in FONTS[font].items()}
        back.update({t: '{%s}' % n for n, t in ESCAPES.items() if t not in back})
        text = '"%s"' % ''.join(back.get(t, '{$%02X}' % t) for t in texts[name])
        at = ' at %d,%d' % places[name] if moves else ''
        if font != font_now:
            out += ([''] if font_now else []) + ['font ' + font]
            font_now = font
        out.append('%-18s = %-41s ; max %d: %s' % (name, text + at, room, comment))
    return '\n'.join(out) + '\n'


def from_text(source, original, original_places):
    fonts = {f: dict(m) for f, m in FONTS.items()}
    texts, places, seen = dict(original), dict(original_places), set()
    for ln, line in enumerate(source.lstrip('\ufeff').splitlines(), 1):
        where = 'line %d' % ln
        if not line.strip() or line.lstrip().startswith(';'):
            continue
        m = re.match(r'\s*font\s+(\w+)\s*(;.*)?$', line)
        if m:                                 # a heading for the reader; the font of a text is fixed
            if m.group(1) not in fonts:
                raise ToolError('%s: unknown font %s' % (where, m.group(1)))
            continue
        m = re.match(r'\s*char\s+(\w+)\s+(\S)\s*=\s*\$([0-9A-Fa-f]{2})\s*(;.*)?$', line)
        if m:
            t = int(m.group(3), 16)
            if m.group(1) not in fonts or m.group(2) in '{}"' or t in (0, END):
                raise ToolError('%s: unknown font, or a character or tile that cannot be used' % where)
            fonts[m.group(1)][m.group(2)] = t
            continue
        m = re.match(r'\s*(\w+)\s*=\s*"(.*)"(?:\s+at\s+(\d+|center)\s*,\s*(\d+))?\s*(;[^"]*)?$', line)
        if not m or m.group(1) not in TEXTS or m.group(1) in seen:
            raise ToolError('%s: expected Name = "TEXT" with a known name, once: %s' % (where, line.strip()))
        name = m.group(1)
        seen.add(name)
        font, room, moves, _ = TEXTS[name]
        tiles = []
        for part in re.findall(r'\{[^}]*\}|.', m.group(2)):
            if part in fonts[font]:
                t = fonts[font][part]
            elif part[1:-1] in ESCAPES and font not in SPRITE_FONTS:
                t = ESCAPES[part[1:-1]]
            elif re.match(r'\{\$[0-9A-Fa-f]{2}\}$', part):
                t = int(part[2:4], 16)
            else:
                raise ToolError('%s: the font "%s" has no character %s' % (where, font, part))
            if t in (0, END):
                raise ToolError('%s: tile $%02X marks the end of a text' % (where, t))
            tiles.append(t)
        if not 0 < len(tiles) <= room:
            raise ToolError('%s: %s has %d characters, allowed are 1-%d' % (where, name, len(tiles), room))
        texts[name] = tiles
        if m.group(3):
            if not moves:
                raise ToolError('%s: the place of %s is fixed' % (where, name))
            sprite = font in SPRITE_FONTS
            width = 8 * len(tiles) if sprite else len(tiles)
            x = int(m.group(3)) if m.group(3) != 'center' else \
                (8 + 176 - width) // 2 if sprite else (MAX_COLS - width) // 2
            places[name] = x, int(m.group(4))
        if moves:
            x, y = places[name]
            if font in SPRITE_FONTS:
                fits = x + 8 * room <= 256 and y <= 231
            else:
                fits = x + len(tiles) <= MAX_COLS and y < MAX_ROWS
            if not fits:
                raise ToolError('%s: %s does not fit on the screen at %d,%d' % (where, name, x, y))
    missing = [n for n in TEXTS if n not in seen]
    if missing:
        raise ToolError('missing: ' + ', '.join(missing))
    size = sum(len(texts[n or 'raw%04X' % a]) + 3 + len(MENU_PREFIX.get(n, ())) for n, a in TITLE)
    if size > INDEX_LIMIT:
        raise ToolError('the texts of the title have %d bytes, the program can read %d' % (size, INDEX_LIMIT))
    return texts, places


def to_inc(texts, places):
    names = {BLACK: 'TILE_BLACK', 0x5C: 'TILE_CURSOR'}
    backs = {f: {t: c for c, t in m.items()} for f, m in FONTS.items()}

    def byte(tiles, font=None, end=()):
        parts, run = [], ''
        for t in tiles:
            if font == 'normal' and (chr(t).isalnum() and t < 0x80 or t == 0x20):
                run += chr(t)
                continue
            if run:
                parts.append('"%s"' % run)
                run = ''
            parts.append(names.get(t, '$%02X' % t))
        if run:
            parts.append('"%s"' % run)
        text = ''.join(backs[font].get(t, '') for t in tiles) if font else ''
        line = '  .byte ' + ', '.join(parts + list(end))
        return '%-62s ; %s' % (line, text) if text.strip() else line

    def addr(name):
        x, y = places[name]
        return '  .dbyt NT0+%d*NT_ROW+%d' % (y, x)

    def pad(name):
        font, room, _, _ = TEXTS[name]
        return (texts[name] + [FONTS[font][' ']] * room)[:room]

    out = {f: ['; Generated by tools/disasm.py (original) or tools/text_tool.py import (texts/strings.txt)', ''] for f in FILES}
    o = out['text/title.inc']
    for name, a in TITLE:
        key = name or 'raw%04X' % a
        o += [addr(key), byte(MENU_PREFIX.get(name, []) + texts[key], TEXTS[name][0] if name else None, ['TEXT_END'])]
    o = out['text/attract.inc']
    o += ['; vramQueue strings; $00 after the end: with a ghost picture', '']
    for strings, label, a, ghost in ATTRACT:
        if label:
            o.append(label + ':')
        for k, name in enumerate(strings):
            key = name or next(r for r in texts if r.startswith('raw') and 'raw%04X' % a < r < 'raw%04X' % (a + 0x40))
            last = k + 1 == len(strings)
            o += [addr(key), byte(texts[key], TEXTS[name][0] if name else None, ['QUEUE_END' if last else 'QUEUE_NEXT'])]
        if ghost:
            o.append('  .byte 0')
    out['text/pause.inc'] += [byte(texts['TxtPause'], 'normal', ['QUEUE_END']), 'PauseTextOff:',
                              '  .res %d, TILE_BLACK' % len(texts['TxtPause']), '  .byte QUEUE_END']
    for f, prefix, (_, strings) in (('ready', 'Ready', READY), ('gameover', 'GameOver', GAMEOVER)):
        o = out['text/%s.inc' % f]
        o += [byte(pad(n), TEXTS[n][0]) for n in strings]
        o += [prefix + 'Attrs:'] + ['  .res %d, %d' % (TEXTS[n][1], PALETTES.get(n, 0)) for n in strings]
        o += ['%-62s ; X, Y of each text; ONE and TWO share the last one' % (prefix + 'TextPos:')]
        o += ['  .byte %d, %d' % places[n] for n in strings[:-1]]
        o += [prefix + 'TextLengths:', '  .byte ' + ', '.join(str(TEXTS[n][1]) for n in strings[:-1])]
    for f, (name, _) in zip(('text/blink1.inc', 'text/blink2.inc'), BLINK):
        out[f].append(byte(pad(name), 'panel'))
    o = out['text/panel.inc']
    o += ['; address, length, tiles', '']
    for name, _ in PANEL:
        tiles = pad(name) if name != 'TxtHiScore' else texts[name]
        o += (['PanelText2UP:'] if name == 'Txt2Up' else []) + [addr(name), '  .byte %d' % len(tiles), byte(tiles, 'panel')]
    return {f: '\n'.join(x) + '\n' for f, x in out.items()}


def write_inc(texts, places, out):
    for path, text in to_inc(texts, places).items():
        p = os.path.join(out, 'src', path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['export', 'import'])
    ap.add_argument('--rom', default=os.path.join(ROOT, ROM_NAME))
    ap.add_argument('--texts', default=os.path.join(ROOT, 'texts', 'strings.txt'))
    ap.add_argument('--out', default=ROOT)
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    data = from_prg(read_prg(a.rom))
    if a.cmd == 'export':
        export_file(a.texts, to_text(*data), a.force)
        return
    write_inc(*from_text(open(a.texts, encoding='utf-8').read(), *data), a.out)
    print('imported %s -> src/text/*.inc' % a.texts)


if __name__ == '__main__':
    try:
        main()
    except ToolError as e:
        sys.exit('text_tool: %s' % e)
