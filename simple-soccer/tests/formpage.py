#!/usr/bin/env python3
"""formpage.py - the title's second page (TEAM SETTINGS) in plus4emu, by
the joystick only. Luca 08.12.: LEAGUE with one player shows one team, but
the page asked for the formations of two - the computer's teams play
their own (cup.s side), so the away one changed nothing. Now:

  LEAGUE, one player: FORMATION only (the player's), the line under it
      empty, the stick past it (from MAIN SETTINGS up to the formation,
      down back, on to the team's line);
  MATCH: HOME FORMATION and AWAY FORMATION, both to be chosen.

Pictures: WORK/formpage-league.png, formpage-match.png."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from twoplayer import P4Emu, labels, WORK  # noqa: E402

UP, DOWN, LEFT, RIGHT, FIRE = 1, 2, 4, 8, 16
K_CH = 0xFCE7
TCODE = 0xEC00                          # (title.s: MAT2 + $400)
LINE_COL, LEN_ROW = 7, 5
MODES = {0: 'MATCH', 1: 'TRAINING', 2: 'LEAGUE'}
lab = labels()


def push(emu, bits):
    emu.joy(1, bits)
    emu.wait(4)
    emu.joy(1, 0)
    emu.wait(6)


def row(emu):
    return emu.mem(lab['t_row'], 1)[0]


def text(emu, r):
    return ''.join(chr(c) if 32 <= c < 96 else ' ' for c in emu.mem(TCODE + r * 40, 40)).rstrip()


def to_row(emu, want):
    for _ in range(8):
        r = row(emu)
        if r == want:
            return
        push(emu, DOWN if r < want else UP)
    sys.exit('the stick not to line %d (on %d)' % (want, row(emu)))


def to_mode(emu, mode):
    to_row(emu, 2)
    for _ in range(4):
        m = emu.mem(K_CH + 2, 1)[0]
        if m == mode:
            return
        push(emu, RIGHT if m < mode else LEFT)
    sys.exit('no mode %s' % MODES[mode])


def page2(emu, name):
    to_row(emu, 4)                      # TEAM SETTINGS >
    push(emu, RIGHT)
    emu.wait(10)
    assert emu.mem(lab['t_page'], 1)[0] == 1, 'not the second page'
    lines = [text(emu, LEN_ROW + i) for i in range(5)]
    print(name, '\n  ' + '\n  '.join(lines))
    emu.png(os.path.join(WORK, 'formpage-%s.png' % name))
    rows = []                           # the stick from TEAM SETTINGS up
    for _ in range(4):
        push(emu, UP)
        rows.append(row(emu))
    for _ in range(4):
        push(emu, DOWN)
        rows.append(row(emu))
    print('  the stick up and down:', rows)
    return lines, rows


emu = P4Emu()
ok = True
try:
    for _ in range(400):                # the title
        emu.wait(50)
        if emu.mem(0xFFFE, 2) == [lab['synth'], 0] and emu.mem(0xFF06, 1)[0] == 0x1B:
            break
    else:
        sys.exit('no title')
    emu.wait(50)
    assert emu.mem(K_CH + 1, 1)[0] == 0, 'two players: the test wants one'
    to_mode(emu, 2)
    lines, rows = page2(emu, 'league')
    ok &= lines[0].strip().startswith('FORMATION') and not lines[1].strip() \
        and 'MAIN SETTINGS' in lines[4]
    ok &= rows == [0, 0, 0, 0, 4, 5, 5, 5]    # (5: the team's line)
    to_row(emu, 4)
    push(emu, LEFT)                     # < MAIN SETTINGS
    emu.wait(10)
    to_mode(emu, 0)
    lines, rows = page2(emu, 'match')
    ok &= lines[0].strip().startswith('HOME FORMATION') and \
        lines[1].strip().startswith('AWAY FORMATION') and 'MAIN SETTINGS' in lines[4]
    ok &= rows == [1, 0, 0, 0, 1, 4, 5, 6]
    print('OK' if ok else 'FAILED')
    sys.exit(0 if ok else 1)
finally:
    emu.stop()
