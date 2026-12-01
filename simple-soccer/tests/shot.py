#!/usr/bin/env python3
"""Run Simple Soccer in a headless VICE and look at it.

    tests/shot.py [seconds] [out.png] [dir=frames ...]

Lets the game run that many seconds of its own time (its picture count,
not the host's clock: VICE runs in warp), then saves a screenshot. Each
dir=frames holds a direction (up, down, left, right, fire, or several
joined by +) for that many pictures first, through dbg_joy.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vice import Vice  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRG = os.path.join(HERE, 'build', 'simple-soccer.prg')
WORK = os.path.expanduser('~/.cache/simple-soccer/test')
BITS = {'up': 1, 'down': 2, 'left': 4, 'right': 8, 'fire': 16}


def tempo():
    """the build's TEMPO (game.inc: the play at TEMPO/8 of Sensible
    Soccer's pace), as mkdata.py wrote it at sin_tab"""
    for line in open(os.path.join(HERE, 'build', 'gen', 'data.s')):
        if line.startswith('sin_tab:'):
            return int(line.split('*')[1].split('/')[0])
    raise ValueError('no sin_tab in build/gen/data.s')


def sc(v):
    """a step, a rise or a slowing at the build's TEMPO (play.s SC)"""
    return (v * tempo() * 2 + 8) // 16


def gravity():
    """the ball's fall a frame in 1/256 pixels (play.s GRAVITY)"""
    t = tempo()
    return (18 * t * t + 32) // 64


def labels():
    out = {}
    for line in open(os.path.join(HERE, 'build', 'simple-soccer.lbl')):
        p = line.split()
        if len(p) == 3 and p[0] == 'al':
            out[p[2].lstrip('.')] = int(p[1], 16)
    return out


def held_from_start(v, lab, d):
    """Stop the program at main (VICE just started) and hold direction d
    from its first frame on: the match goes the same way each time."""
    bits = 0
    for p in d.split('+'):
        bits |= BITS.get(p, 0)
    v.cmd('break %04x' % lab['main'])
    v.cmd('x')
    v.cmd('del')
    v.poke(lab['dbg_joy'], [bits])


def three_frames(v, lab):
    """Every turn of the main loop three frames of the match, however long
    its picture took (the same match whatever the build's speed): its
    lda frames / sec / sbc played made lda #3 - found after loop."""
    fr, pl = lab['frames'], lab['played']
    want = bytes([0xAD, fr & 255, fr >> 8, 0x38, 0xED, pl & 255, pl >> 8])
    at = lab['loop'] + bytes(v.mem(lab['loop'], 32)).index(want)
    v.poke(at, [0xA9, 3, 0xEA, 0xEA, 0xEA, 0xEA, 0xEA])


def run_pictures(v, lab, n):
    """Let the game run n pictures of 50 a second (its frames counter)."""
    while n > 0:
        f0 = v.mem(lab['frames'], 1)[0]
        v.run_for(0.05)
        f1 = v.mem(lab['frames'], 1)[0]
        n -= (f1 - f0) & 255


def main():
    secs = float(sys.argv[1]) if len(sys.argv) > 1 else 3
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(WORK, 'shot.png')
    lab = labels()
    v = Vice(PRG, WORK)
    try:
        # till the game runs: its frames counter moves
        for _ in range(200):
            v.run_for(0.1)
            if lab['main'] <= int(v.cmd('r').splitlines()[1].split()[0][2:], 16) < 0xC000:
                break
        run_pictures(v, lab, 10)
        for a in sys.argv[3:]:
            d, n = a.split('=')
            bits = 0
            for p in d.split('+'):
                bits |= BITS[p]
            v.poke(lab['dbg_joy'], [bits])
            run_pictures(v, lab, int(n))
            v.poke(lab['dbg_joy'], [0])
        run_pictures(v, lab, int(secs * 50))
        v.screenshot(out)
        print(out)
    finally:
        v.stop()


if __name__ == '__main__':
    main()
