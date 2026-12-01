#!/bin/sh
# Build Simple Soccer: the disk it runs from, build/simple-soccer.d64, and
# the game alone, build/simple-soccer.prg (the tests start that: the title
# without its flags). The data first (tools/mkdata.py, mkmusic.py,
# mkflags.py, mkspinner.py: build/gen/, build/disk/), then the assembly
# (cl65 only assembles it and links), then the disk. On it:
#   simple soccer   the boot (boot.s): the loading screen, the fast loader
#                   (drive.s, fastload.s, as trainschedule's), the rest
#   music           the loading screen's music (music.s with BOOT,
#                   bootmus.cfg), which the title goes on with
#   flags           the title's flags (tools/mkflags.py, data/flags.txt)
#   game            the game, packed by exomizer: it unpacks itself
#   cup, pages      the way back from a match, the league's page (cup.s:
#                   the loading screen, then the rest)
#   title, league   the title again (cup.s loads it), the league saved
# The boot, the flags, the pages and the title packed too (build/pack/);
# the game by ZX0 (tools/zx0, built to build/zx0).
set -e
cd "$(dirname "$0")"
B=${CC65_BIN:-$HOME/.local/share/cc65-vs64/bin}
mkdir -p build/gen
# PACE=2: a picture every second frame instead of every third (game.inc);
# TEMPO=8 or 6: the play at 8/8 or 6/8 of Sensible Soccer's pace instead of
# 7/8 (game.inc; mkdata.py's sin_tab too)
DEFS="${PACE:+--asm-define PACE=$PACE} ${TEMPO:+--asm-define TEMPO=$TEMPO}"
python3 tools/mkdata.py
python3 tools/mkmusic.py
python3 tools/mkflags.py
python3 tools/mkspinner.py
# the loading screen's music first: the game's title takes its song over,
# from where build/gen/bootmus.inc says its voices are
mkdir -p build/disk
$B/cl65 -t none -g --asm-include-dir build/gen --asm-define BOOT=1 -c -o build/bootmus.o music.s
$B/cl65 -t none -C bootmus.cfg -Ln build/bootmus.lbl -o build/disk/music.prg build/bootmus.o
python3 - build/bootmus.lbl build/gen/bootmus.inc <<'PY'
import re, sys
lbl = {m.group(2): int(m.group(1), 16)
       for m in re.finditer(r"^al ([0-9A-F]+) \.(\w+)$", open(sys.argv[1]).read(), re.M)}
names = [('BM_START', 'bm_start'), ('BM_HOOK', 'bm_hook'), ('BM_SYNTH', 'synth'),
         ('BM_STATE', 'v_ptl'), ('BM_DATA', 'm_data'),
         ('BM_PH1', 's_ph1'), ('BM_PH2', 's_ph2'), ('BM_PH3', 's_ph3')]
with open(sys.argv[2], 'w') as f:
    f.write("; the loading screen's music (build.sh, from build/bootmus.lbl)\n")
    for n, l in names:
        f.write('%-11s = $%04X\n' % (n, lbl[l]))
PY
# what outlasts a match (resident.s: the fast loader's Plus/4 half, the
# KERNAL's way back) - its labels for the boot and the game
printf '%s\n' 'MEMORY { RAM: start = $0000, size = $10000, file = %O; }' \
    'SEGMENTS { CODE: load = RAM, type = rw; }' > build/raw.cfg
$B/cl65 -t none -g -C build/raw.cfg -Ln build/resident.lbl -o build/resident.bin resident.s
python3 - build/resident.lbl build/gen/resident.inc <<'PY'
import re, sys
lbl = {m.group(2): int(m.group(1), 16)
       for m in re.finditer(r"^al ([0-9A-F]+) \.(\w+)$", open(sys.argv[1]).read(), re.M)}
names = [('RES_LOAD', 'load', 0), ('RES_NM', 'nm', 1), ('RES_DST', 'dst', 1),
         ('RES_HOOK', 'hook', 1), ('RES_LAST', 'last', 0), ('RES_BUSY', 'busy', 0),
         ('K_GO', 'k_go', 0), ('K_END', 'k_end', 0)]
with open(sys.argv[2], 'w') as f:
    f.write("; resident.s's labels (build.sh, from build/resident.lbl)\n")
    for n, l, add in names:
        f.write('%-11s = $%04X\n' % (n, lbl[l] + add))
PY
for f in simple-soccer engine play pause sound title music cup; do
    $B/cl65 -t plus4 -g --asm-include-dir build/gen $DEFS -c -o build/$f.o $f.s
done
$B/cl65 -t plus4 -g -c -o build/data.o build/gen/data.s
mkdir -p build/disk
$B/cl65 -t plus4 -C simple-soccer.cfg -m build/simple-soccer.map -Ln build/simple-soccer.lbl \
    -o build/simple-soccer.prg build/simple-soccer.o build/engine.o build/play.o build/pause.o build/sound.o build/title.o build/music.o build/cup.o build/data.o
