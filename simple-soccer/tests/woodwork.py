#!/usr/bin/env python3
"""The posts and the bar (play.s woodwork, Luca 01.12.: are they there?).
A ball in play over a goal line on a post - WOOD_W (6) pixels just
outside the goal's mouth, 263-268 and 341-346, under the bar - or on the
bar - BAR_Z to BAR_Z + 3 (17-20) high, the posts' width too - comes back
as Sensible Soccer's: its way back, a little across, a quarter of its
speed lost. Between the posts and under the bar a goal; further out or
higher, out.

    tests/woodwork.py [case ...]

Each case: the ball at 1536 straight at the top goal's line (one at the
bottom one), the keepers out of the way, its height held by the monitor
till it is over the line or back; then 30 frames - a goal (the score),
out (the ball dead) or back (in play on the pitch, going away from the
line, slower). A line each, OK or WRONG; the exit code counts the wrong.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from keep import Scene, BALL  # noqa: E402
from shot import labels  # noqa: E402

LINE_T, LINE_B = 49, 689
SPEED = 1536

# name: x, height, the top goal (else the bottom one), what comes of it
CASES = {
    'wide':     (262, 0, True, 'out'),
    'post-l':   (263, 0, True, 'back'),
    'post-l2':  (266, 0, True, 'back'),
    'post-l3':  (268, 0, True, 'back'),
    'in-l':     (269, 0, True, 'goal'),
    'in':       (304, 0, True, 'goal'),
    'in-r':     (340, 0, True, 'goal'),
    'post-r':   (341, 0, True, 'back'),
    'post-r2':  (346, 0, True, 'back'),
    'wide-r':   (347, 0, True, 'out'),
    'under':    (304, 16, True, 'goal'),
    'bar':      (304, 17, True, 'back'),
    'bar-top':  (304, 20, True, 'back'),
    'over':     (304, 21, True, 'out'),
    'bar-post': (265, 18, True, 'back'),
    'bottom':   (344, 0, False, 'back'),
    'bottom-bar': (304, 19, False, 'back'),
    'bottom-in': (304, 0, False, 'goal'),
}


def run(lab, name):
    x, z, top, want = CASES[name]
    s = Scene(lab)
    try:
        v = s.v
        v.cmd('del')
        v.cmd('break %04x' % lab['play_frame'])
        s.obj(0, 100, 700)
        s.obj(11, 560, 60)
        for i in list(range(1, 11)) + list(range(12, 22)):
            s.obj(i, 40 + 20 * (i % 11), 400)
        y0 = LINE_T + 12 if top else LINE_B - 12
        s.obj(BALL, x, y0, tx=x, ty=-1000 if top else 1700, speed=SPEED)
        s.put('last_team', 0, 0)
        s.put('last_pl', 0, 9)
        score = s.get('score') + s.get('score', 1)
        got, held = None, True
        for f in range(30):
            if held and z:
                s.put('o_zl', BALL, z)
                s.put('o_zf', BALL, 255)        # (gravity's step this
                s.put('o_dzl', BALL, 0)         # frame leaves it at z)
                s.put('o_dzf', BALL, 0)
            v.cmd('x')
            y = s.get16('o_yl', 'o_yh', BALL)
            ty = s.get16('o_tyl', 'o_tyh', BALL)
            away = ty > y if top else ty < y
            if held and (away or not LINE_T <= y <= LINE_B):
                held = False            # (over the line or back: let go)
            if s.get('score') + s.get('score', 1) != score:
                got = 'goal'
                break
            if s.get('dead_t'):
                got = 'out'
                break
        sp = s.get16('o_spl', 'o_sph', BALL)
        if got is None:
            got = 'back' if away and LINE_T <= y <= LINE_B and sp < SPEED * 3 // 4 else 'none'
        xe = s.get16('o_xl', 'o_xh', BALL)
        ok = got == want
        print('%-10s x %3d %2d high  %-4s (x %3d y %3d, speed %4d)  %s' % (
            name, x, z, got, xe, y, sp, 'OK' if ok else 'WRONG'), flush=True)
        return ok
    finally:
        s.stop()


def main():
    lab = labels()
    names = [a for a in sys.argv[1:] if a[0] != '-'] or list(CASES)
    return sum(not run(lab, n) for n in names)


if __name__ == '__main__':
    sys.exit(main())
