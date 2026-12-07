#!/usr/bin/env python3
"""Every map played to its end by the autopilot, in plus4emu from the
release disk, everything checked on the way (tests/game.py: the trains'
cells, the interrupt, the CPU, the stack, snow).

    tests/maps.py [MAP ...]       maps 1-6 (Riesa ... Copenhagen), all by default

For each map: into it from the title (every map opened), its song at
$B000 as tools/mkmusic.py makes it, the autopilot on at x10 till the
timetable ends - then the score must be the map's most (_perfect: every
stop on time, no train held at a red signal) and the end not "no train
can go on". Then PLAY AGAIN from the end's page: the map from its start,
the score 0. A line per map; OK or FAIL at the end. Run from
trainschedule/, after build.sh.
"""
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from game import Game, K_FIRE  # noqa: E402
import mkmusic  # noqa: E402

FILES = ['riesa', 'yokohama', 'alessandria', 'paris', 'smithsfalls', 'copenhagen']


def song_of(n):
    text = open(os.path.join(ROOT, 'data', FILES[n - 1] + '.txt')).read()
    return re.search(r'^music\s+(\S+)', text, re.M).group(1)


def play(n):
    t0 = time.time()
    g = Game()
    ok = True
    try:
        g.into_map(n)
        song, _ = mkmusic.build(os.path.join(ROOT, 'data', 'music.txt'), song_of(n), 0xB000)
        if g.p.mem(0xB000, len(song)) != bytes(song):
            g.note('song', 'the bytes at $B000 are not ' + song_of(n))
        g.poke('autopilot_on', 1)
        g.poke('speed_i', 3)
        if not g.watch(3600):
            g.note('no end', 'the timetable did not end in an hour')
        score, perfect = g.w('score'), g.w('perfect')
        print(f'map {n} {FILES[n - 1]:12s} score {score} of {perfect}, '
              f'{g.seconds} seconds of the game checked, {g.pictures} pictures, '
              f'stack down to ${g.sp_min:02X}', flush=True)
        if score != perfect:
            g.note('not full', f'{score} of {perfect}')
        # PLAY AGAIN: the first choice on the end's page (its best scores'
        # page first if the score is one of the best five: none saved yet)
        g.run(2)
        for _ in range(40):
            if g.b('ptr_on') == 1 and g.b('ended') == 0:
                break
            g.tap(K_FIRE, after=1)
        if not (g.b('ended') == 0 and g.w('clock_s') < 30 and g.w('score') == 0):
            g.note('play again', f'ended {g.b("ended")} clock {g.w("clock_s")} score {g.w("score")}')
    except RuntimeError as e:
        g.note('stopped', str(e))
    finally:
        g.stop()
    g.report()
    ok = not g.fail()
    print(f'map {n}: {"ok" if ok else "FAIL"} ({time.time() - t0:.0f} s)', flush=True)
    return ok


if __name__ == '__main__':
    maps = [int(a) for a in sys.argv[1:]] or list(range(1, 7))
    results = [play(n) for n in maps]
    print('OK' if all(results) else 'FAIL')
    sys.exit(0 if all(results) else 1)
