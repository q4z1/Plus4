#!/usr/bin/env python3
"""
mkdata.py - the game's data, from the text files in data/, as assembly

Writes build/gen/data.s (the tables) and build/gen/data.inc (their sizes
and the colours, for the code):

  pitch_map    the ground's rows, 79 character codes each (data/pitch.txt),
               in pieces (seg*_*), and its colour rows (cmap*) -
               overlapped where one ends as another begins
  seg*_*       the ground as it is shown (data/rows.txt), cut into NSEG
               segments: for each, each of its rows' place in pitch_map
               (less the segment's first column, seg_at)
  pitch_font   its characters, 8 bytes each, multicolour
  img_*        the figures (data/sprites.txt), cut to what they cover and
               shifted to each of the four pixels in a character, ready
               to go into the characters under them: each one's head
               (its columns; one for all alike)
  pix_*        and its pixels, in one pool (fig_pix)
  keep_tab     for a byte of a figure's pixels, the bits it leaves of
               what is under it (on a page of its own)
  atan_tab     the angle of a move from its steps: 0 along x .. 64 along
               y, by the larger of |dx|, |dy| (16-31: the smaller ones
               doubled up to it, the ratio the same) and the smaller -
               (big - 16) * 32 + small; with |dy| the larger, 64 less
               it (play.s angle). The angle
               Sensible Soccer steers by, linear in dy/dx rather than a
               true arc tangent
  sin_tab      127 * sin, 256 steps to a circle (signed); with TEMPO
               (game.inc, the environment's) 7: * 7 / 8
  lib_*        the formations (data/tactics.txt), for the title, which
               copies the two the teams play into play.s's tac_*: for
               each and each player (0-10 the team at the bottom, 11-21
               the one at the top) his area (lib_ix: each area once, as
               most come again in other formations) - its corner and how
               far across it he goes for each pixel the ball goes (x /
               510, y / 641, times 256); the corner's high bytes together
               in lib_hh (x's in bits 0-1, y's in 2-3)

The colours are the TED's nearest to the C64's (VICE's "pepto" palette
against the one Yape shows, tools/yape-pal.txt).
"""
import math
import functools
import os
import random
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'data')
GEN = os.path.join(HERE, '..', 'build', 'gen')

C64 = ['000000', 'ffffff', '68372b', '70a4b2', '6f3d86', '588d43', '352879', 'b8c76f',
       '6f4f25', '433900', '9a6759', '444444', '6c6c6c', '9ad284', '6c5eb5', '959595']


def ted_palette():
    pal = []
    for line in open(os.path.join(HERE, 'yape-pal.txt')):
        if re.match(r'^[0-9a-f]{2} [0-9a-f]{2} [0-9a-f]{2}', line):
            pal.append(tuple(int(x, 16) for x in line.split()[:3]))
    return pal


def ted_of(c64, hues=range(16)):
    """The TED colour byte nearest to a C64 colour; hues limits the hue
    (a multicolour cell's own colour can only be 0-7)."""
    pal = ted_palette()
    want = tuple(int(C64[c64][i:i + 2], 16) for i in (0, 2, 4))
    best = None
    for lum in range(8):
        for hue in hues:
            if hue == 0 and lum:
                continue                # black has one luminance
            r, g, b = pal[lum * 16 + hue]
            d = (r - want[0]) ** 2 + (g - want[1]) ** 2 + (b - want[2]) ** 2
            if best is None or d < best[0]:
                best = (d, lum << 4 | hue)
    return best[1]


# The boards along the top of the pitch, in place of the C64's: the
# game's name twice on black, its letters two cells wide (the C64's were
# one, too narrow for an M) and each in a colour of its own, and boards
# in one colour round them. Their characters take codes the ground
# does not use.
BOARD_ROW = 8
BOARD_WIDTH = 71                # cells 0-70 (the benches' grass after)
BOARD_TEXT = 'SIMPLE SOCCER'
GLYPHS = {                      # 7 x 6 multicolour pixels, a gap after
    'S': ['.XXXXX.', 'XX.....', '.XXXXX.', '.....XX', '.....XX', 'XXXXXX.'],
    'I': ['XXXXXX.', '..XX...', '..XX...', '..XX...', '..XX...', 'XXXXXX.'],
    'M': ['XX...XX', 'XXX.XXX', 'XX.X.XX', 'XX...XX', 'XX...XX', 'XX...XX'],
    'P': ['XXXXXX.', 'XX...XX', 'XX...XX', 'XXXXXX.', 'XX.....', 'XX.....'],
    'L': ['XX.....', 'XX.....', 'XX.....', 'XX.....', 'XX.....', 'XXXXXXX'],
    'E': ['XXXXXXX', 'XX.....', 'XXXXX..', 'XX.....', 'XX.....', 'XXXXXXX'],
    'O': ['.XXXXX.', 'XX...XX', 'XX...XX', 'XX...XX', 'XX...XX', '.XXXXX.'],
    'C': ['.XXXXX.', 'XX...XX', 'XX.....', 'XX.....', 'XX...XX', '.XXXXX.'],
    'R': ['XXXXXX.', 'XX...XX', 'XX...XX', 'XXXXXX.', 'XX..XX.', 'XX...XX'],
}
# (TED hue, luminance) of each letter: warm and cool, the second name the
# other way round; the board between
WARM = [(7, 7), (7, 6), (7, 5), (2, 6), (2, 5), (2, 4)]
COOL = [(3, 7), (3, 6), (3, 5), (6, 6), (6, 5), (6, 4)]
PLAIN = (6, 3)
# the crowd: a shirt colour each, the cell's own (the C64 has them all white)
CROWD = [(2, 4), (2, 6), (6, 4), (6, 6), (3, 6), (4, 4), (4, 6), (7, 7), (7, 5), (1, 7),
         (3, 4), (5, 7)]
CROWD_CHARS = {0x01, 0x03, 0x04, 0x05, 0x07, 0xCF, 0xD0, 0xD1, 0xD2}


