#!/usr/bin/env python3
"""leaguesync.py [frames] [match|resume] - a league's match started in plus4emu, picture
by picture from the league's page's PLAY: the lines each frame has (a TV
loses its hold on a frame not 312 lines long) and the TED's registers.
Luca 08.12.: "starting a League match, in the passage from text to
graphics, the screen literally goes crazy".

Each frame: its lines (the decoder's line calls between two frames),
$FF06, $FF07, $FF12, $FF13, $FF14, $FF19, $FFFE/F; changed pictures go
to WORK/lsync-NNN.png. Fails if a frame's lines are not 312. "match": a
match from the title instead (the same start but for the title's way);
"resume": a match saved from its pause and taken up (CONTINUE), counted
from the fire on its pause page.
TRACE=n: from n frames after PLAY each raster line's jump and the PC.

Found 08.12.: main's plp after eng_init gave I back as before it - set on
a league's match (the title straight to chosen); play_init ran with the
interrupt held, the one of line 205 came at 304 and took it (low byte 48)
for the cut's, +16: five frames of 344 - 354 lines, no frame's end."""
import collections
import ctypes
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from twoplayer import P4Emu  # noqa: E402 (puts p4emu on the path)
import p4emu  # noqa: E402
from twoplayer import P4Emu, labels, WORK  # noqa: E402

K_CH = 0xFCE7
lines = collections.Counter()
_old = p4emu.P4emu._on_line


_oldf = p4emu.P4emu._on_frame
per = []                                # each frame's lines, as it ends


def _on_line(self, ud, n, data):
    lines['n'] += 1
    _old(self, ud, n, data)


def _on_frame(self, ud):
    per.append(lines['n'])
    lines['n'] = 0
    _oldf(self, ud)


p4emu.P4emu._on_line = _on_line
p4emu.P4emu._on_frame = _on_frame
lab = labels()
T = __import__('re').findall(r'^\s+team "([^"]+)"', open(os.path.join(HERE, '..', 'title.s')).read(), __import__('re').M)
GER, BRA = T.index('GERMANY'), T.index('BRAZIL')
n_frames = int(sys.argv[1]) if len(sys.argv) > 1 else 400
MATCH = 'match' in sys.argv[2:]        # a match from the title instead
RESUME = 'resume' in sys.argv[2:]      # a match saved and taken up


def page(emu):
    return emu.mem(0xFF13, 1)[0] & 0xFC == 0xE0 and emu.mem(0xFF06, 1)[0] & 0x10  # (its font)


def press(emu, bits=16):
    emu.joy(1, bits)
    emu.wait(8)
    emu.joy(1, 0)
    emu.wait(15)


def paused(emu):
    """the pause's page (pause.s): its "PAUSE" at row 9"""
    return emu.mem(0xFF14, 1)[0] & 0xF8 == 0xE8 and \
        emu.mem(0xEC00 + 9 * 40 + 17, 5) == [16, 1, 21, 19, 5]


