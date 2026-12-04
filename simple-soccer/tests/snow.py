#!/usr/bin/env python3
"""snow.py [pictures] [d64] - "snow" in a match, in plus4emu: the real TED
draws a pixel of colour $7F where one of its colour registers is written
while that colour is drawn (plus4emu does too; VICE and Yape do not).
The match from the disk (one player, the title's first choices), then
counts such pixels in each picture, by where they are; the first picture
with them goes to WORK/snow.png. Luca 04.12.: a dot in the border below
the pitch - the interrupt wrote the border's black with each picture.
None of the match's pictures has colour $7F, so any is snow."""
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import twoplayer  # noqa: E402
from twoplayer import P4Emu, labels, WORK  # noqa: E402

SNOW = (214, 255, 161)                  # $7F as plus4emu's decoder draws it
n = int(sys.argv[1]) if len(sys.argv) > 1 else 600
if len(sys.argv) > 2:
    twoplayer.D64 = os.path.abspath(sys.argv[2])
lab = labels()
emu = P4Emu()
try:
    for _ in range(400):                # the title
        emu.wait(50)
        if emu.mem(0xFFFE, 2) == [lab['synth'], 0] and emu.mem(0xFF06, 1)[0] == 0x1B:
            break
    else:
        sys.exit('no title')
    emu.wait(100)
    emu.joy(1, 16)                      # fire let go: the match
    emu.wait(8)
    emu.joy(1, 0)
    for _ in range(100):                # the match's interrupt in
        emu.wait(25)
        if emu.mem(0xFFFE, 2) == [lab['irq'] & 255, lab['irq'] >> 8]:
            break
    else:
        sys.exit('no match')
    pos = collections.Counter()
    pics = 0
    for i in range(n):
        emu.wait(1)
        p = emu.e.pixels()
        pts = [(y, x) for y in range(288) for x in range(384) if p[y][x] == SNOW]
        if pts:
            if not pics:
                emu.png(os.path.join(WORK, 'snow.png'))
            pics += 1
            pos.update(pts)
    print('%d of %d pictures with snow' % (pics, n))
    border = emu.mem(0xFF19, 1)[0] & 0x7F
    print('border %02x (black: 00)' % border)
    for (y, x), c in sorted(pos.items())[:20]:
        print('  line %3d, column %3d: %d pictures' % (y, x, c))
    sys.exit(1 if pics or border else 0)
finally:
    emu.stop()