# The title's characters (hires, a colour each cell): a 5 x 7 font by
# ASCII code, and the boards' wide letters at twice the size, four cells
# each, for the name
FONT5 = {
    'A': '.XXX. X...X X...X XXXXX X...X X...X X...X',
    'B': 'XXXX. X...X X...X XXXX. X...X X...X XXXX.',
    'C': '.XXX. X...X X.... X.... X.... X...X .XXX.',
    'D': 'XXXX. X...X X...X X...X X...X X...X XXXX.',
    'E': 'XXXXX X.... X.... XXXX. X.... X.... XXXXX',
    'F': 'XXXXX X.... X.... XXXX. X.... X.... X....',
    'G': '.XXX. X...X X.... X.XXX X...X X...X .XXXX',
    'H': 'X...X X...X X...X XXXXX X...X X...X X...X',
    'I': '.XXX. ..X.. ..X.. ..X.. ..X.. ..X.. .XXX.',
    'J': '..XXX ...X. ...X. ...X. ...X. X..X. .XX..',
    'K': 'X...X X..X. X.X.. XX... X.X.. X..X. X...X',
    'L': 'X.... X.... X.... X.... X.... X.... XXXXX',
    'M': 'X...X XX.XX X.X.X X.X.X X...X X...X X...X',
    'N': 'X...X XX..X X.X.X X..XX X...X X...X X...X',
    'O': '.XXX. X...X X...X X...X X...X X...X .XXX.',
    'P': 'XXXX. X...X X...X XXXX. X.... X.... X....',
    'Q': '.XXX. X...X X...X X...X X.X.X X..X. .XX.X',
    'R': 'XXXX. X...X X...X XXXX. X.X.. X..X. X...X',
    'S': '.XXXX X.... X.... .XXX. ....X ....X XXXX.',
    'T': 'XXXXX ..X.. ..X.. ..X.. ..X.. ..X.. ..X..',
    'U': 'X...X X...X X...X X...X X...X X...X .XXX.',
    'V': 'X...X X...X X...X X...X X...X .X.X. ..X..',
    'W': 'X...X X...X X...X X.X.X X.X.X X.X.X .X.X.',
    'X': 'X...X X...X .X.X. ..X.. .X.X. X...X X...X',
    'Y': 'X...X X...X .X.X. ..X.. ..X.. ..X.. ..X..',
    'Z': 'XXXXX ....X ...X. ..X.. .X... X.... XXXXX',
    '0': '.XXX. X...X X..XX X.X.X XX..X X...X .XXX.',
    '1': '..X.. .XX.. ..X.. ..X.. ..X.. ..X.. .XXX.',
    '2': '.XXX. X...X ....X ...X. ..X.. .X... XXXXX',
    '3': 'XXXXX ...X. ..X.. ...X. ....X X...X .XXX.',
    '4': '...X. ..XX. .X.X. X..X. XXXXX ...X. ...X.',
    '5': 'XXXXX X.... XXXX. ....X ....X X...X .XXX.',
    '6': '..XX. .X... X.... XXXX. X...X X...X .XXX.',
    '7': 'XXXXX ....X ...X. ..X.. .X... .X... .X...',
    '8': '.XXX. X...X X...X .XXX. X...X X...X .XXX.',
    '9': '.XXX. X...X X...X .XXXX ....X ...X. .XX..',
    '/': '....X ...X. ...X. ..X.. .X... .X... X....',
    '<': '...X. ..X.. .X... X.... .X... ..X.. ...X.',
    '>': '.X... ..X.. ...X. ....X ...X. ..X.. .X...',
    '-': '..... ..... ..... XXXXX ..... ..... .....',
    '.': '..... ..... ..... ..... ..... .XX.. .XX..',
    ':': '..... .XX.. .XX.. ..... .XX.. .XX.. .....',
    '!': '..X.. ..X.. ..X.. ..X.. ..X.. ..... ..X..',
    '&': '.XX.. X..X. X.X.. .X... X.X.X X..X. .XX.X',
    '(': '...X. ..X.. .X... .X... .X... ..X.. ...X.',
    ')': '.X... ..X.. ...X. ...X. ...X. ..X.. .X...',
}
LOGO_LETTERS = 'SIMPLECOR'           # their four cells each from code 96


# letters the bold of title_font runs together - W's three strokes a
# block at the bottom, M's at the top: drawn bold by hand, as the C64's
# own characters have them, a pixel wider than the rest
BOLD5 = {
    'W': '''.XX...XX .XX...XX .XX...XX .XX.X.XX .XXXXXXX .XXX.XXX .XX...XX''',
    'M': '''.XX...XX .XXX.XXX .XXXXXXX .XX.X.XX .XX...XX .XX...XX .XX...XX''',
}


def title_font():
    """the title's characters from code 32: the font (32-95), the
    letters of the name at twice the size (96 on, four each: top left,
    top right, bottom left, bottom right) - in the flags' file
    (tools/mkflags.py): the title alone needs them"""
    font = bytearray(8 * (96 + 4 * len(LOGO_LETTERS) - 32))
    for ch, rows in FONT5.items():
        c = ord(ch) - 32
        for y, row in enumerate(rows.split()):
            b = sum(1 << (6 - x) for x, v in enumerate(row) if v == 'X')
            # bold: each line ORed with itself a pixel on - its strokes two
            # pixels wide, two between the letters (thin, it was lost on the
            # pages' green, said Luca)
            font[c * 8 + y] = b | (b >> 1)
    for ch, rows in BOLD5.items():      # (drawn bold by hand)
        c = ord(ch) - 32
        for y, row in enumerate(rows.split()):
            font[c * 8 + y] = int(row.replace('X', '1').replace('.', '0'), 2)
    for k, ch in enumerate(LOGO_LETTERS):
        big = [[0] * 16 for _ in range(16)]
        for y, row in enumerate(GLYPHS[ch]):
            for x, v in enumerate(row):
                if v == 'X':
                    for dy in range(2):
                        for dx in range(2):
                            big[2 + 2 * y + dy][1 + 2 * x + dx] = 1
        for q, (qx, qy) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
            c = 96 + 4 * k + q - 32
            for y in range(8):
                font[c * 8 + y] = sum(big[qy + y][qx + x] << (7 - x) for x in range(8))
    # the cup between the name's words, multicolour (title.s CUP_CODE):
    # four characters at [ \ ] ^, which the text has no use for
    c = ord('[') - 32
    font[c * 8:c * 8 + 32] = bytes(CUP_CHARS)
    return font


# The name at the top of the title (title.s's logo: name, hue_of, CUP_TOP,
# CUP_FOOT) - the boot's loading screen shows it too, in the same place
LOGO_NAME = 'SIMPLE SOCCER'
LOGO_HUES = (7, 7, 2, 2, 4, 4, 7, 6, 6, 3, 3, 5, 5)
LOGO_CUP = (0x77, 0x57)                 # gold, lighter above as the letters
LOGO_CODE = 0x40                        # the boot's: its letters' first code


