#!/usr/bin/env python3
"""A long time on a map with a player doing things at random, the game
checked all the while (tests/game.py: the trains' cells, the interrupt,
the CPU, the stack, snow) - what a careful test does not think of.

    tests/soak.py [MAP] [minutes] [seed]     map 1-6 (default 6), minutes of
                                             the machine's time (default 10)

Seeded, so a run can be had again. Every half second to two seconds the
player does one thing: points at a signal, at where a route from it may
go, at a train, at any cell or the view's edge (it scrolls); fires; sets
a route (a signal, fire, a destination, fire) or takes one back (a
signal fired at twice); changes the size (Z), pages the trains'
timetables (, .), Esc; the joystick's commands (fire with a direction);
faster, slower, pause; L, and then plays on or plays the map again. The
autopilot plays along part of the time (switched on and off at random),
so that trains keep coming; at the map's end it plays the map again. At
its end, a line for what it did and what was found; OK or FAIL.
Run from trainschedule/, after build.sh.
"""
import faulthandler
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from game import Game, K_UP, K_DOWN, K_FIRE, K_FAST, K_SLOW, K_LEVEL  # noqa: E402

MAPNO = int(sys.argv[1]) if len(sys.argv) > 1 else 6
MINUTES = float(sys.argv[2]) if len(sys.argv) > 2 else 10
SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 1
CHOICES = ['sig', 'fire', 'sel', 'fire', 'train', 'fire', 'cell', 'fire', 'edge',
           'route', 'route', 'route', 'route', 'back', 'zoom', 'page', 'page', 'esc',
           'stick', 'fast', 'slow', 'pause', 'ask', 'pilot']
MACROS = {'route': ['sig', 'fire', 'sel', 'fire'], 'back': ['sig', 'fire', 'fire', 'fire']}


def main():
    # a run that hangs (once, map 3: no picture for 40 minutes, not had
    # again) shows where: its stack, and it ends
    faulthandler.dump_traceback_later(MINUTES * 60 + 300, exit=True)
    rnd = random.Random(SEED)
    g = Game()
    did = {}
    t0 = time.time()
    state = {'next': 50, 'queue': [], 'ends': 0, 'asks': 0}

    def point(x, y):
        z = g.b('zoom')
        px, py = (x * 8 + 4) * z, (y * 8 + 4) * z
        g.poke('ptr_x', px & 255, px >> 8)
        g.poke('ptr_y', py & 255, py >> 8)

    def act(what):
        did[what] = did.get(what, 0) + 1
        if what == 'sig':
            n = g.b('nsig')
            if n:
                i = rnd.randrange(n)
                point(g.p.mem(g.sym('sig_x') + i)[0], g.p.mem(g.sym('sig_y') + i)[0])
        elif what == 'sel':
            n = g.b('sel_n')
            if n:
                i = rnd.randrange(n)
                point(g.p.mem(g.sym('sel_x') + i)[0], g.p.mem(g.sym('sel_y') + i)[0])
        elif what == 'train':
            w, h = g.b('map_w'), g.b('map_h')
            cells = [i for i, o in enumerate(g.p.mem(0xD000, w * h)) if o & 0x80]
            if cells:
                c = rnd.choice(cells)
                point(c % w, c // w)
        elif what == 'cell':
            point(rnd.randrange(g.b('map_w')), rnd.randrange(g.b('map_h')))
        elif what == 'edge':
            z = g.b('zoom')
            x = rnd.choice((2, g.b('map_w') * 8 * z - 3))
            y = rnd.randrange(g.b('map_h') * 8 * z)
            g.poke('ptr_x', x & 255, x >> 8)
            g.poke('ptr_y', y & 255, y >> 8)
        elif what == 'fire':
            g.tap(K_FIRE, after=0.1)
        elif what == 'zoom':
            g.poke('hits2', 1)
        elif what == 'page':
            g.poke('hits2', rnd.choice((2, 4)))
        elif what == 'esc':
            g.poke('hits2', 8)
        elif what == 'stick':               # fire with up, down, right (left asks)
            g.poke('hits2', rnd.choice((16, 32, 128)))
        elif what == 'fast':
            g.tap(K_FAST, after=0.1)
        elif what == 'slow':
            g.tap(K_SLOW, after=0.1)
        elif what == 'pause':
            g.poke('speed_i', 0)
        elif what == 'ask':
            g.tap(K_LEVEL, after=0.5)
        elif what == 'pilot':
            g.poke('autopilot_on', rnd.randrange(2))

    def each(k):
        ended = g.b('ended')
        if ended == 2:                      # the question: mostly play on
            state['asks'] += 1
            want, key = (0, K_DOWN) if rnd.random() < 0.8 else (1, K_UP)
            for _ in range(6):              # (three choices: never more)
                if g.b('end_sel') == want or g.b('ended') != 2:
                    break
                g.tap(key, after=0.1)
            else:
                g.note('question', f'end_sel {g.b("end_sel")} after 6 keys for {want} '
                       f'(speed_i {g.b("speed_i")}, eng_mode {g.b("eng_mode")})')
                g.p.png(os.path.expanduser('~/.cache/trainschedule/test/question.png'))
                raise RuntimeError('the question does not answer')
            g.tap(K_FIRE, after=1)
            return
        if k < state['next']:
            return
        state['next'] = k + rnd.randrange(25, 100)
        if g.b('speed_i') == 0 and rnd.random() < 0.7:
            g.poke('speed_i', rnd.randrange(1, 4))     # (not paused for long)
        q = state['queue']
        if q:
            act(q.pop(0))
            return
        what = rnd.choice(CHOICES)
        if what in MACROS:
            q.extend(MACROS[what][1:])
            what = MACROS[what][0]
        act(what)

    try:
        g.into_map(MAPNO)
        g.poke('autopilot_on', 1)
        g.poke('speed_i', 3)
        left = MINUTES * 60
        while left > 0:
            start = g.pictures
            if g.watch(left, each=each):    # the end: play the map again
                state['ends'] += 1
                g.run(2)
                for _ in range(40):
                    if g.b('ptr_on') == 1 and g.b('ended') == 0:
                        break
                    g.tap(K_FIRE, after=1)
                g.poke('speed_i', 3)
            left -= (g.pictures - start) / 50 + 2
    except RuntimeError as e:
        g.note('stopped', str(e))
    finally:
        g.stop()
    print(f'map {MAPNO}, seed {SEED}: {g.pictures} pictures, {g.seconds} seconds of the game '
          f'checked, {state["ends"]} ends, {state["asks"]} questions, stack down to '
          f'${g.sp_min:02X} ({time.time() - t0:.0f} s)')
    print('  did:', ', '.join(f'{k} {v}' for k, v in sorted(did.items())))
    g.report()
    print('FAIL' if g.fail() else 'OK')
    return not g.fail()


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
