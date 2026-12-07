#!/usr/bin/env python3
"""The best scores, in plus4emu from the release disk (fast loader,
1541; a copy of the disk: the game saves on it), Riesa played to its end
by the autopilot, the game checked all the while (tests/game.py).

    tests/best.py [first] [full]        both by default

  first  none saved yet: the end, PLAY AGAIN, the page of the best five, a
         name given by the stick (KAY: up ten times, right, right, down
         three times), saved - the table in RAM against the file "best"
         on the disk; the map again; then the saved disk booted: the
         table back
  full   a full list, all better than the autopilot's 120: no page, PLAY
         AGAIN straight on; a full list it gets into as the third: the
         others down, the fifth gone, OTHER MAP - the page, the name, the
         choice of a map with Riesa's stars

Pictures to ~/.cache/trainschedule/test/best-*.png. Run from
trainschedule/, after build.sh.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from game import Game, K_UP, K_DOWN, K_RIGHT, K_FIRE  # noqa: E402

OUT = os.path.expanduser('~/.cache/trainschedule/test')
BEST, LEN, MAPS = 0x0333, 184, 7        # game.inc BEST, its length; maps a row
fails = []


def check(what, ok):
    print(('ok   ' if ok else 'FAIL ') + what, flush=True)
    if not ok:
        fails.append(what)


def d64_file(path, name):
    """a file's bytes after its load address"""
    d = open(path, 'rb').read()
    spt = [0] + [21] * 17 + [19] * 7 + [18] * 6 + [17] * 5

    def off(t, s):
        return (sum(spt[1:t]) + s) * 256
    t, s = 18, 1
    while t:
        sec = d[off(t, s):off(t, s) + 256]
        for e in range(8):
            ent = sec[e * 32:e * 32 + 32]
            if ent[2] and ent[5:21].rstrip(b'\xa0').decode('latin1').lower() == name:
                out, ft, fs = b'', ent[3], ent[4]
                while ft:
                    b = d[off(ft, fs):off(ft, fs) + 256]
                    out += b[2:] if b[0] else b[2:b[1] + 1]
                    ft, fs = b[0], b[1]
                return out[2:]
        t, s = sec[0], sec[1]
    return None


def text(g, row):
    b = g.p.mem(0xF400 + row * 40, 40)
    return ''.join(chr(c + 64) if 1 <= c <= 26 else chr(c) if 32 <= c < 64 else '~' for c in b)


def table(m, mapno=1):
    out = []
    for r in range(5):
        i = r * MAPS + mapno - 1
        nm = ''.join(chr(c + 64) if 1 <= c <= 26 else chr(c)
                     for c in (m[9 + 70 + i], m[9 + 105 + i], m[9 + 140 + i]))
        out.append((m[9 + i] | m[9 + 35 + i] << 8, nm))
    return out


def put_table(g, entries, stars=0):
    m = bytearray(g.p.mem(BEST, LEN))
    for r, (sc, nm) in enumerate(entries):
        i = r * MAPS
        m[9 + i], m[9 + 35 + i] = sc & 255, sc >> 8
        for k in range(3):
            m[9 + 70 + 35 * k + i] = ord(nm[k]) - 64
    m[2] = stars
    g.p.poke(BEST, m)


def play(g):
    g.poke('autopilot_on', 1)
    g.poke('speed_i', 3)
    g.watch(3600)
    g.run(1)


def saved(g):
    g.wait(lambda: 'SAVED' in text(g, 20) or 'COULD' in text(g, 20), 60, 'saved')
    check('saved on the disk', 'SAVED ON' in text(g, 20))


def done(g):
    g.report()
    if g.fail():
        fails.append('the checks of game.py')
    g.stop()


