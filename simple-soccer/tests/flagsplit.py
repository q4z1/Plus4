#!/usr/bin/env python3
"""flagsplit.py - the title's flags in plus4emu, every change of team on
both sides: each flag has a second shared colour of its own ($FF17, set by
title.s's split in the frame's row above it). Luca 08.12.: Brazil's
yellow went red for a frame as the team changed, then back, then the new
flag - change, prep, show_values and show_rows took over a frame under
the music's interrupt, the loop's split came too late, and that frame
showed both flags in the logo's red.

Each team from the first to the last, away then home, one step right at
a time: the ten pictures after the push each show either flag as it was
before or as it is after, nothing else (the other one unchanged). A line
for each wrong change, the wrong pictures to WORK/flagsplit-*.png.

    tests/flagsplit.py [teams]

TRACE=side:from (e.g. TRACE=1:36): instead, that one change (the side's
team from 'from' one step right) followed every 4 us - the routine the PC
is in, with the raster line, as it changes (the music's zero page
interrupt left out): where a frame's time goes."""
import bisect
import ctypes
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from twoplayer import P4Emu, labels, WORK  # noqa: E402
from PIL import Image  # noqa: E402

UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8
T_TEAM = 0xFCEA                         # (title.s t_team: K_CH + 3)
TEAM_ROW = 5                            # (t_row: the home team's line)
BOX = [(70, 128, 122, 154), (262, 160, 314, 186)]   # each flag's frame in the picture
lab = labels()


def push(emu, bits):
    emu.joy(1, bits)
    emu.wait(4)
    emu.joy(1, 0)
    emu.wait(6)


def crops(emu):
    p = os.path.join(WORK, 'flagsplit-now.png')
    emu.png(p)
    im = Image.open(p).convert('RGB')
    return [im.crop(b).tobytes() for b in BOX], im


def to_side(emu, side):
    for _ in range(8):
        r = emu.mem(lab['t_row'], 1)[0]
        if r == TEAM_ROW + side:
            return
        push(emu, DOWN if r < TEAM_ROW + side else UP)
    sys.exit('the stick not to the team\'s line')


def to_team(emu, side, team):
    for _ in range(45):
        t = emu.mem(T_TEAM + side, 1)[0]
        if t == team:
            return
        push(emu, RIGHT if t < team else LEFT)


def trace(emu, side, frm):
    names = {}
    for line in open(os.path.join(HERE, '..', 'build', 'simple-soccer.lbl')):
        p = line.split()
        if len(p) == 3 and '@' not in p[2]:
            names.setdefault(int(p[1], 16), p[2][1:])
    addrs = sorted(names)
    to_side(emu, side)
    to_team(emu, side, frm)
    emu.wait(40)
    L, vm = emu.e.lib, emu.e.vm
    L.Plus4VM_GetProgramCounter.restype = ctypes.c_uint16
    emu.joy(1, RIGHT)
    last = None
    for t in range(60000):
        emu.e._ok(L.Plus4VM_Run(vm, ctypes.c_size_t(4)))
        if t == 12500:
            emu.joy(1, 0)
        pc = L.Plus4VM_GetProgramCounter(vm)
        if pc < 0x200:                  # (the music's interrupt)
            continue
        w = names[addrs[bisect.bisect_right(addrs, pc) - 1]]
        if w != last:
            print('%6d us line %3d  %s' % (4 * t, L.Plus4VM_GetVideoPositionY(vm), w))
            last = w


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    emu = P4Emu()
    bad = 0
    try:
        for _ in range(400):            # the title
            emu.wait(50)
            if emu.mem(0xFFFE, 2) == [lab['synth'], 0] and emu.mem(0xFF06, 1)[0] == 0x1B:
                break
        else:
            sys.exit('no title')
        emu.wait(50)
        if os.environ.get('TRACE'):
            side, frm = map(int, os.environ['TRACE'].split(':'))
            trace(emu, side, frm)
            return 0
        changes = 0
        for side in (1, 0):             # (the away team first: it ends on
            to_side(emu, side)          # the last, so the home one gets past
                                        # it to the first - left, one team
                                        # cannot step over the other)
            to_team(emu, side, 0)
            emu.wait(30)
            first, done = emu.mem(T_TEAM + side, 1)[0], changes
            while True:
                t = emu.mem(T_TEAM + side, 1)[0]
                if t >= n - 1:
                    break
                before, _ = crops(emu)
                emu.joy(1, RIGHT)
                seen = []
                for f in range(10):
                    emu.wait(1)
                    if f == 3:
                        emu.joy(1, 0)
                    seen.append(crops(emu))
                emu.wait(25)
                after, _ = crops(emu)
                now = emu.mem(T_TEAM + side, 1)[0]
                if now <= t:            # (the away team past the last: the
                    break               # home one has it)
                changes += 1
                wrong = [f for f, (c, _) in enumerate(seen)
                         if c[side] not in (before[side], after[side]) or c[1 - side] != before[1 - side]]
                if wrong:
                    bad += 1
                    print('side %d, team %d to %d: wrong pictures %s' % (side, t, now, wrong), flush=True)
                    seen[wrong[0]][1].save(os.path.join(WORK, 'flagsplit-%d-%d.png' % (side, t)))
            print('side %d: from team %d, %d changes' % (side, first, changes - done), flush=True)
        print('%d changes, %d wrong' % (changes, bad))
    finally:
        emu.stop()
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
