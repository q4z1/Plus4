"""game.py - the game in plus4emu for the engine's tests (maps.py, soak.py,
stuck.py, best.py): getting into a map, keys, and the checks every test
makes while a level runs.

The checks, with no change to the game:

  invariants()  at the start of trains_second - once a second of the
                game's time, between two steps of the trains, where the
                state is whole (read at a picture's end, a train is often
                half moved: its tail cell given up, its ring not yet):
                  - every cell of a train (its ring from tail to head) is
                    held by it in MAP_OCC ($80 + its slot), and by no
                    other train
                  - every cell of its authority (head to end) is held as
                    a route, or by it
                  - no cell held by a slot that has no train
  picture()     at the end of every picture of a level:
                  - the interrupt ran once (_frames one on), unless the
                    game is loading
                  - the CPU in code (the segments the map file lists as
                    code), not in data
                  - the stack not below STACK_LOW
  snow          every SNOW_EVERY pictures: plus4emu draws colour $7F where
                a colour register of the TED is written while it draws
                that colour, as the real TED does (VICE and Yape do not);
                no picture of the game has $7F, so any such pixel is snow

Each finding is kept once by its kind (first seen, count) - a run reports
them at its end; fail() is True if there are any.

    g = Game()                  the release disk (a copy: the game saves)
    g.into_map(3)               title, every map opened, the choice, map 3
    g.watch(seconds, until)     a level run, checked, till until() or ended
"""
import ctypes
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from p4emu import P4emu  # noqa: E402

MAP_OCC = 0xD000
OCC_ROUTE, OCC_TRAIN = 1, 0x80
SLOTS, RING, OUT = 8, 64, 255
K_UP, K_DOWN, K_LEFT, K_RIGHT, K_FIRE, K_FAST, K_SLOW, K_LEVEL = 1, 2, 4, 8, 16, 32, 64, 128
STACK_LOW = 0x40
SNOW_EVERY = 25
CODE_SEGMENTS = ('STARTUP', 'LOWCODE', 'CODE', 'OVLCODE', 'BANDS', 'FWRITE', 'SCORES', 'SCPAGE')

_BREAK = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                          ctypes.c_uint16, ctypes.c_uint8)


def code_ranges():
    out, on = [], False
    for line in open(os.path.join(ROOT, 'build', 'trainschedule.map')):
        if line.startswith('Segment list'):
            on = True
        elif on and line.startswith('Exports list'):
            break
        elif on:
            m = re.match(r'(\w+)\s+([0-9A-F]{6})\s+([0-9A-F]{6})', line)
            if m and m.group(1) in CODE_SEGMENTS:
                out.append((int(m.group(2), 16), int(m.group(3), 16)))
    return out


