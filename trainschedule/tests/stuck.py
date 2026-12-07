#!/usr/bin/env python3
"""When no train can go on, and leaving a map - Yokohama (map 2) in
plus4emu from the release disk, routes set by hand (the pointer put on a
cell, fire), the game checked all the while (tests/game.py).

    tests/stuck.py [jam] [dead] [ask]       all three by default

  jam   both passing stations full of trains facing each other: NOT the
        end (a train can still turn round and leave by Shimbashi) - NO 1
        turned round, and then NO 2 has a route on
  dead  the same, with the cells of Shimbashi 1 and Yokohama 1 held from
        the start (poked): no way out at all - the map ends, "NO TRAIN CAN
        GO ON", its choices; PLAY AGAIN from there
  ask   L: the question, play on; - at pause: the question, play again;
        fire+left at pause (the joystick's command): another map

Pictures to ~/.cache/trainschedule/test/stuck-*.png. Run from
trainschedule/, after build.sh.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from game import Game, MAP_OCC, K_UP, K_DOWN, K_LEFT, K_FIRE, K_SLOW, K_LEVEL  # noqa: E402

OUT = os.path.expanduser('~/.cache/trainschedule/test')
fails = []


def check(what, ok):
    print(('ok   ' if ok else 'FAIL ') + what, flush=True)
    if not ok:
        fails.append(what)


class Case:
    def __init__(self):
        self.g = Game()
        g = self.g
        g.into_map(2)
        g.poke('autopilot_on', 0)
        g.poke('speed_i', 0)
        g.poke('hits2', 1)              # Z: the overview
        g.run(1.5)

    def clock(self):
        return self.g.w('clock_s')

    def hhmm(self, s):
        t = 8 * 3600 + s
        return f'{t // 3600:02d}:{t // 60 % 60:02d}:{t % 60:02d}'

    def point_at(self, x, y):
        g = self.g
        z = g.b('zoom')
        px, py = (x * 8 + 4) * z, (y * 8 + 4) * z
        g.poke('ptr_x', px & 255, px >> 8)
        g.poke('ptr_y', py & 255, py >> 8)
        g.run(0.2)

    def route(self, sx, sy, tx, ty, why):
        self.point_at(sx, sy)
        self.g.tap(K_FIRE)
        self.point_at(tx, ty)
        self.g.tap(K_FIRE)
        print(f'{self.hhmm(self.clock())} route {sx},{sy} -> {tx},{ty} ({why})')

    def run_to(self, sec):
        self.g.watch(3600, until=lambda: self.clock() >= sec)

    def board(self):
        """the book's rows 19-23 as text (the shown screen)"""
        g = self.g
        lo, hi = g.b('scrn', 2)
        m = g.p.mem(lo | hi << 8, 1000)
        rows = []
        for r in range(19, 24):
            t = ''
            for c in m[r * 40:r * 40 + 40]:
                c &= 63
                t += chr(c + 64) if 1 <= c <= 26 else chr(c) if c >= 32 else ' '
            rows.append(t.rstrip())
        return rows

    def shot(self, name):
        g = self.g
        sp = g.b('speed_i')
        g.poke('speed_i', 0)
        g.run(0.6)
        g.p.png(os.path.join(OUT, 'stuck-' + name + '.png'))
        g.poke('speed_i', sp)

    def jam(self):
        g = self.g
        self.route(34, 2, 24, 4, 'NO 1 Shimbashi -> Shinagawa 1')
        self.route(5, 14, 16, 10, 'NO 2 Yokohama -> Kawasaki 2')
        g.poke('speed_i', 3)
        self.run_to(5 * 60 + 40)
        g.poke('speed_i', 1)
        self.route(34, 2, 24, 5, 'NO 3 Shimbashi -> Shinagawa 2')
        g.poke('speed_i', 3)
        self.run_to(9 * 60 + 30)
        g.poke('speed_i', 1)
        self.route(5, 14, 16, 9, 'NO 4 Yokohama -> Kawasaki 1')
        g.poke('speed_i', 3)

    def done(self):
        self.g.report()
        if self.g.fail():
            fails.append('the checks of game.py')
        self.g.stop()


def jam():
    c = Case()
    g = c.g
    try:
        c.jam()
        g.watch(3600, until=lambda: c.clock() >= 18 * 60)
        check('jam: the map goes on (a train can still turn round)', g.b('ended') == 0)
        c.shot('jam')
        g.poke('speed_i', 0)
        c.point_at(28, 4)               # behind NO 1 at Shinagawa 1
        g.tap(K_FIRE)
        n = g.b('sel_n')
        check('jam: a route behind NO 1', n > 0)
        if n:
            c.point_at(g.b('sel_x'), g.b('sel_y'))
            g.tap(K_FIRE)
        g.poke('speed_i', 3)
        t = c.clock()
        g.watch(3600, until=lambda: c.clock() >= t + 120)
        check('jam: NO 1 gone', g.b('tt_state') == 2)
        g.poke('speed_i', 0)
        c.point_at(16, 10)              # NO 2 at Kawasaki 2, east
        g.tap(K_FIRE)
        check('jam: NO 2 has a route on now', g.b('sel_n') > 0)
        c.shot('jam-out')
    finally:
        c.done()