def boot_logo(out, data):
    """build/gen/logo.inc (its sizes) and logodata.inc (the bytes) for the
    boot: the name's characters (the title's: four a letter, then the
    cup's), the codes and colours of its two rows - as title.s draws it"""
    font = title_font()
    chars = bytearray()
    for k in range(len(LOGO_LETTERS)):
        c = 96 + 4 * k - 32
        chars += font[c * 8:c * 8 + 32]
    c = ord('[') - 32
    chars += font[c * 8:c * 8 + 32]
    cup = LOGO_CODE + 4 * len(LOGO_LETTERS)
    codes, cols = [[], []], [[], []]
    for x, ch in enumerate(LOGO_NAME):
        first = cup if ch == ' ' else LOGO_CODE + 4 * LOGO_LETTERS.index(ch)
        top = LOGO_CUP[0] if ch == ' ' else LOGO_HUES[x] | 0x70
        foot = LOGO_CUP[1] if ch == ' ' else top & 0x57
        for row in range(2):
            codes[row] += [first + 2 * row, first + 2 * row + 1]
            cols[row] += [(top, foot)[row]] * 2
    out.write('; made by tools/mkdata.py - do not edit\n\n')
    out.write('LOGO_CODE   = $%02X             ; its characters\' first code\n' % LOGO_CODE)
    out.write('LOGO_N      = %d              ; characters\n' % (len(chars) // 8))
    out.write('LOGO_W      = %d              ; columns\n' % len(codes[0]))
    data.write('; made by tools/mkdata.py - do not edit\n\n')
    for name, rows in (('logo_chars', [chars]), ('logo_codes', codes), ('logo_cols', cols)):
        data.write(name + ':\n')
        for r in rows:
            hexrows(data, bytes(r))


CUP_CHARS = (0x00, 0x0F, 0x3F, 0x4F, 0x4F, 0x2F, 0x1F, 0x0F,
             0x00, 0xF0, 0xFC, 0xF2, 0xF2, 0xF4, 0xF8, 0xF0,
             0x07, 0x03, 0x01, 0x01, 0x03, 0x07, 0x0F, 0x0F,
             0xE0, 0xC0, 0x80, 0x80, 0xC0, 0xE0, 0xF0, 0xF0)


# The wave in the stands: these spectators raised a pixel by turns - in
# a row they stand side by side in this order, so the raise runs along it
WAVE = [(0x05, 0), (0x03, 1), (0x04, 2), (0xCF, 0), (0xD0, 1), (0xD1, 0), (0xD2, 1)]


def mc(hue, lum):
    """a multicolour cell's own colour (bit 3: multicolour)"""
    return lum << 4 | hue | 0x08


def ground():
    return [bytearray.fromhex(l.strip()) for l in open(os.path.join(DATA, 'pitch.txt'))
            if l.strip() and not l.startswith('#')]


def board_chars():
    """code -> eight bytes for the boards' characters, and the codes in
    order: the letters' halves, black, the plain board"""
    rows = ground()
    rows[BOARD_ROW][:BOARD_WIDTH] = bytes(BOARD_WIDTH)
    used = set(b for r in rows for b in r)
    free = [c for c in range(1, 256) if c not in used]
    letters = sorted(set(BOARD_TEXT) - {' '})
    shapes = {}
    for ch in letters:
        g = [l + '.' for l in GLYPHS[ch]]
        for half in range(2):
            # the letter in the cell's colour (%11) on black (%10), a black
            # line above and below
            shapes[(ch, half)] = [0xAA] + [
                sum((3 if l[half * 4 + p] == 'X' else 2) << (6 - 2 * p) for p in range(4))
                for l in g] + [0xAA]
    shapes['black'] = [0xAA] * 8
    shapes['plain'] = [0xAA] + [0xFF] * 6 + [0xAA]
    codes = dict(zip(sorted(shapes, key=str), free))
    return codes, shapes


def board_row():
    """the cells of the board row and their colours"""
    codes, _ = board_chars()
    cells, cols = [], []

    def name(sweep):
        cells.append(codes['black'])
        cols.append(mc(1, 7))
        i = 0
        for ch in BOARD_TEXT:
            if ch == ' ':
                cells.append(codes['black'])
                cols.append(mc(1, 7))
                sweep = COOL if sweep is WARM else WARM
                i = 0
                continue
            for half in range(2):
                cells.append(codes[(ch, half)])
                cols.append(mc(*sweep[i]))
            i += 1
        cells.append(codes['black'])
        cols.append(mc(1, 7))
    def plain(n):
        cells.extend([codes['plain']] * n)
        cols.extend([mc(*PLAIN)] * n)
    plain(4)
    name(WARM)
    plain(9)
    name(COOL)
    plain(4)
    assert len(cells) == BOARD_WIDTH, len(cells)
    return bytes(cells), cols


def board_pitch():
    rows = ground()
    rows[BOARD_ROW][:BOARD_WIDTH] = board_row()[0]
    return [bytes(r) for r in rows]


def pitch():
    return compact()[0]


@functools.lru_cache(None)
def compact():
    """the ground and its characters with the codes it uses only, in
    their order from 0 on (the map leaves a few dozen of the 256 unused:
    a shorter font), those alike in their pixels as one - and old code ->
    new"""
    rows, font = ground_and_font()
    # characters alike in all their pixels one code (but the wave's: the
    # interrupt changes them)
    wave = set(c for c, _ in WAVE)
    first, same = {}, {}
    for c in sorted(set(c for r in rows for c in r) | {0}):
        same[c] = c if c in wave else first.setdefault(bytes(font[c * 8:c * 8 + 8]), c)
    used = sorted(set(same.values()))
    new = {c: used.index(same[c]) for c in same}
    return ([bytes(new[c] for c in r) for r in rows],
            bytes(b for c in used for b in font[c * 8:c * 8 + 8]), new)


# The goals without the shadows they cast: the band of black below each
# goal and the wedge right of its right post gone, and the posts, shaded
# black in places, light all the way down. Only black pixels change (the
# nets, the lines stay). (pixel rows of the band, of the wedge and the
# right post; the right post's x; the left post's x and rows)
GOAL_SHADOWS = [(range(109, 116), range(88, 109), 158, 124, range(107, 109)),   # top
                (range(477, 484), range(464, 477), 158, 123, range(464, 477))]  # bottom

# Which shadows the goals cast: 'c64' the C64's as they are in its
# ground (the user, 26.11.: exactly Nick's again, to see it once more),
# 'own' the C64's taken away (GOAL_SHADOWS) and those of goal_shade()
# instead.
GOAL_LOOK = 'c64'
# but the top goal's right post light down to the goal line as the rest
# of it (the C64's is black on the line's two rows: the user)
C64_POSTS = {(158, 107): 1, (158, 108): 1}

# And shadows of their own instead (the user: better than the C64's), as
# the goals' shape casts them with the light from the top left as the
# players' shadows have it: the crossbar's GOAL_SHADE lines down and as
# many pixels right of the goal line, and the posts' between - only on
# grass, in the black dither the top net's inside already has (pixels
# with x + y even), the lines, the posts and the nets in front. At the
# top the band in front of the goal and right of the right post the
# shadow of the net's side; at the bottom the floor under the net (seen
# through it) and the side's shadow right of it. (each goal's goal line,
# the ground row of its net's back, the height of the back's top as a
# share of the crossbar's, the band in front or the floor under the net;
# the posts' x)
GOAL_SHADE = 4
GOAL_SHAPES = [(107, 98, 0.75, 'front'), (466, 476, 0, 'under')]
GOAL_POSTS = (123, 158)


def goal_shade(px):
    """the pixels the goals' shadows darken: {(x, y): 2}, px(x, y) the
    ground's pixels"""
    d = GOAL_SHADE
    left, right = GOAL_POSTS
    out = {}

    def shade(x, y):
        if px(x, y) == 0 and (x + y) % 2 == 0:
            out[(x, y)] = 2
    for line, back, top, where in GOAL_SHAPES:
        if where == 'front':
            for t in range(2, d + 1):           # (the line two rows thick)
                for x in range(left + t, right + t + 1):
                    shade(x, line + t)
        else:
            for y in range(line + 1, back + 1):
                for x in range(left + min(y - line, d), right):
                    shade(x, y)
        # the side: the triangle between the right post's foot, its top's
        # shadow and the back's top's
        pts = [(right, line), (right + d, line + d),
               (right + round(d * top), back + round(d * top))]
        for y in range(min(p[1] for p in pts), max(p[1] for p in pts) + 1):
            xs = [x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                  for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])
                  if y0 != y1 and min(y0, y1) <= y <= max(y0, y1)]
            for x in range(right + 1, int(round(max(xs))) + 1 if xs else 0):
                shade(x, y)
    return out