echo "build/simple-soccer.prg: $(stat -c%s build/simple-soccer.prg) bytes"
# the title and the music's interrupt, loaded after it, under the flags the
# boot has put at FLAGS (tools/mkflags.py: build/gen/flags.inc)
python3 - build/simple-soccer.map build/gen/flags.inc <<'PY'
import re, sys
m = open(sys.argv[1]).read()
end = int(re.search(r"^TITLE\s+\S+\s+(\S+)", m, re.M).group(1), 16)
synth = int(re.search(r"^SYNTH\s+\S+\s+\S+\s+(\S+)", m, re.M).group(1), 16)
synth += int(re.search(r"^PAUSEUI\s+\S+\s+\S+\s+(\S+)", m, re.M).group(1), 16)
flags = int(re.search(r"^FLAGS\s+= \$(\S+)", open(sys.argv[2]).read(), re.M).group(1), 16)
if end + 1 + synth > flags:
    sys.exit("the title runs into the flags at $%04X: up to $%04X" % (flags, end + synth))
print("title: up to $%04X, the flags from $%04X" % (end + synth, flags))
PY
# the title again, as a file of its own: cup.s loads it after a match (the
# match's pictures are over it); and the league as the disk keeps it, none
# yet (game.inc L_BLOCK: L_LEN bytes - their sum 0, L_ON 0); and a match
# saved, none yet ("match"), and the league's match, none ("lmatch")
python3 - build/simple-soccer.prg build/simple-soccer.map build/disk/title.prg build/disk/league.prg build/disk/match.prg build/disk/lmatch.prg <<'PY'
import re, sys
prg = open(sys.argv[1], 'rb').read()
m = open(sys.argv[2]).read()
end = int(re.search(r"^TITLE\s+\S+\s+(\S+)", m, re.M).group(1), 16)
synth = int(re.search(r"^SYNTH\s+\S+\s+\S+\s+(\S+)", m, re.M).group(1), 16)
synth += int(re.search(r"^PAUSEUI\s+\S+\s+\S+\s+(\S+)", m, re.M).group(1), 16)   # (pause.s's page)
start = 0xB800                              # (TITLELO: simple-soccer.cfg)
body = prg[2 + start - 0x1001:]
assert len(body) == end + 1 + synth - start, (len(body), end, synth)
open(sys.argv[3], 'wb').write(bytes([0x00, 0xB8]) + body)
L_LEN = 43                                  # game.inc (cup.s asserts it)
open(sys.argv[4], 'wb').write(bytes([0x00, 0x06]) + bytes(L_LEN))
# a match saved (game.inc SAVE_AT - SAVE_END): none yet, but its whole
# length - the fast loader saves into the file as it is
open(sys.argv[5], 'wb').write(bytes([0x00, 0xB3]) + bytes(0xC000 - 0xB300))
open(sys.argv[6], 'wb').write(bytes([0x00, 0xB3]) + bytes(0xC000 - 0xB300))   # (the league's: "lmatch")
print("title: %d bytes, cup: the league's page" % len(body))
PY

# The game packed by ZX0 (unzx0.inc: the boot unpacks it, its loading
# screen and music going on meanwhile), the loader's halves, the boot -
# with where the packed game goes, where it ends unpacked, the number its
# BASIC line SYSes to - and the disk, its files a few sectors further apart
# than the DOS would put them, for the fast loader (tools/mkd64.py): the
# music 20 (as fast as the loader goes); the flags and the game 22 - but
# the game's last MUSIC_LEFT (50) blocks 36, over a turn and a half of the
# disk for each: the loading music starts with them (boot.s zx_hook, some
# 19 seconds before the title), and takes the most of the machine; the
# game unpacked meanwhile. Measured (VICE, plus4emu alike): before the
# music a 1541 misses the next sector at 18, the title after 52 s at 22
# (51.7 at 20); with it at 32 (34 the fastest). A 1551, loading the
# KERNAL's way, takes 35 s (31.5 with 36 throughout - but 46 at 35, 50 at
# 34: it is touchy). The ROM out at the end, so its interrupt goes on.
# The game unpacks over itself: loaded so that it ends
# ZX0's "delta" past where the game ends, below the flags. ZX0 takes over
# a minute for it: packed again only when the game has changed. ZX0_QUICK=1
# packs it quickly instead (seconds, a kilobyte more: for trying a disk out
# only - the next build without it packs it properly again).
EXOMIZER=${EXOMIZER:-$B/exomizer}
ZX0=${ZX0:-build/zx0}
if [ "$ZX0" = build/zx0 ] && [ ! -x build/zx0 -o -n "$(find tools/zx0 -newer build/zx0 -name '*.[ch]')" ]; then
    cc -O2 -o build/zx0 tools/zx0/zx0.c tools/zx0/compress.c tools/zx0/memory.c tools/zx0/optimize.c
fi
mkdir -p build/pack
tail -c +3 build/simple-soccer.prg > build/pack/game.bin
ZX0MODE=optimal
[ -n "$ZX0_QUICK" ] && ZX0MODE=quick
if ! cmp -s build/pack/game.bin build/pack/game.zx0.in || \
        ! grep -qx "mode $ZX0MODE" build/pack/game.zx0.log 2>/dev/null; then
    rm -f build/pack/game.zx0.in
    $ZX0 -f ${ZX0_QUICK:+-q} build/pack/game.bin build/pack/game.zx0 > build/pack/game.zx0.log
    echo "mode $ZX0MODE" >> build/pack/game.zx0.log
    cp build/pack/game.bin build/pack/game.zx0.in