def dead():
    c = Case()
    g = c.g
    try:
        w = g.b('map_w')
        for x, y in ((36, 1), (2, 13)):
            g.p.poke(MAP_OCC + y * w + x, [1])  # OCC_ROUTE: held
        c.jam()
        g.watch(3600, until=lambda: c.clock() >= 30 * 60)
        check('dead: the map ends', g.b('ended') == 1)
        g.run(1)
        rows = c.board()
        check('dead: "NO TRAIN CAN GO ON"', 'NO TRAIN CAN GO ON' in rows[0])
        check('dead: the choice, again first', '>PLAY AGAIN' in rows[2])
        c.shot('dead')
        g.tap(K_DOWN)
        check('dead: down: >OTHER MAP', '>OTHER MAP' in c.board()[3])
        g.tap(K_UP)
        rows = c.board()
        check('dead: up: >PLAY AGAIN, no PLAY ON', '>PLAY AGAIN' in rows[2] and 'PLAY ON' not in ''.join(rows))
        best, score = g.b('le_best'), g.w('score')
        g.tap(K_FIRE)                   # (the page of the best scores first,
        for _ in range(40):             # if it is among them: fire there too)
            if g.b('ended') == 0 and g.b('ptr_on') == 1:
                break
            g.tap(K_FIRE, after=1)
        print(f'  score {score} at the end, among the best: {best}')
        check('dead: again: the map from the start',
              g.b('ended') == 0 and c.clock() < 10 and g.w('score') == 0)
    finally:
        c.done()


def ask():
    c = Case()
    g = c.g
    try:
        g.poke('speed_i', 3)
        c.run_to(4 * 60)
        g.poke('autopilot_on', 1)
        c.run_to(6 * 60)
        c0, sc0 = c.clock(), g.w('score')
        g.tap(K_LEVEL)
        g.run(2)
        rows = c.board()
        check('ask: L asks', g.b('ended') == 2)
        check('ask: the question', 'LEAVE THIS MAP' in rows[0])
        check('ask: >NO - PLAY ON first', '>NO - PLAY ON' in rows[1]
              and 'YES - PLAY AGAIN' in rows[2] and 'YES - OTHER MAP' in rows[3])
        check('ask: the score', f'SCORE {sc0} OF' in rows[1])
        c.shot('ask')
        check('ask: the game stands', c.clock() == c0)
        for _ in range(3):
            g.tap(K_DOWN)               # round to the first
        check('ask: down round to play on', g.b('end_sel') == 0)
        g.tap(K_FIRE)
        g.run(2)
        check('ask: play on: the board back',
              g.b('ended') == 0 and 'TRAIN  NEXT STOP' in c.board()[0])
        g.watch(3600, until=lambda: c.clock() >= c0 + 30)
        check('ask: play on: the clock runs', c.clock() > c0)
        g.poke('speed_i', 0)
        g.run(0.3)
        g.tap(K_SLOW)                   # - at pause
        check('ask: - at pause asks', g.b('ended') == 2)
        g.tap(K_UP)
        check('ask: up round to another map', g.b('end_sel') == 2)
        g.tap(K_UP)
        check('ask: up: again', g.b('end_sel') == 1)
        g.tap(K_FIRE)
        g.wait(lambda: g.b('ended') == 0 and g.b('ptr_on') == 1, 30, 'the map again')
        check('ask: again: the map from the start', c.clock() < 10 and g.w('score') == 0)
        g.poke('speed_i', 1)
        c.run_to(20)
        g.poke('speed_i', 0)
        g.run(0.3)
        g.poke('hits2', 64)             # fire+left (the joystick's command)
        g.run(0.5)
        check('ask: fire+left at pause asks', g.b('ended') == 2)
        g.tap(K_LEFT)
        check('ask: left: another map', g.b('end_sel') == 2)
        g.tap(K_FIRE)
        g.wait(lambda: g.b('eng_mode') == 2, 30, 'the choice')
        check('ask: another map: the choice of a map', True)
        g.run(1)
        c.shot('ask-choice')
    finally:
        c.done()


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for case in sys.argv[1:] or ['jam', 'dead', 'ask']:
        print('---', case, flush=True)
        try:
            {'jam': jam, 'dead': dead, 'ask': ask}[case]()
        except RuntimeError as e:
            check(f'{case}: {e}', False)
    print('FAIL: ' + '; '.join(fails) if fails else 'OK')
    sys.exit(1 if fails else 0)