@functools.lru_cache(None)
def ground_and_font():
    """the ground (79 x 68 codes: pitch.txt's 67 and one more) and its
    characters, the boards in and the goals' shadows gone - cells changed
    get codes of their own"""
    rows = [bytearray(r) for r in board_pitch()]
    # the benches where BENCHES says, from the C64's places (C64_BENCHES),
    # the tunnel between them - the three in the middle of the halfway
    # line (the user)
    old = {(y, x): rows[y][x] for y in range(len(rows)) for x in range(73, 78)}
    for (c64, _, _, _), (top, bottom, left, right) in zip(C64_BENCHES, BENCHES):
        for y in range(c64, c64 + 8):
            rows[y][left:right + 1] = bytes(5)
    for (c64, _, _, _), (top, bottom, left, right) in zip(C64_BENCHES, BENCHES):
        for dy in range(bottom - top + 1):
            rows[top + dy][left:right + 1] = bytes(old[c64 + dy, x] for x in range(left, right + 1))
    # the bottom right corner (Luca): the C64's map ends at row 66's column
    # 72 - after it, in its last six cells, its table of the rows' places
    # (0, 79, 158, ...), never shown there: the crowd as two rows up. And
    # rows.txt shows row 9 (the board's shadow) between rows 62 and 63,
    # where the stand on the right of the boards has its heads and its
    # crowd: a gap of grass there, with the right-hand board's first cell.
    # That row there one of its own: the shadow on the left, the heads on
    # the right, one row lower than in 62 (grass there now) - the stand
    # one row higher than the one on the left, as the C64's, and as at
    # the top
    rows[66][73:79] = rows[64][73:79]
    rows.append(bytearray(rows[9]))
    rows[67][73:79] = rows[62][73:79]
    rows[62][73:79] = bytes(6)
    font = base_chars()
    # and the boards' gap beside them as well (the user): the board above
    # it ending BOARD_UP lines higher (its lines alike every second one),
    # the one below beginning BOARD_ON lines higher, its first line more
    cells = {}
    bx = BOARD_X * 4

    def at(x, y):
        return font[rows[y // 8][x // 4] * 8 + y % 8] >> (6 - 2 * (x % 4)) & 3
    top_end, low_top = BOARD_GAP
    for y in range(top_end - 24, top_end + 1):
        for x in range(bx, bx + 4):
            cells[x, y] = at(x, y + BOARD_UP)
    for y in range(low_top - BOARD_ON, low_top):
        for x in range(bx, bx + 4):
            cells[x, y] = at(x, low_top)
    used = set(c for r in rows for c in r)
    for (cx, cy) in sorted(set((x // 4, y // 8) for x, y in cells)):
        data = bytearray(font[rows[cy][cx] * 8:rows[cy][cx] * 8 + 8])
        for (x, y), v in cells.items():
            if (x // 4, y // 8) == (cx, cy):
                sh = 6 - 2 * (x % 4)
                data[y % 8] = data[y % 8] & ~(3 << sh) & 255 | v << sh
        code = next(k for k in range(1, 256) if k not in used)
        used.add(code)
        font[code * 8:code * 8 + 8] = data
        rows[cy][cx] = code

    def px(x, y):
        b = font[rows[y // 8][x // 4] * 8 + y % 8]
        return b >> (6 - 2 * (x % 4)) & 3
    canvas = {}
    for band, wedge, post, left, left_rows in GOAL_SHADOWS:
        x0, x1 = 30 * 4, 44 * 4
        old = {(x, y): px(x, y) for y in list(band) + list(wedge) for x in range(x0, x1)}
        new = dict(old)
        for x in range(x0, x1):
            for y in band:
                if old[(x, y)] == 2:
                    new[(x, y)] = 0
            for y in wedge:
                if x > post and old[(x, y)] == 2:
                    new[(x, y)] = 0
                if x == post and old[(x, y)] == 2:
                    new[(x, y)] = 1         # (the post: light)
        for y in left_rows:
            old.setdefault((left, y), px(left, y))
            if old[(left, y)] == 2:
                new[(left, y)] = 1
        canvas.update({k: v for k, v in new.items() if v != old[k]})

    def paint(canvas):
        """the pixels in canvas into the ground: each cell changed the code
        of a character alike if there is one, else one of its own"""
        cells = {}
        for (x, y), v in canvas.items():
            cells.setdefault((x // 4, y // 8), {})[(x % 4, y % 8)] = v
        used = set(c for r in rows for c in r)
        free = [c for c in range(1, 256) if c not in used]
        made = {bytes(font[c * 8:c * 8 + 8]): c for c in sorted(used, reverse=True)
                if c not in CROWD_CHARS}
        for (cx, cy), ch in sorted(cells.items()):
            c = rows[cy][cx]
            data = bytearray(font[c * 8:c * 8 + 8])
            for (px_, py), v in ch.items():
                sh = 6 - 2 * px_
                data[py] = data[py] & ~(3 << sh) & 255 | v << sh
            data = bytes(data)
            if data not in made:
                made[data] = free.pop(0)
                font[made[data] * 8:made[data] * 8 + 8] = data
            rows[cy][cx] = made[data]
    if GOAL_LOOK == 'own':
        paint(canvas)
        paint(goal_shade(px))
    else:
        paint(C64_POSTS)
    # characters alike in their pixels one code (but the crowd's and the
    # wave's: they get colours and moves of their own) - the C64's goal
    # shadows keep codes the benches and the tunnel need
    keep = CROWD_CHARS | set(c for c, _ in WAVE)
    first = {}
    for r in rows:
        for x, c in enumerate(r):
            if c not in keep:
                r[x] = first.setdefault(bytes(font[c * 8:c * 8 + 8]), c)
    # the benches facing the pitch: on the C64 the people on them face the
    # crowd - each bench mirrored across, its cells and each cell's pixels
    def mirror(data):
        return bytes(((v & 3) << 6) | ((v >> 2 & 3) << 4) | ((v >> 4 & 3) << 2) | (v >> 6)
                     for v in data)
    used = set(c for r in rows for c in r)
    free = [c for c in range(1, 256) if c not in used]
    pattern = {bytes(font[c * 8:c * 8 + 8]): c for c in sorted(used, reverse=True)}
    for top, bottom, left, right in BENCHES:
        for y in range(top, bottom + 1):
            old = [rows[y][x] for x in range(left, right + 1)]
            for i, c in enumerate(reversed(old)):
                data = mirror(font[c * 8:c * 8 + 8])
                if data not in pattern:
                    pattern[data] = free.pop(0)
                    font[pattern[data] * 8:pattern[data] * 8 + 8] = data
                rows[y][left + i] = pattern[data]
    # the C64's codes the benches no longer show free again
    used = set(c for r in rows for c in r)
    free = [c for c in range(1, 256) if c not in used]
    pattern = {d: c for d, c in pattern.items() if c in used}
    # their roofs a corrugated canopy (Luca: white coffins, all of one
    # light colour): in a colour of their own (colours: ROOF_COL), dark
    # ribs every four lines and a dark back edge, the front edge light; the
    # coaches' suits their own colours (COACH_COLS) - in the characters only the
    # benches use, no more of them
    outside = set(rows[y][x] for y in range(len(rows)) for x in range(len(rows[y]))
                  if not any(t <= y <= b and l <= x <= r for t, b, l, r in BENCHES))
    done = set()
    for top, bottom, left, right in BENCHES:
        # the bench's end at the bottom, below the last one sitting - the
        # C64's seat, mirrored by the shadow (the user: a burst ball)
        for cx, xs in SEAT_END:
            c = rows[top + 7][cx]
            data = bytearray(font[c * 8:c * 8 + 8])
            for py in range(8):
                for x in xs:
                    data[py] &= ~(3 << (6 - 2 * x)) & 255
            data = bytes(data)
            if data not in pattern:
                pattern[data] = free.pop(0)
                font[pattern[data] * 8:pattern[data] * 8 + 8] = data
            rows[top + 7][cx] = pattern[data]
        # the roof drawn anew, the same at both ends (the user: the C64's
        # block left bits at its foot): dark ribs (RIBS), the front edge
        # light, the side wall at the back dark - its shadow below gone,
        # grass (the user)
        for y in range(top, top + ROOF_H):
            for cx in range(ROOF[0] // 4, right + 1):
                data = bytearray(font[rows[y][cx] * 8:rows[y][cx] * 8 + 8])
                for py in range(8):
                    line = (y - top) * 8 + py
                    for x in range(4):
                        rx = cx * 4 + x - ROOF[0]
                        if not 0 <= rx < ROOF[1]:
                            continue
                        sh = 6 - 2 * x
                        v = (1 if rx == 0 else
                             2 if rx == ROOF[1] - 1 or line % 4 in RIBS else 3)
                        foot = line - (ROOF_H * 8 - len(WALL))
                        if foot >= 0:       # (its wall below it)
                            v = 2 if rx <= WALL[foot] else 0
                        data[py] = data[py] & ~(3 << sh) & 255 | v << sh
                data = bytes(data)
                if data not in pattern:
                    pattern[data] = free.pop(0)
                    font[pattern[data] * 8:pattern[data] * 8 + 8] = data
                rows[y][cx] = pattern[data]
        for (dy, cx, py0, xs) in COACH:
            c = rows[top + dy][cx]
            if c in outside or (c, 'coach') in done:
                continue
            done.add((c, 'coach'))
            for py in range(py0, 8):
                b = font[c * 8 + py]
                for x in xs:
                    sh = 6 - 2 * x
                    if b >> sh & 3 == 1:
                        b |= 3 << sh
                font[c * 8 + py] = b
    # the tunnel between the benches (Luca: the teams went off into thin
    # air): their roof on across the gap, its mouth black in front of it,
    # steps going down in it
    # - the teams come out of it and go into it (play.s TUN_X). Its rows
    # alike, with the benches' colours (colours) and roof - a player never reaches
    # the roof, nor the cells coloured, so restore's white harms nothing
    used = set(c for r in rows for c in r)
    free = [c for c in range(1, 256) if c not in used]
    pattern = {bytes(font[c * 8:c * 8 + 8]): c for c in sorted(used, reverse=True)}
    src = rows[BENCHES[0][0] + 4]
    for y in TUNNEL_ROWS:
        for cx in range(TUNNEL_COL, len(rows[y])):
            data = bytearray(font[src[cx] * 8:src[cx] * 8 + 8])
            for py in range(8):
                for x in range(4):
                    rx = cx * 4 + x - ROOF[0]
                    sh = 6 - 2 * x
                    v = 2 if rx < 0 else 0 if rx >= ROOF[1] else data[py] >> sh & 3
                    if cx * 4 + x in TUNNEL_STEPS:
                        v = 1
                    if not TUNNEL_LINES[0] <= y * 8 + py <= TUNNEL_LINES[1]:
                        v = 0           # (narrower: the user)
                    data[py] = data[py] & ~(3 << sh) & 255 | v << sh
            data = bytes(data)
            if data not in pattern:
                pattern[data] = free.pop(0)
                font[pattern[data] * 8:pattern[data] * 8 + 8] = data
            rows[y][cx] = pattern[data]
    return [bytes(r) for r in rows], font


# the benches (rows top-bottom, columns left-right of the ground's cells),
# their roofs (multicolour pixels: the first across, how wide) - the C64's
# a row lower and higher, eight rows each (no shadow below), and the
# tunnel's three between them, a row apart: all in the middle of the
# halfway line, lines 291 and 292 of pitch.txt (the user)
C64_BENCHES = [(25, 33, 73, 77), (37, 45, 73, 77)]
BENCHES = [(26, 33, 73, 77), (39, 46, 73, 77)]
TUNNEL_ROWS = range(35, 38)
TUNNEL_LINES = (284, 299)       # (its first line and last in them)
ROOF = (75 * 4 + 2, 8)
ROOF_H = 8                      # (rows from the bench's top: its colours, its roof)
# the roofs' ribs: lines 0 and 3 of every four - a rib at the top and the
# bottom, two lines thick between (mirrored about the halfway line)
RIBS = (0, 3)
SEAT_END = [(74, range(4)), (75, range(2))]     # (its row 7: cells, pixels gone)
# the wall at the roof's foot, as the C64's (the user: it showed the bench
# a little in 3D): its last lines dark, so far across from the front edge
WALL = (7, 6, 6, 5, 5, 4)
# the coach's suit below his face: (row from the top, column, from line,
# pixels) - his legs share a cell with the first ones on the bench
COACH = [(1, 73, 5, range(4)), (1, 74, 4, range(4)), (2, 74, 0, range(2))]
# the boards' gap beside them: the C64's last line of the board above it
# and first one of the board below, how much higher they end and begin
BOARD_X = 71
BOARD_GAP = (247, 345)
BOARD_UP = 6
BOARD_ON = 3
TUNNEL_COL = 72
# its steps down (the user's wish): their edges light, a pixel of each of
# its columns before the roof - one character for all three
TUNNEL_STEPS = {TUNNEL_COL * 4 + 4 * k for k in range(3)}
ROOF_COL = mc(6, 3)             # blue
COACH_COLS = [mc(2, 3), ROOF_COL]   # the coaches' suits: red, blue (the user)
BENCH_FROM = 73 - 40 + 1        # (engine.s tint: the benches' colours from
                                # this column of the view on - SCR_W)


def colours():
    """the cells' own colours where they are not white: [(row, 79
    colours)] - the crowd's shirts, the boards"""
    rnd = random.Random(1)
    rows = ground_and_font()[0]         # (the codes as they were)
    white = ted_of(1, range(8)) | 0x08
    out = []
    for y, r in enumerate(rows):
        cols = [white] * len(r)
        for x, c in enumerate(r):
            if c in CROWD_CHARS:
                cols[x] = mc(*rnd.choice(CROWD))
        if y == BOARD_ROW:
            cols[:BOARD_WIDTH] = board_row()[1]
        for (top, bottom, left, right), coach in zip(BENCHES, COACH_COLS):
            if top <= y < top + ROOF_H or y in TUNNEL_ROWS and coach == COACH_COLS[0]:
                cols[73:75] = [coach] * 2
                cols[75:right + 1] = [ROOF_COL] * (right - 74)
        if any(c != white for c in cols):
            out.append((y, cols))
    return out


def bench_row(y):
    """row y one of the benches' or the tunnel's"""
    return y in TUNNEL_ROWS or any(t <= y < t + ROOF_H for t, _, _, _ in BENCHES)


def unique_tints():
    """colours()'s rows, each alike one once: [(its first row, colours)] -
    the benches' last (from BENCH_TINT on: engine.s tint)"""
    out = []
    for bench in (False, True):
        for y, cols in colours():
            if bench_row(y) == bench and all(c != cols for _, c in out):
                out.append((y, cols))
    return out


def tint_of():
    """each ground row with colours of its own: its number in unique_tints"""
    rows = [c for _, c in unique_tints()]
    return {y: rows.index(cols) for y, cols in colours()}


def chars():
    return compact()[1]


def base_chars():
    txt = open(os.path.join(DATA, 'chars.txt')).read()
    font = bytearray(256 * 8)
    for m in re.finditer(r'char ([0-9a-f]{2})\n((?:[.bkw]{4}\n){8})', txt):
        c = int(m.group(1), 16)
        for y, line in enumerate(m.group(2).split()):
            v = 0
            for p in line:
                v = v << 2 | '.bkw'.index(p)
            font[c * 8 + y] = v
    # the ground's white (the lines, the nets, the flags) in the shared
    # light colour, as the players' skin and the ball are: a cell a shirt
    # colours has nothing under it to change. Only the crowd keeps its
    # shirts in the cell's own colour - no player gets there.
    for c in range(256):
        if c not in CROWD_CHARS:
            font[c * 8:c * 8 + 8] = bytes(light11(b) for b in font[c * 8:c * 8 + 8])
    codes, shapes = board_chars()
    for k, c in codes.items():
        font[c * 8:c * 8 + 8] = bytes(shapes[k])
    return font


# The figures, in the order of their numbers in the game (game.inc IMG_):
# a player running in eight directions, from up clockwise, three steps
# each (the C64's sprite blocks; the third step is its fourth block),
# then the ball.
RUN_BASE = [0x20, 0x24, 0x28, 0x2C, 0x30, 0x34, 0x38, 0x3C]
# Then the ball turning (four pictures), and its shadow (its own colour
# black, from the C64's).
RUN_FRAMES = [b + f for b in RUN_BASE for f in (0, 1, 3)]
# Then the poses: lying feet first (sliding tackles, one each way), the
# keeper's dives (our own: level in the air, one each way), down on the ground,
# holding the ball up, a throw-in (our own: facing right, the ball
# held and thrown, then the same facing left) and a header's jump (our
# own, facing down - every way)
POSES = [('SLIDE_A', 0x4E), ('SLIDE_B', 0x52), ('DIVE_A', 0x64), ('DIVE_B', 0x65),
         ('DOWN', 0x59), ('HOLD', 0x5A),
         ('THROW_RA', 0x60), ('THROW_RB', 0x61), ('THROW_LA', 0x62), ('THROW_LB', 0x63),
         ('JUMP', 0x66)]
THROWS = {0x60, 0x61, 0x62, 0x63}
# the poses with a shadow below them, as the running ones (the others
# lie on the ground); the dives' our own, apart on the ground below the
# body - Luca 03.12.: to see he is in the air, as the ball's shadow shows
SHADOWED = {0x5A, 0x64, 0x65, 0x66}
# Then the figures of the score and the minute shown while the ball is
# dead: digits 3 x 7 multicolour pixels, and a dash, drawn like players
DIGITS = {
    '0': ['ccc', 'c.c', 'c.c', 'c.c', 'c.c', 'c.c', 'ccc'],
    '1': ['.c.', 'cc.', '.c.', '.c.', '.c.', '.c.', 'ccc'],
    '2': ['ccc', '..c', '..c', 'ccc', 'c..', 'c..', 'ccc'],
    '3': ['ccc', '..c', '..c', '.cc', '..c', '..c', 'ccc'],
    '4': ['c.c', 'c.c', 'c.c', 'ccc', '..c', '..c', '..c'],
    '5': ['ccc', 'c..', 'c..', 'ccc', '..c', '..c', 'ccc'],
    '6': ['ccc', 'c..', 'c..', 'ccc', 'c.c', 'c.c', 'ccc'],
    '7': ['ccc', '..c', '..c', '.c.', '.c.', '.c.', '.c.'],
    '8': ['ccc', 'c.c', 'c.c', 'ccc', 'c.c', 'c.c', 'ccc'],
    '9': ['ccc', 'c.c', 'c.c', 'ccc', '..c', '..c', 'ccc'],
    '-': ['...', '...', '...', 'ccc', '...', '...', '...'],
    '#': ['ccc', 'ccc', 'ccc', 'ccc', 'ccc'],     # a card: yellow or red
    '.': ['c', 'c'],                              # a throw-in's, corner's aim
    # the letters of a whistle's reason (O and S: the digits 0 and 5)
    'D': ['cc.', 'c.c', 'c.c', 'c.c', 'c.c', 'c.c', 'cc.'],
    'F': ['ccc', 'c..', 'c..', 'cc.', 'c..', 'c..', 'c..'],
    'I': ['ccc', '.c.', '.c.', '.c.', '.c.', '.c.', 'ccc'],
    'E': ['ccc', 'c..', 'c..', 'cc.', 'c..', 'c..', 'ccc'],
    'U': ['c.c', 'c.c', 'c.c', 'c.c', 'c.c', 'c.c', 'ccc'],
    'L': ['c..', 'c..', 'c..', 'c..', 'c..', 'c..', 'ccc'],
    'B': ['cc.', 'c.c', 'c.c', 'cc.', 'c.c', 'c.c', 'cc.'],
    'T': ['ccc', '.c.', '.c.', '.c.', '.c.', '.c.', '.c.'],
    'C': ['ccc', 'c..', 'c..', 'c..', 'c..', 'c..', 'ccc'],
    'H': ['c.c', 'c.c', 'c.c', 'ccc', 'c.c', 'c.c', 'c.c'],
}
DIGIT_ORDER = '0123456789-#.DFIEULBTCH'


def digit_pic(ch):
    """a digit as a sprite: 12 x 21, its pixels in the cell's colour, a
    black edge round them so it reads over the grass and the lines"""
    rows = [['.'] * 12 for _ in range(21)]
    for y, line in enumerate(DIGITS[ch]):
        for x, v in enumerate(line):
            if v == 'c':
                rows[y + 1][x + 1] = 'c'
    for y in range(21):
        for x in range(12):
            if rows[y][x] == '.' and any(0 <= y + dy < 21 and 0 <= x + dx < 12
                                         and rows[y + dy][x + dx] == 'c'
                                         for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                rows[y][x] = 'k'
    return [''.join(r) for r in rows]


IMAGES = RUN_FRAMES + [0x40, 0x41, 0x42, 0x43, 0x54] + [b for _, b in POSES] \
    + ['digit' + ch for ch in DIGIT_ORDER]
BLACK = {0x54}
BALL_IMAGES = {0x40, 0x41, 0x42, 0x43}  # white in the shared light colour



# empty lines before a column's pixels and after them: over grass the
# draw copies whole cells, at most 7 lines more than the pixels
PAD = 7


def has11(b):
    return any(b >> (2 * p) & 3 == 3 for p in range(4))


def light11(b):
    """b with its pixels in the cell's colour (%11) in the shared light
    colour (%01)"""
    for p in range(4):
        if b >> (2 * p) & 3 == 3:
            b &= ~(2 << (2 * p))
    return b


def black_socks(pic):
    """A player with his socks black, not in his shirt's colour: below the
    shirt (line 8 on) nothing that takes the cell's colour - the cells at
    his feet, over the lines and next to the ball, stay white"""
    return pic[:8] + [l.replace('c', 'k') for l in pic[8:]]


def sprites():
    txt = open(os.path.join(DATA, 'sprites.txt')).read()
    return {int(m.group(1), 16): m.group(2).split()
            for m in re.finditer(r'sprite ([0-9a-f]{2})\n((?:[.sck]{12}\n){21})', txt)}


def throw_pic(pic, stand):
    """A throw-in's picture as the running ones: black socks (its last
    line), and below them the shadow of one standing (stand's), no wider
    than he is"""
    pic = no_shadow(pic)
    body = [i for i, l in enumerate(pic) if 's' in l or 'c' in l]
    pic[body[-1]] = pic[body[-1]].replace('c', 'k')
    feet = [i for i, l in enumerate(stand) if 's' in l or 'c' in l][-1]
    shadow = [l for l in stand[feet + 1:] if l.strip('.')]
    return small_shadow(pic[:body[-1] + 1] + shadow + pic[body[-1] + 1 + len(shadow):])


def small_shadow(pic):
    """A player with the C64's shadow, but no wider than he is: the lines
    below the last with skin or shirt in it only where his columns are -
    never a column of characters for the shadow alone, and the same
    shadow at every shift"""
    body = [i for i, l in enumerate(pic) if 's' in l or 'c' in l]
    if not body:
        return pic
    xs = [x for l in pic[:body[-1] + 1] for x, v in enumerate(l) if v != '.']
    lo, hi = min(xs), max(xs)
    return pic[:body[-1] + 1] + [''.join(v if lo <= x <= hi else '.' for x, v in enumerate(l))
                                 for l in pic[body[-1] + 1:]]


def no_shadow(pic):
    """A player without his shadow: the black below the last line with
    skin or shirt in it gone - no cell of the ground under it darkened"""
    body = [i for i, l in enumerate(pic) if 's' in l or 'c' in l]
    if not body:
        return pic
    return pic[:body[-1] + 1] + ['.' * len(pic[0])] * (len(pic) - body[-1] - 1)


def figure(pic, black=False, light=False):
    """A sprite cut to its pixels: (ox, oy, records): its first column and
    row in the sprite, and for each shift 0-3 (pixels to the right in its
    first character) the bytes the draw takes - the number of columns,
    where their pixels start (from the record's first byte), then per
    column its first line, its lines, the first and the last line with a
    pixel in the cell's colour (from the first line; 255, 0 none) and
    the bits to keep of what is under them (a column only as tall as its
    pixels go); then the columns' pixels one after the other, PAD empty
    lines before each and after the last."""
    rows = [i for i, l in enumerate(pic) if l.strip('.')]
    cols = [i for i in range(12) if any(l[i] != '.' for l in pic)]
    oy, h = rows[0], rows[-1] - rows[0] + 1
    # four rows of cells at most, from any line of the first (engine.s:
    # fig_draw's z_nf)
    assert h <= 25, 'a figure over 25 lines'
    ox, w = cols[0], cols[-1] - cols[0] + 1
    # the shadow: black below the last line with skin or shirt in it. A
    # column at the right with nothing but shadow in it is left out - a
    # column costs the draw as much as a full one, and the shadow is a
    # little shorter for it
    body = [i for i, l in enumerate(pic) if 's' in l or 'c' in l]
    last_body = body[-1] if body else len(pic)
    recs = []
    for s in range(4):
        ncol = (s + w + 3) // 4
        while ncol > 1 and not any(
                pic[y][x] != '.' for y in range(oy, min(oy + h, last_body + 1))
                for x in range((ncol - 1) * 4 - s + ox, ncol * 4 - s + ox) if ox <= x < ox + w):
            ncol -= 1
        out, pix = [ncol, 0], [0] * PAD
        for c in range(ncol):
            data, keep = [], []
            for y in range(oy, oy + h):
                d = k = 0
                for p in range(4):
                    x = c * 4 + p - s + ox
                    v = '.skc'.index(pic[y][x]) if ox <= x < ox + w else 0
                    if black and v == 3:
                        v = 2
                    if light and v == 3:
                        v = 1
                    d = d << 2 | v      # s %01 skin, k %10 black, c %11 the cell's colour
                    k = k << 2 | (0 if v else 3)
                data.append(d)
                keep.append(k)
            top = next(i for i in range(h) if keep[i] != 0xFF)
            bot = max(i for i in range(h) if keep[i] != 0xFF) + 1
            # the lines with pixels in the cell's colour (the shirt):
            # the first and the last, from top; none: 255, 0
            col = [i - top for i in range(top, bot) if has11(data[i])]
            ctop, cbot = (col[0], col[-1]) if col else (255, 0)
            # PAD empty lines before the pixels and after them (those
            # between two columns are both's): over grass the draw copies
            # whole cells (engine.s, fig_draw)
            out += [top, bot - top, ctop, cbot] + keep[top:bot]
            pix += data[top:bot] + [0] * PAD
        out[1] = len(out) + PAD
        assert out[1] < 256
        recs.append(out + pix)
    return ox, oy, recs


def atan(dx, dy):
    if dx == 0 and dy == 0:
        return 0xFF
    if dy <= dx:
        return int(32 * dy / dx + 0.5)
    return 64 - int(32 * dx / dy + 0.5)


def shown_rows():
    """the ground as it is shown: for each of its rows, top to bottom,
    which row of pitch.txt it is"""
    out = []
    for line in open(os.path.join(DATA, 'rows.txt')):
        if not line.startswith('#'):
            out += [int(v) for v in line.split()]
    return out


def tactics():
    """[formation][player 0-21] = (x from, x slope, y from, y slope): the
    team at the bottom (0-10) has the second area of each line, the team
    at the top (11-21) the first"""
    forms = []
    for line in open(os.path.join(DATA, 'tactics.txt')):
        if line.startswith('formation'):
            forms.append([None] * 22)
        elif line.strip() and not line.startswith('#'):
            v = [int(x) for x in line.split()]
            pl = v[0] - 1
            for team, (x0, y0, x1, y1) in ((0, v[5:9]), (1, v[1:5])):
                forms[-1][team * 11 + pl] = (x0, min(255, round((x1 - x0 + 1) * 256 / 510)),
                                             y0, min(255, round((y1 - y0 + 1) * 256 / 641)))
    return forms


# The ground's rows in segments (engine.s fill: a segment at a time), the
# rows' pieces alike in one of them there once
NSEG = 4


def segments(rows, n):
    """where to cut the rows into n segments for the fewest bytes: the
    first column of each, and the rows' width"""
    w = len(rows[0])
    size = {(i, j): len(set(r[i:j] for r in rows)) * (j - i)
            for i in range(w) for j in range(i + 1, w + 1)}
    best = {(0, 0): (0, [])}
    for k in range(1, n + 1):
        for j in range(k, w + 1):
            best[k, j] = min((best[k - 1, i][0] + size[i, j], best[k - 1, i][1] + [i])
                             for i in range(k - 1, j) if (k - 1, i) in best)
    return best[n, w][1] + [w]


def overlapped(rows):
    """one string with each of rows in it, shorter than all of them one
    after the other where one row ends as another begins (greedy: the
    longest such overlap first) - and each row's place in it"""
    parts = []
    for r in dict.fromkeys(rows):
        if not any(r != o and r in o for o in rows):
            parts.append(r)

    def over(a, b):
        for k in range(min(len(a), len(b)) - 1, 0, -1):
            if a[-k:] == b[:k]:
                return k
        return 0
    while len(parts) > 1:
        k, i, j = max((over(a, b), i, j) for i, a in enumerate(parts)
                      for j, b in enumerate(parts) if i != j)
        if k == 0:
            break
        parts = [p for n, p in enumerate(parts) if n not in (i, j)] + [parts[i] + parts[j][k:]]
    packed = b''.join(parts)
    return packed, [packed.index(r) for r in rows]


def keep_of(d):
    """the bits of a character's byte that a figure's byte d leaves: the
    pixels where it has none"""
    return sum(3 << 2 * p for p in range(4) if not d >> 2 * p & 3)


def hexrows(out, data, per=16):
    for i in range(0, len(data), per):
        out.write('        .byte ' + ', '.join('$%02X' % b for b in data[i:i + per]) + '\n')


def main():
    os.makedirs(GEN, exist_ok=True)
    rows = pitch()
    h, w = len(rows), len(rows[0])
    with open(os.path.join(GEN, 'data.s'), 'w') as out:
        out.write('; made by tools/mkdata.py from data/ - do not edit\n\n')
        out.write('        .export _pitch_map, _pitch_font\n\n        .rodata\n')
        # the ground's rows cut into segments, each row's piece of each
        # (alike ones once), and the colour rows (tint), as one string
        tint = unique_tints()
        cuts = segments(rows, NSEG)
        pieces = [bytes(r[a:b]) for a, b in zip(cuts, cuts[1:]) for r in rows]
        # (the benches' from BENCH_FROM on only: engine.s tint takes them
        # white while the view is left of it)
        packed, at = overlapped(pieces + [bytes(c[BENCH_FROM:] if bench_row(y) else c)
                                          for y, c in tint])
        out.write('_pitch_map:             ; the pieces, overlapped\n')
        hexrows(out, packed, 40)
        shown = shown_rows()
        out.write('\n        .export seg_at, seg_lol, seg_loh, seg_hil, seg_hih, row_of\n        .rodata\n')
        # (the tables by the ground's rows, each row shown its row: rows
        # shown more than once, as the goal areas' are, once in them)
        out.write('row_of:                 ; each row shown: the ground\'s row\n')
        hexrows(out, bytes(shown))
        out.write('seg_at:  .byte ' + ', '.join(str(c) for c in cuts) + '    ; each one\'s first column\n')
        for x in ('lol', 'loh', 'hil', 'hih'):
            out.write('seg_%s: .byte ' % x + ', '.join('%s(seg%d_%s)' % ('<' if x[2] == 'l' else '>', k, x[:2])
                                                    for k in range(NSEG)) + '\n')
        for k, a in enumerate(cuts[:-1]):       # (the place less the first column)
            places = ['_pitch_map + %d' % (at[k * len(rows) + r] - a) for r in range(len(rows))]
            out.write('seg%d_lo: .lobytes ' % k + ', '.join(places) + '\n')
            out.write('seg%d_hi: .hibytes ' % k + ', '.join(places) + '\n')
        out.write('\n        .segment "FONTDATA"\n_pitch_font:\n')
        hexrows(out, chars())
        out.write('\n        .export la_codes, la_step, la_norm, la_up\n        .rodata\n')
        font = ground_and_font()[1]     # (WAVE's codes as they were)
        new = compact()[2]
        out.write('la_codes: .byte ' + ', '.join('$%02X' % new[c] for c, _ in WAVE) + '    ; the wave\'s\n')
        out.write('la_step:  .byte ' + ', '.join(str(k) for _, k in WAVE) + '    ; raised at\n')
        out.write('la_norm:                ; as they sit\n')
        hexrows(out, bytes(b for c, _ in WAVE for b in font[c * 8:c * 8 + 8]), 8)
        out.write('la_up:                  ; a pixel up\n')
        hexrows(out, bytes(b for c, _ in WAVE
                           for b in list(font[c * 8 + 1:c * 8 + 8]) + [font[c * 8 + 7]]), 8)
        out.write('\n        .export crow_of, cmap_lo, cmap_hi\n        .rodata\n')
        out.write('crow_of:                ; each row shown: its colours\' number, $FF white\n')
        idx = tint_of()
        hexrows(out, bytes(idx.get(y, 255) for y in shown))
        out.write('cmap_lo: .byte ' + ', '.join('<cmap%d' % i for i in range(len(tint))) + '\n')
        out.write('cmap_hi: .byte ' + ', '.join('>cmap%d' % i for i in range(len(tint))) + '\n')
        for i, (y, cols) in enumerate(tint):
            out.write('cmap%d = _pitch_map + %d   ; ground row %d\n'
                      % (i, at[len(pieces) + i] - (BENCH_FROM if bench_row(y) else 0), y))
        spr = sprites()
        figs = [figure(digit_pic(b[5]) if isinstance(b, str) else
                       black_socks(small_shadow(spr[b])) if b in RUN_FRAMES else
                       throw_pic(spr[b], spr[0x20]) if b in THROWS else
                       small_shadow(spr[b]) if b in SHADOWED else
                       no_shadow(spr[b]) if b in dict(POSES).values() else spr[b],
                       b in BLACK, b in BALL_IMAGES) for b in IMAGES]
        out.write('\n        .export img_ox, img_oy, img_lo, img_hi\n        .rodata\n')
        out.write('img_ox: .byte ' + ', '.join(str(f[0]) for f in figs) + '\n')
        out.write('img_oy: .byte ' + ', '.join(str(f[1]) for f in figs) + '\n')
        # each record's head (its columns and their bits to keep: one for
        # all the records with the same) apart from its pixels, which go
        # into one pool, column after column, record after record - the
        # FIG_PAD empty lines between two records' columns both's too
        heads, names, pool, pix_at = {}, [], [0] * PAD, []
        for f in figs:
            for rec in f[2]:
                n, i = rec[0], 2
                for _ in range(n):
                    i += 4 + rec[i + 1]
                assert rec[1] == i + PAD and rec[i:i + PAD] == [0] * PAD
                head, j, px = [n], 2, i + PAD
                for _ in range(n):      # (the bits to keep left out: keep_tab
                    h = rec[j + 1]      # has them for the pixels)
                    assert rec[j + 4:j + 4 + h] == [keep_of(d) for d in rec[px:px + h]]
                    head += rec[j:j + 4]
                    j += 4 + h
                    px += h + PAD
                head = tuple(head)
                names.append('fh%d' % heads.setdefault(head, len(heads)))
                pix_at.append(len(pool))
                pool += rec[i + PAD:]
        # the four record tables a page each (FIGTAB, at a fixed place):
        # fig_draw reads them by the record, up to 251 - as they lay where
        # the code before them ended, most reads went over a page (a cycle
        # more each), as many as the code's length had it (some 120 cycles
        # a turn more when 64 bytes of code went)
        assert len(names) <= 256
        gap = '        .res %d\n' % (256 - len(names))
        out.write('\n        .export pix_lo, pix_hi\n        .segment "FIGTAB"\n')
        out.write('img_lo: .lobytes ' + ', '.join(names) + '\n' + gap)
        out.write('img_hi: .hibytes ' + ', '.join(names) + '\n' + gap)
        out.write('pix_lo: .lobytes ' + ', '.join('fig_pix + %d' % a for a in pix_at) + '\n' + gap)
        out.write('pix_hi: .hibytes ' + ', '.join('fig_pix + %d' % a for a in pix_at) + '\n')
        out.write('.assert <img_lo = 0, error, "FIGTAB: not on a page"\n        .rodata\n')
        for head, k in heads.items():
            out.write('fh%d:\n' % k)
            hexrows(out, bytes(head))
        out.write('fig_pix:\n')
        hexrows(out, bytes(pool))
        out.write('\n        .export keep_tab\n        .segment "KEEPTAB"\n')
        out.write('keep_tab:               ; the bits a figure\'s byte leaves\n')
        hexrows(out, bytes(keep_of(d) for d in range(256)))
        out.write('\n        .export lib_ix, lib_x0l, lib_xs, lib_y0l, lib_ys, lib_hh\n        .segment "TITLE"\n')
        forms = tactics()
        assert all(t[0] >> 8 < 4 and t[2] >> 8 < 4 for form in forms for t in form)
        areas = []                      # (each area once: most come again)
        for form in forms:
            for t in form:
                if t not in areas:
                    areas.append(t)
        assert len(forms) * 22 <= 256 and len(areas) <= 256
        out.write('lib_ix:                 ; formation * 22 + player: his area\n')
        hexrows(out, bytes(areas.index(t) for form in forms for t in form), 22)
        for name, f in (('lib_x0l', lambda t: t[0] & 255), ('lib_xs', lambda t: t[1]),
                        ('lib_y0l', lambda t: t[2] & 255), ('lib_ys', lambda t: t[3]),
                        ('lib_hh', lambda t: t[0] >> 8 | (t[2] >> 8) << 2)):
            out.write(name + ':                ; the areas\n')
            hexrows(out, bytes(f(t) for t in areas), 22)
        out.write('\n        .export atan_tab, sin_tab\n        .segment "TABLES"\n')
        out.write('atan_tab:               ; (big - 16) * 32 + small\n')
        hexrows(out, bytes(atan(big, small) if small <= big else 0
                           for big in range(16, 32) for small in range(32)))
        # (TEMPO, game.inc: the play at TEMPO/8 of its pace - every step
        # that much shorter, by the table play.s aim makes them with)
        tempo = int(os.environ.get('TEMPO', '7'))
        out.write('sin_tab:                ; * %d / 8 (TEMPO)\n' % tempo)
        hexrows(out, bytes((int(round(32767 * tempo / 8 * math.sin(2 * math.pi * i / 256))) >> 8)
                           & 255 for i in range(256)))
    with open(os.path.join(GEN, 'logo.inc'), 'w') as out, \
            open(os.path.join(GEN, 'logodata.inc'), 'w') as data:
        boot_logo(out, data)
    with open(os.path.join(GEN, 'data.inc'), 'w') as out:
        out.write('; made by tools/mkdata.py from data/ - do not edit\n\n')
        out.write('MAP_W       = %d\nMAP_H       = %d            ; rows shown (seg*_*)\n'
                  % (w, len(shown_rows())))
        out.write('NSEG        = %d             ; the map\'s segments (seg_at)\n\n' % NSEG)
        out.write('IMAGES      = %d\n' % len(IMAGES))
        out.write('FIG_PAD     = %d             ; empty lines round a column\'s pixels\n' % PAD)
        out.write('IMG_BALL    = %d            ; four, turning\n' % IMAGES.index(0x40))
        out.write('IMG_SHADOW  = %d\n' % IMAGES.index(0x54))
        for name, b in POSES:
            out.write('IMG_%-8s= %d\n' % (name, IMAGES.index(b)))
        out.write('IMG_DIGIT   = %d            ; 0-9, then the dash\n' % IMAGES.index('digit0'))
        out.write('IMG_CARD    = %d            ; a referee\'s card\n' % IMAGES.index('digit#'))
        out.write('IMG_DOT     = %d            ; the aim\'s dot\n' % IMAGES.index('digit.'))
        out.write('IMG_LETTER  = %d            ; D F I E U L B T C H\n' % IMAGES.index('digitD'))
        out.write('COL_YELLOW  = $%02X           ; its colours, multicolour\n' % 0x6F)
        out.write('COL_RED     = $%02X\n' % 0x4A)
        out.write('COL_GRASS   = $%02X           ; C64 green\n' % ted_of(5))
        # the skin a little lighter than the C64's light red
        # the shared light colour: the lines, the ball and the players' skin
        skin = int(os.environ.get('COL_SHARED', '72'), 16)  # red, the lightest: near white
        out.write('COL_SKIN    = $%02X           ; the shared light colour: lines, ball, skin\n' % skin)
        out.write('COL_BLACK   = $%02X\n' % ted_of(0))
        out.write('BENCH_TINT  = %d             ; the benches\' colour rows, this one on (tint:\n'
                  '                            ; white while they are out of the view)\n'
                  % min(i for y, i in tint_of().items() if bench_row(y)))
        out.write('BENCH_COL   = %d            ; (their first column with its own colour)\n' % 73)
        out.write('COL_LINE    = $%02X           ; white, multicolour (the cells\' own)\n'
                  % (ted_of(1, range(8)) | 0x08))
        out.write('COL_TEAM1   = $%02X           ; cyan, multicolour\n' % (ted_of(3, range(8)) | 0x08))
        out.write('COL_TEAM2   = $%02X           ; yellow, multicolour\n' % (ted_of(7, range(8)) | 0x08))


if __name__ == '__main__':
    main()
