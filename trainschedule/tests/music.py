#!/usr/bin/env python3
"""The music as the machine plays it, against what tools/mkmusic.py made.

    tests/music.py            plus4emu, from the disk
    tests/music.py yape       Yape (its frames in lockstep: yape.py shm)

plus4emu: a breakpoint on both players' mus_tick (the boot program's, the
game's) times every tick, and the TED's sound registers are followed
through their writes - so each picture's state of the two voices (on or
off, the frequency register) is known as the player left it. Then:

  - a tick every picture (20 ms) in the boot program, the title, the
    choice of a map, the loading of a map and the level (the autopilot
    playing it): none missed, none late by more than 2.5 ms - but three
    where the title begins or gives way to the choice (the game's player
    taking over the boot's; a sei while the ROM's characters are copied:
    one tick some 6 ms late, not to be heard)
  - the title's song, from the boot program's player through the game's,
    both voices picture for picture as the model below says (it is
    tools/song2wav.py's: a note sounds to its end, a staccato one half its
    length)
  - Riesa's voice 1 the same (voice 2 gives way to the sound effects)

Yape: the game's player's place (mstate) after every picture in the
title: each voice's frames left of its note must count down as the song's
notes say, and mus_sfx must be 0 (it was not cleared with STKBSS: as the
RAM held it, it kept voice 2 silent for seconds). From 8 s on: in Yape
one interrupt is lost as the title's ticker starts, some 6 s in (not in
plus4emu) - the song a picture late from there.

Run from trainschedule/, after build.sh.
"""
import ctypes
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import mkmusic  # noqa: E402

MUSIC = os.path.join(ROOT, 'data', 'music.txt')
FPS = 17734470 / 20 / (312 * 57)
SLICE = 200                             # us a step of plus4emu


def boot_label(name):
    for line in open(os.path.join(ROOT, 'build', 'boot.lbl')):
        m = re.match(r'al ([0-9A-F]+) \.%s$' % name, line)
        if m:
            return int(m.group(1), 16)
    raise KeyError(name)


def model(song):
    """per voice, per picture: (frequency register or -1 if silent, frames
    left of the note after the tick)"""
    data, _ = mkmusic.build(MUSIC, song, 0xB000)
    lo, hi = (data[2] | data[3] << 8) - 0xB000, (data[4] | data[5] << 8) - 0xB000
    out = []
    for notes in mkmusic.unpack(data, 0xB000):
        fr = []
        for n, lb in notes:
            length = lb & 0x7F
            gate = length >> 1 if lb & 0x80 else 0
            reg = data[lo + n] | (data[hi + n] & 3) << 8 if n else -1
            for left in range(length, 0, -1):
                fr.append((reg if n and (left > gate or gate >= length) else -1, left))
        out.append(fr)
    return out


def match(got, want, what):
    """got: a run of pictures; want: the song's, looping - aligned where
    they agree best. Returns the pictures that differ."""
    P = len(want)
    n = min(len(got), 400)
    best = max(range(P), key=lambda o: sum(got[i] == want[(o + i) % P] for i in range(n)))
    bad = [i for i in range(len(got)) if got[i] != want[(best + i) % P]]
    print(f'{what}: {len(got)} pictures, {len(bad)} not as the song says'
          + (f' (first at {bad[0]}: {got[bad[0]]} instead of {want[(best + bad[0]) % P]})' if bad else ''))
    return bad