class Game:
    def __init__(self, d64=None):
        self.p = P4emu(d64)
        self.lab = self.p.lab
        L = self.p.lib
        L.Plus4VM_GetStackPointer.restype = ctypes.c_uint16
        L.Plus4VM_GetProgramCounter.restype = ctypes.c_uint16
        self.found = {}                 # kind: [first, count]
        self.hooks = {}
        self._cb = _BREAK(self._on_break)
        L.Plus4VM_SetBreakPointCallback(self.p.vm, self._cb, None)
        L.Plus4VM_SetBPPriorityThreshold(self.p.vm, 0)
        self.code = code_ranges()
        self.sp_min = 0xFF
        self.seconds = 0
        self.pictures = 0

    # ---- memory -------------------------------------------------------------
    def sym(self, name):
        return self.lab['_' + name] if '_' + name in self.lab else self.lab[name]

    def b(self, name, n=1):
        m = self.p.mem(self.sym(name), n)
        return m[0] if n == 1 else list(m)

    def w(self, name, i=0):
        m = self.p.mem(self.sym(name) + 2 * i, 2)
        return m[0] | m[1] << 8

    def poke(self, name, *values):
        self.p.poke(self.sym(name), values)

    # ---- breakpoints ----------------------------------------------------------
    def on(self, name, fn):
        """fn() each time the CPU comes to label name"""
        a = self.sym(name)
        self.hooks[a] = fn
        self.p._ok(self.p.lib.Plus4VM_AddBreakPoint(self.p.vm, 6, a, 3))

    def _on_break(self, ud, ctx, typ, addr, val):
        if not ctx and addr in self.hooks:
            self.hooks[addr]()

    # ---- time and keys ------------------------------------------------------
    def run(self, secs):
        self.p.run_for(secs)

    def wait(self, test, secs, what):
        for _ in range(int(secs * 10)):
            if test():
                return
            self.p.run_for(0.1)
        raise RuntimeError('not in time: ' + what)

    def tap(self, bits, hold=0.1, after=0.3):
        """keys (K_ bits) as the interrupt reads them, pressed and let go"""
        self.poke('dbg_keys', bits)
        self.p.run_for(hold)
        self.poke('dbg_keys', 0)
        self.p.run_for(after)

    def into_map(self, n, unlock=True):
        """from the machine's start into map n (1 on), every map opened
        (unlock False: as the disk has it)"""
        self.wait(lambda: self.b('eng_mode') == 1 and self.b('tk_on') == 1, 120, 'the title')
        if unlock:
            self.poke('unlocked', 0xFF)
        self.tap(K_FIRE)
        self.wait(lambda: self.b('eng_mode') == 2 and self.b('ptr_on') == 0, 30, 'the choice')
        self.run(0.5)
        self.poke('cm_sel', n - 1)
        self.tap(K_FIRE)
        self.wait(lambda: self.b('ptr_on') == 1, 60, 'map %d' % n)
        if self.b('cur_map') != n:
            raise RuntimeError('map %d chosen, %d came' % (n, self.b('cur_map')))

    # ---- checks ---------------------------------------------------------------
    def note(self, kind, what):
        if kind in self.found:
            self.found[kind][1] += 1
        else:
            self.found[kind] = [what, 1]
            print('  !', kind + ':', what, flush=True)

    def fail(self):
        return bool(self.found)

    def report(self):
        for kind, (first, n) in self.found.items():
            print(f'  {kind}: {n} times, first {first}')

    def invariants(self):
        p = self.p
        w, h = self.b('map_w'), self.b('map_h')
        occ = p.mem(MAP_OCC, w * h)
        rs = self.b('r_state', SLOTS)
        head, tail, end = self.b('r_head', SLOTS), self.b('r_tail', SLOTS), self.b('r_end', SLOTS)
        rx, ry = p.mem(self.sym('rx'), SLOTS * RING), p.mem(self.sym('ry'), SLOTS * RING)
        rows = self.b('row_start', 2 * h)
        clock = self.w('clock_s')
        owner = {}
        for s in range(SLOTS):
            if not rs[s]:
                continue
            i = tail[s]
            for _ in range(256):
                x, y = rx[s * RING + (i & 63)], ry[s * RING + (i & 63)]
                if x != OUT:
                    if x >= w or y >= h:
                        self.note('ring off the map', f'second {clock}: slot {s} at {x},{y}')
                    else:
                        c = (rows[2 * y] | rows[2 * y + 1] << 8) + x
                        if (i - tail[s]) & 255 <= (head[s] - tail[s]) & 255:
                            if c in owner and owner[c] != s:
                                self.note('two trains on a cell',
                                          f'second {clock}: slots {owner[c]} and {s} at {x},{y}')
                            owner[c] = s
                            if occ[c] != OCC_TRAIN | s:
                                self.note('train cell not held',
                                          f'second {clock}: slot {s} at {x},{y}: {occ[c]:02x}')
                        elif occ[c] not in (OCC_ROUTE, OCC_TRAIN | s):
                            self.note('authority not held',
                                      f'second {clock}: slot {s} at {x},{y}: {occ[c]:02x}')
                if i == end[s]:
                    break
                i = (i + 1) & 255
            else:
                self.note('ring without end', f'second {clock}: slot {s}')
        for c, o in enumerate(occ):
            if o & OCC_TRAIN and not rs[o & 7]:
                self.note('cell held by no train', f'second {clock}: {c % w},{c // w}: {o:02x}')
        sc, perfect = self.w('score'), self.w('perfect')
        if sc < 0x8000 and sc > perfect:
            self.note('score over the most', f'second {clock}: {sc} of {perfect}')
        self.seconds += 1

    def picture(self, last):
        """after a picture of a level: last, _frames before it"""
        L, vm = self.p.lib, self.p.vm
        f = self.b('frames')
        if (f - last) & 255 != 1:
            self.note('interrupt not once a picture',
                      f'second {self.w("clock_s")}: _frames {last} to {f}')
        pc = L.Plus4VM_GetProgramCounter(vm)
        if not any(a <= pc <= b for a, b in self.code):
            self.note('CPU outside the code', f'second {self.w("clock_s")}: PC ${pc:04X}')
        sp = L.Plus4VM_GetStackPointer(vm) & 0xFF
        self.sp_min = min(self.sp_min, sp)
        if sp < STACK_LOW:
            self.note('stack low', f'second {self.w("clock_s")}: SP ${sp:02X}')
        self.pictures += 1
        if self.pictures % SNOW_EVERY == 0:
            n = len(self.p.snow())
            if n:
                self.note('snow', f'second {self.w("clock_s")}: {n} pixels of $7F')
                self.p.png(os.path.expanduser('~/.cache/trainschedule/test/snow.png'))

    def watch(self, secs, until=None, each=None):
        """the level for so many seconds of the machine's time, or till
        until() or its end; every picture checked, the invariants each
        second of the game; each(picture) for a test's own doing"""
        if self.sym('trains_second') not in self.hooks:
            self.on('trains_second', self.invariants)
        last = self.b('frames')
        for k in range(int(secs * 50)):
            self.p.frame(1)
            self.picture(last)
            last = self.b('frames')
            if each:
                each(k)
                last = self.b('frames')
            if self.b('ended') == 1 or (until and until()):
                return True
        return False

    def stop(self):
        self.p.stop()