def until(emu, test, what, frames=3000):
    for _ in range(frames // 10):
        emu.wait(10)
        if test():
            return
    emu.png(os.path.join(WORK, 'lsync-stuck.png'))
    sys.exit('waited in vain: ' + what)


def in_match(emu):
    return emu.mem(0xFFFE, 2) == [lab['irq'] & 255, lab['irq'] >> 8] and \
        emu.mem(0xFF06, 1)[0] & 0x10


def resume(emu):
    """a match (Canada - Croatia, 5 minutes), 2 - 1 in the 37th, saved from
    its pause; the title: MATCH, CONTINUE - its pause page, fire: on"""
    until(emu, lambda: in_match(emu), 'the match')
    emu.wait(50)
    emu.e.poke(lab['score'], [2, 1])
    emu.e.poke(lab['game_min'], [37])
    emu.e.poke(lab['dbg_key'], [0x80])  # RUN/STOP
    until(emu, lambda: paused(emu), 'the pause')
    emu.e.poke(lab['dbg_key'], [0])
    emu.wait(25)
    press(emu, 2)
    press(emu)                          # QUIT
    emu.wait(25)
    press(emu, 2)
    press(emu)                          # SAVE THE MATCH? YES
    until(emu, lambda: emu.mem(0xFFFE, 2) == [lab['synth'], 0] and emu.mem(0xFF06, 1)[0] & 0x10,
          'the title after saving', 6000)
    emu.wait(50)
    press(emu)                          # MATCH, CONTINUE
    until(emu, lambda: paused(emu), 'the match taken up', 6000)
    emu.wait(50)
    emu.png(os.path.join(WORK, 'lsync-paused.png'))
    press(emu)                          # (fire: CONTINUE)


emu = P4Emu()
bad = 0
try:
    for _ in range(400):                # the title
        emu.wait(50)
        if emu.mem(0xFFFE, 2) == [lab['synth'], 0] and emu.mem(0xFF06, 1)[0] == 0x1B:
            break
    else:
        sys.exit('no title')
    emu.wait(50)
    emu.e.poke(K_CH, [0, 0, 0 if MATCH else 2, GER, BRA, 0, 0] if not RESUME else
               [1, 0, 0, T.index('CANADA'), T.index('CROATIA'), 2, 3])
    emu.joy(1, 16)
    emu.wait(8)
    emu.joy(1, 0)
    if RESUME:
        resume(emu)
    elif not MATCH:
        for i in range(600):            # the league's page, loaded (the
            emu.wait(25)                # music's interrupt in zero page)
            if page(emu) and emu.mem(0xFFFF, 1)[0] == 0:
                break
        else:
            emu.png(os.path.join(WORK, 'lsync-nopage.png'))
            sys.exit('no page')
        emu.wait(400)                   # (it saves the league first)
        emu.png(os.path.join(WORK, 'lsync-page.png'))
        emu.joy(1, 16)                  # PLAY THE NEXT MATCH
        emu.wait(8)
        emu.joy(1, 0)
    last, lregs = None, None
    if os.environ.get('TRACE'):         # the raster line, sampled every
        L, vm = emu.e.lib, emu.e.vm     # 4 us, its jumps and the PC there
        L.Plus4VM_GetProgramCounter.restype = ctypes.c_uint16
        emu.wait(int(os.environ['TRACE']))
        y0 = L.Plus4VM_GetVideoPositionY(vm)
        for t in range(int(os.environ.get('TRACE_N', 40000))):
            emu.e._ok(L.Plus4VM_Run(vm, ctypes.c_size_t(4)))
            y = L.Plus4VM_GetVideoPositionY(vm)
            pc = L.Plus4VM_GetProgramCounter(vm)
            if y not in (y0, (y0 + 1) % 312) or (os.environ.get('TRACE_ALL') and y != y0) or \
                    lab['irq'] <= pc < lab['vm_of']:
                print('t %6d us: line %3d -> %3d  pc %04x  i %d  ff09 %02x ff0a %02x ff0b %02x'
                      % (4 * t, y0, y, pc, emu.e.lib.Plus4VM_GetCPURegisters is None,
                         *emu.mem(0xFF09, 3)))
            y0 = y
        sys.exit(0)
    del per[:]
    for i in range(n_frames):
        emu.wait(1)
        regs = emu.mem(0xFF06, 2) + emu.mem(0xFF12, 3) + emu.mem(0xFF19, 1) + emu.mem(0xFFFE, 2)
        h = hashlib.md5(bytes(emu.e.done)).hexdigest()[:8]
        n = per[i] if i < len(per) else -1
        odd = n != 312
        bad += odd
        if odd or regs != lregs or (h != last and regs[6:] != [0x42, 0x06]):
            print('%4d lines %3d ff06 %02x ff07 %02x ff12-14 %02x %02x %02x ff19 %02x irq %02x%02x %s%s'
                  % (i, n, *regs[:6], regs[7], regs[6], h, '  <-- !' if odd else ''))
            emu.png(os.path.join(WORK, 'lsync-%03d.png' % i))
        last, lregs = h, regs
    print('%d of %d frames not 312 lines' % (bad, n_frames))
    if RESUME:
        sc, mi = emu.mem(lab['score'], 2), emu.mem(lab['game_min'], 1)[0]
        print('taken up: score', sc, 'minute', mi, 'in the match', bool(in_match(emu)))
        bad += not (sc == [2, 1] and 37 <= mi <= 38 and in_match(emu))
    sys.exit(1 if bad else 0)
finally:
    emu.stop()