fi
ZXDEF=$(python3 - build/gen/flags.inc ${MUSIC_LEFT:-50} <<'PY'
import re, sys
flags = int(re.search(r"^FLAGS\s+= \$(\S+)", open(sys.argv[1]).read(), re.M).group(1), 16)
body = open('build/pack/game.bin', 'rb').read()
zx = open('build/pack/game.zx0', 'rb').read()
delta = int(re.search(r"delta (\d+)", open('build/pack/game.zx0.log').read()).group(1))
end = 0x1001 + len(body)
at = end + delta - len(zx)
if end + delta > flags:
    sys.exit("the game packed runs into the flags at $%04X" % flags)
open('build/disk/game.prg', 'wb').write(bytes([at & 255, at >> 8]) + zx)
print("--asm-define ZX_AT=%d --asm-define ZX_END=%d --asm-define ZX_BLOCKS=%d --asm-define MUSIC_LEFT=%d"
      % (at, end, (len(zx) + 2 + 253) // 254, int(sys.argv[2])))
PY
)
START=$(python3 -c 'import re, sys; print(int(re.search(rb"\x9e *([0-9]+)", open(sys.argv[1], "rb").read()[:40]).group(1)))' build/simple-soccer.prg)
$B/cl65 -t none -C build/raw.cfg -o build/drive.bin drive.s
$B/cl65 -t none -g -C build/raw.cfg --asm-include-dir build/gen --asm-define GAMESTART=$START $ZXDEF \
    -Ln build/boot.lbl -o build/disk/boot.prg boot.s
# Packed for the disk (build/pack/): the boot by exomizer as the game -
# the KERNAL loads it, slowly: the fewer blocks the better - and the flags,
# the league's pages and the title as exomizer's "raw" files, forwards,
# which the boot and cup.s unpack (unpack.inc). They load to UNP_AT
# ($C000); the title, unpacked over itself to $B800, needs its end and
# exomizer's safety offset under FLAGS (cup.s moves it up to end there).
$EXOMIZER sfx sys -t 4 -q -n -o build/pack/boot.prg build/disk/boot.prg
for f in flags pages title; do
    tail -c +3 build/disk/$f.prg > build/pack/$f.bin
    $EXOMIZER raw -o build/pack/$f.exo build/pack/$f.bin > build/pack/$f.log
done
python3 - build/gen/flags.inc <<'PY'
import re, sys
flags = int(re.search(r"^FLAGS\s+= \$(\S+)", open(sys.argv[1]).read(), re.M).group(1), 16)
UNP_AT = 0xC000                             # unpack.inc
for f in ('flags', 'pages', 'title'):
    body = open('build/pack/%s.bin' % f, 'rb').read()
    exo = open('build/pack/%s.exo' % f, 'rb').read()
    safety = int(re.search(r"safety offset is (\d+)", open('build/pack/%s.log' % f).read()).group(1))
    if UNP_AT + len(exo) > flags:
        sys.exit("%s packed runs into the flags at $%04X" % (f, flags))
    TITLE_AT = 0xB800                       # (cup.s TITLE_AT)
    if f == 'title' and TITLE_AT + len(body) + safety > flags:
        sys.exit("the title cannot unpack over itself: up to $%04X, safety %d, the flags at $%04X"
                 % (TITLE_AT + len(body) - 1, safety, flags))
    open('build/pack/%s.prg' % f, 'wb').write(bytes([UNP_AT & 255, UNP_AT >> 8]) + exo)
    print("%s: %d bytes, packed %d" % (f, len(body), len(exo)))
PY
python3 tools/mkd64.py build/simple-soccer.d64 "simple soccer" ss ${INTERLEAVE:-15} \
    "simple soccer=build/pack/boot.prg" music@${MUSIC_INTERLEAVE:-20}=build/disk/music.prg \
    flags@${GAME_HEAD:-22}=build/pack/flags.prg game@${GAME_HEAD:-22},${GAME_INTERLEAVE:-36}:${MUSIC_LEFT:-50}=build/disk/game.prg \
    cup@${MUSIC_INTERLEAVE:-20}=build/disk/cup.prg pages@${MUSIC_INTERLEAVE:-20}=build/pack/pages.prg \
    title@${MUSIC_INTERLEAVE:-20}=build/pack/title.prg \
    league@${MUSIC_INTERLEAVE:-20}=build/disk/league.prg \
    match@${MUSIC_INTERLEAVE:-20}=build/disk/match.prg \
    lmatch@${MUSIC_INTERLEAVE:-20}=build/disk/lmatch.prg
echo "build/simple-soccer.d64: boot $(stat -c%s build/disk/boot.prg) (packed $(stat -c%s build/pack/boot.prg)), game $(stat -c%s build/pack/game.bin), packed $(stat -c%s build/pack/game.zx0) bytes"

