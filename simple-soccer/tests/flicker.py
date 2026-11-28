#!/usr/bin/env python3
"""Which players' shirts flicker: only the joystick's players, white two
pictures in four as the C64 shows them.

    tests/flicker.py [case ...]

one-cpu   one player: the yellow team's ctrl_b (the computer's taker or
          runner, set in a one-player match too) must keep his shirt
          (Luca 28.11.: "a color clash flicker")
one-me    one player: the joystick's player (ctrl) flickers
two-b     two players: the yellow joystick's player (ctrl_b) flickers

A scene as keep.py's: player 12 of the yellow team in the view, made
ctrl_b; each picture's shirt colour of a player read at fig_draw (X: the
player drawn). Each case one line; the exit code counts the ones that went
wrong.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from keep import Scene  # noqa: E402
from shot import labels  # noqa: E402

PICTURES = 12


def colours(sc, lab, who, hold):
    """fig_col for player who, PICTURES pictures on - hold's values put
    back at each (the game hands ctrl and ctrl_b on)"""
    v = sc.v
    v.cmd('del')
    v.cmd('break %04x if X == $%02x' % (lab['fig_draw'], who))
    out = []
    for _ in range(PICTURES):
        for n, val in hold.items():
            sc.put(n, 0, val)
        v.cmd('x')
        out.append(sc.get('fig_col'))
    v.cmd('del')
    return out


def case(lab, name):
    sc = Scene(lab)
    try:
        two = 1 if name.startswith('two') else 0
        sc.put('two', 0, two)
        x, y = sc.where(9)
        sc.obj(12, x + 30, y - 20)
        who = 9 if name == 'one-me' else 12
        hold = {'ctrl_b': 12, 'ctrl': 9 if name == 'one-me' else 1}
        cols = colours(sc, lab, who, hold)
        flickers = len(set(cols)) > 1
        want = name != 'one-cpu'
        ok = flickers == want
        print('%-8s %s  shirt %s' % (name, 'ok   ' if ok else 'WRONG',
                                      ' '.join('%02x' % c for c in cols)))
        return ok
    finally:
        sc.stop()


def main():
    lab = labels()
    cases = sys.argv[1:] or ['one-cpu', 'one-me', 'two-b']
    bad = sum(not case(lab, n) for n in cases)
    sys.exit(bad)


if __name__ == '__main__':
    main()