def plus4emu():
    from p4emu import P4emu
    p = P4emu()
    L = p.lib
    ticks = (boot_label('mus_tick'), p.lab['mus_tick'])
    reg = {0xFF0E: 0, 0xFF0F: 0, 0xFF10: 0, 0xFF11: 0, 0xFF12: 0}
    t_us, phase, cap, times = [0], ['boot'], [], []

    def on_break(ud, ctx, typ, addr, val):
        if ctx:
            return
        if typ == 2 and addr in reg:
            reg[addr] = val
        elif addr in ticks:
            r = reg
            v1 = r[0xFF0E] | (r[0xFF12] & 3) << 8 if r[0xFF11] & 0x10 else -1
            v2 = r[0xFF0F] | (r[0xFF10] & 3) << 8 if r[0xFF11] & 0x20 else -1
            cap.append((phase[0], v1, v2))
            times.append((phase[0], t_us[0]))
    cb = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                          ctypes.c_uint16, ctypes.c_uint8)(on_break)
    L.Plus4VM_SetBreakPointCallback(p.vm, cb, None)
    L.Plus4VM_SetBPPriorityThreshold(p.vm, 0)
    for a in reg:
        p._ok(L.Plus4VM_AddBreakPoint(p.vm, 2, a, 3))
    for a in ticks:
        p._ok(L.Plus4VM_AddBreakPoint(p.vm, 6, a, 3))

    def run(secs):
        for _ in range(int(secs * 1e6 / SLICE)):
            p._ok(L.Plus4VM_Run(p.vm, ctypes.c_size_t(SLICE)))
            t_us[0] += SLICE

    def wait(test, limit):
        for _ in range(int(limit * 10)):
            if test():
                return
            run(0.1)
        raise RuntimeError('not in time: ' + phase[0])

    def fire():
        p.set('dbg_keys', 16)
        run(0.2)
        p.set('dbg_keys', 0)
        run(0.2)
    try:
        wait(lambda: p.peek('eng_mode') == 1 and p.mem(p.lab['_mus_song'], 2) == bytes([0, 0xE8]), 120)
        phase[0] = 'title'
        run(65)                         # more than the song: its loop too
        phase[0] = 'choice'
        fire()
        wait(lambda: p.peek('eng_mode') == 2 and p.peek('ptr_on') == 0, 30)
        run(5)
        phase[0] = 'loading'
        fire()
        wait(lambda: p.peek('ptr_on') == 1, 30)
        phase[0] = 'level'
        p.set('autopilot_on', 1)
        run(60)
    finally:
        p.stop()

    ok = True
    frame = 1e6 / FPS
    for ph in ('boot', 'title', 'choice', 'loading', 'level'):
        t = [us for q, us in times if q == ph]
        d = [(b - a) / 1000 for a, b in zip(t, t[1:])]
        off = [x for x in d if abs(x - frame / 1000) > 2.5]
        print(f'{ph:8s} {len(t):5d} ticks, {min(d):5.1f} to {max(d):5.1f} ms apart'
              + (f', {len(off)} off by more than 2.5 ms' if off else ''))
        ok &= max(d) < 30 and len(off) <= (3 if ph in ('title', 'choice') else 0)
    title = [(v1, v2) for q, v1, v2 in cap if q in ('boot', 'title')][250:]
    m = model('radetzky')
    ok &= not match(title, [(a[0], b[0]) for a, b in zip(*m)], 'title, both voices')
    level = [(v1,) for q, v1, _ in cap if q == 'level'][50:]
    ok &= not match(level, [(a[0],) for a in model('railroad')[0]], 'Riesa, voice 1')
    return ok


def yape():
    from yape import Yape
    from shot import labels
    lab = labels()
    ms, sfx, mode, song = lab['mstate'], lab['mus_sfx'], lab['_eng_mode'], lab['_mus_song']
    y = Yape(os.path.join(ROOT, 'build', 'trainschedule.d64'), warp=True, shm=True)
    try:
        for _ in range(200):
            y.step(50)
            if y.smem(mode, 1) == [1] and y.smem(song, 2) == [0, 0xE8]:
                break
        else:
            raise RuntimeError('yape: no title')
        y.step(400)
        got, sfx_seen = [], set()
        for _ in range(1500):
            y.step(1)
            m = y.smem(ms, 11)
            got.append((m[2], m[10]))
            sfx_seen.add(y.smem(sfx, 1)[0])
    finally:
        y.stop()
    m = model('radetzky')
    print('Yape title: mus_sfx', sorted(sfx_seen))
    return not match(got, [(a[1], b[1]) for a, b in zip(*m)], 'Yape title, frames left') \
        and sfx_seen == {0}


if __name__ == '__main__':
    ok = yape() if sys.argv[1:] == ['yape'] else plus4emu()
    print('OK' if ok else 'FAIL')
    sys.exit(0 if ok else 1)