def first():
    g = Game()
    try:
        check('the disk brings "best" as 0s', d64_file(g.p.d64, 'best') == bytes(LEN))
        g.into_map(1, unlock=False)
        check('the table: none', g.p.mem(BEST, LEN) == bytes(LEN))
        play(g)
        score = g.w('score')
        check('among the best five (le_best)', g.b('le_best') == 1)
        g.tap(K_FIRE)                   # PLAY AGAIN
        g.wait(lambda: 'BEST ON' in text(g, 3) and g.b('eng_mode') == 2, 60, 'the page')
        g.run(1)
        g.p.png(os.path.join(OUT, 'best-page.png'))
        for _ in range(10):
            g.tap(K_UP, after=0.1)
        g.tap(K_RIGHT, after=0.1)
        g.tap(K_RIGHT, after=0.1)
        for _ in range(3):
            g.tap(K_DOWN, after=0.1)
        g.tap(K_FIRE)
        saved(g)
        tb = g.p.mem(BEST, LEN)
        check('first: the score, KAY', table(tb)[0] == (score, 'KAY'))
        check('the table adds up to 0', sum(tb) & 255 == 0)
        g.tap(K_FIRE)
        g.wait(lambda: g.b('ptr_on') == 1 and not g.b('ended'), 60, 'the map again')
        check('the map again, the table kept', g.p.mem(BEST, LEN) == tb)
    finally:
        done(g)
    check('on the disk as in RAM', d64_file(g.p.d64, 'best') == tb)
    keep = os.path.join(ROOT, 'build', 'test', 'best-saved.d64')
    open(keep, 'wb').write(open(g.p.d64, 'rb').read())
    g = Game(keep)
    try:
        g.wait(lambda: g.b('eng_mode') == 1 and g.b('tk_on') == 1, 120, 'the title')
        check('booted again: the table back', g.p.mem(BEST, LEN) == tb)
    finally:
        done(g)


def full():
    g = Game()
    try:
        g.into_map(1, unlock=False)
        put_table(g, [(300, 'AAA'), (250, 'BBB'), (200, 'CCC'), (150, 'DDD'), (121, 'EEE')], 2)
        play(g)
        check('1: not among them (le_best 0)', g.b('le_best') == 0)
        modes = set()
        g.tap(K_FIRE)
        for _ in range(30):
            modes.add(g.b('eng_mode'))
            g.run(0.1)
        check(f'1: no page, no loading (modes {sorted(modes)})', modes <= {0})
        g.wait(lambda: g.b('ptr_on') == 1 and not g.b('ended'), 60, 'again')
        put_table(g, [(300, 'AAA'), (250, 'BBB'), (100, 'CCC'), (90, 'DDD'), (80, 'EEE')], 0)
        play(g)
        check('2: among them (le_best 1)', g.b('le_best') == 1)
        g.tap(K_DOWN)                   # OTHER MAP
        g.tap(K_FIRE)
        g.wait(lambda: 'BEST ON' in text(g, 3) and g.b('eng_mode') == 2, 60, 'the page')
        g.run(0.5)
        check('2: third, AAA (the name given last: none yet)', 'AAA    120' in text(g, 10))
        g.tap(K_UP, after=0.1)
        g.tap(K_UP, after=0.1)          # CAA
        g.tap(K_FIRE)
        saved(g)
        t = table(g.p.mem(BEST, LEN))
        check(f'2: moved down, the fifth gone {t}',
              t == [(300, 'AAA'), (250, 'BBB'), (120, 'CAA'), (100, 'CCC'), (90, 'DDD')])
        check('2: Riesa three stars now', g.p.mem(BEST + 2)[0] == 3)
        g.tap(K_FIRE)
        g.wait(lambda: 'CHOOSE A MAP' in text(g, 3), 60, 'the choice')
        g.run(1)
        g.p.png(os.path.join(OUT, 'best-choice.png'))
        check('the choice: stars by Riesa', text(g, 6)[37:40] == '***')
    finally:
        done(g)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for case in sys.argv[1:] or ['first', 'full']:
        print('---', case, flush=True)
        try:
            {'first': first, 'full': full}[case]()
        except RuntimeError as e:
            check(f'{case}: {e}', False)
    print('FAIL: ' + '; '.join(fails) if fails else 'OK')
    sys.exit(1 if fails else 0)
