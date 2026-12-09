# Testing the Plus/4 programs

What has worked for testing these programs in emulators, and what to watch out
for: a base for the next project. The platform-independent part, and the other
platforms (MEGA65, PC, browser), are in `../TESTING.md`. When a test script gets
better, the lesson goes in here.

## Ground rules

- **One test at a time.** Every test ends the other test scripts *of its
  own project* and every emulator before it starts (`tests/onetest.py`,
  `kill_other_tests`, `_ours()` by the script's path - other projects' tests
  on the machine are not ours to end). An old emulator left running takes the
  monitor port, and the new test talks to the old program.
- **No window.** VICE and Yape run in `gamescope --backend headless`;
  plus4emu runs inside the test process (its library through ctypes). Nothing
  takes the keyboard focus from whoever works at the machine.
- **A copy of the disk, never the build's own** (`onetest.disk_copy`, and
  `p4emu.py` copies too). The games save on their disks (Simple Soccer's
  league, Train Schedule's best scores), the emulators write that back, and
  the disk that goes out was made from `build/` (Luca got a started league,
  27.11.2026).
- **A sample first, then the long run.** A new or changed test runs once for a
  short while and its numbers are read before the long run. A test stops itself
  with a message when something is plainly wrong (no progress, nothing
  happening), not at its time limit. For a long run in the background, read
  the log early.
- **No loop without a bound in a test script.** Every `while` that waits for
  the game (a menu's choice reached, a screen shown) gets a count and a
  finding when it runs out. A long run also arms
  `faulthandler.dump_traceback_later(limit, exit=True)`: should it hang
  anyway, the log shows the Python line it hung on, and the run ends instead
  of eating the CPU (Train Schedule's soak.py once spun 40 minutes on map 3
  with no picture made, in a `while end_sel != 0: tap(down)`; the sandbox
  allows no gdb/ptrace, so the stack is all there is). And: compare the
  log's progress with the clock - a run that is overdue is a finding too.
- **Pictures for the user to look at go into the project** (`build/mockup/`,
  ignored by git), never under `/tmp`: VS Code runs in a Flatpak sandbox and
  cannot open it. Name them by what they compare, link them relative to the
  workspace so they are clickable.
- **The game does not change for its tests**, except for a few documented
  hooks: `dbg_keys` (keys as if pressed), `dbg_n` (the loop's step fixed,
  so a run comes out the same), an autopilot that plays as a player would,
  and a test build that differs from the release by two bytes patched in
  (`tools/patch.py`: straight into a map, maps unlocked) - no test code in it.
- **Memory:** the machine has 14 GiB and `/tmp` is a 1.5 GB tmpfs. Big things
  (picture series, recordings) go to `~/.cache/<project>/`.

## The three emulators

| | plus4emu | Yape | VICE |
|---|---|---|---|
| How | library in the test (`tests/p4emu.py`) | patched build (`~/.cache/paradroid/yapesdl`), `tests/yape.py` | remote monitor on its own port, `tests/vice.py` |
| Speed | ~5x real time, with the 1541's mechanics | warp | warp |
| TED | closest to the chip: PAL phase, **snow** (colour $7F where a colour register is written while drawn) | timing close to the chip | `$FF1F` and other timing known wrong |
| Breakpoints | yes, with a callback (exec, read, write) | no | yes |
| Memory | any time, `ReadMemory` | monitor (stops mid-instruction!), or shm after `step()` | monitor |
| Sound | audio callback (16-bit, any rate) | `YAPE_WAV` | `-sound -sounddev wav` (not in warp) |

Something that runs in VICE only is not shown to work (Paradroid ran in VICE
and crashed in Yape and plus4emu). Test in plus4emu and Yape at least.

### plus4emu (the most useful)

- Boot from a disk: load `dos1541.rom` into the VM first, else "SEARCHING
  FOR *" for ever. `LOAD"*",8`, wait for the second `READY.` on screen,
  then `RUN` (typed during the load it is lost).
- **Breakpoints with a callback** (`Plus4VM_AddBreakPoint(vm, type, addr, 3)`:
  6 = opcode fetch, 2 = write; `Plus4VM_SetBreakPointCallback`,
  `SetBPPriorityThreshold(vm, 0)`). The callback runs with the machine stopped:
  read memory there, and the state is exactly at that instruction.
  - Time a routine's calls: run in slices of e.g. 200 us and note the slice
    in the callback (Train Schedule `tests/music.py`: every tick of the
    music player, 20 ms apart or not).
  - Follow I/O registers through their writes (the callback gets the value):
    the TED's sound registers picture for picture, compared with a model.
  - Read the game's state where it is whole (see "Invariants" below).
- PC and SP: `Plus4VM_GetProgramCounter`, `Plus4VM_GetStackPointer` - a
  cheap check every picture (the CPU in code, the stack not running low).
- Snow: `P4emu.snow()` - pixels of `$7F` in the last picture; no picture of
  ours has that colour, so any is snow. Only plus4emu (and the real TED) show
  it; write colour registers in the right border of the line before.
- **Lines per frame** (a real TV loses its hold on a frame that is not 312
  lines long - Luca's "the screen goes crazy", which no emulator's picture
  shows): count the video decoder's line callbacks between two frame
  callbacks (Simple Soccer `tests/leaguesync.py`). To find who moved the
  raster counter, run in slices of 4 us and print
  `Plus4VM_GetVideoPositionY` where it does not go up by one, with the PC
  (`TRACE=n`). A counter past 311 runs on to 511 before the frame ends.
- Record sound: `Plus4VM_SetAudioOutputCallback` + `SetAudioSampleRate` +
  `SetEnableAudioOutput(vm, 1)`; samples come stereo-interleaved. Good for
  A/B listening of a change from the real chip's side (build the old version
  with `git stash`, record both).
- RAM at power-on is plus4emu's pattern (`0x99`): what the game does not
  clear has that value - which is how Train Schedule's uncleared `mus_sfx`
  showed itself (voice 2 silent for seconds after the title came). Values left
  as the RAM held them are bugs on the real machine too.

### Yape

- Own build with hooks (patch in `paradroid/tools/yape.patch`): SIGUSR1 =
  the monitor over stdin, SIGUSR2 = the picture as PPM to `$YAPE_SHOT`,
  `YAPE_SHOTN` = a series of pictures, `YAPE_WARP`, `YAPE_WAV`, and
  `YAPE_SHM`: a file it maps - joysticks on the real ports, warp on/off,
  **frames in lockstep** (`step(n)` runs n frames and stops; `smem()` reads the
  memory as it was then, without the monitor). Use shm wherever possible.
- The monitor stops the CPU **in the middle of an instruction**: never swap
  code under it; park the CPU in a waiting loop first (`simple-soccer/tests/moves.py park()`).
  Using the monitor every frame also changes the timing (a fault seen without
  it went away with it).
- Yape emulates no real 1551 (a `.d64` gets a 1541); a 1551 fast loader never
  runs there.
- `step(1)` and a counter the interrupt increments (`_frames`) tell a lost
  interrupt apart from a late one.

### VICE

- One monitor connection for the whole session; `x` lets the machine run, the
  next command stops it again. Own port per project.
- The monitor drops long lines: poke in pieces of 32 bytes.
- `m` reads memory as the CPU sees it: during a KERNAL load, ROM from
  `$8000` on - variables look broken while they are not.
- VICE's true drive writes the track back only when the head moves on or the
  disk is detached: `detach 8` before ending, or the save is not in the file.
- Cycles: the monitor's stopwatch (`sw`), `chis` for an instruction history
  with clocks (profiles down to the source line, `-Ln` labels).

## Patterns that work

- **Invariants instead of expected pictures.** Check what must always hold,
  wherever the game is: for Train Schedule (`trainschedule/tests/game.py`)
  every train's cells are held by it and by no other, its authority is held,
  no cell is held for a train that is not there, the score not over the most,
  the interrupt once a picture, the CPU in code, the stack, no snow. Then any
  way of playing - autopilot, random player, a hand-made case - is a test.
- **Read the state where it is whole.** At a picture's end the main loop is
  anywhere: a train half moved looks like a broken invariant. Hook the check
  on a breakpoint at a point where the state is consistent (Train Schedule:
  the start of `trains_second`, once a game second).
- **A model in Python as the reference.** The music player in Python
  (`tools/song2wav.py`, `mkmusic.unpack`) says what each picture must sound
  like; the test compares the machine's registers with it, picture for
  picture. Same idea: the packer checks its own output by unpacking it.
- **Deterministic runs to compare builds.** Fix the loop's step (`dbg_n`,
  or Simple Soccer's `work3.py`: every turn plays exactly three frames):
  the same input then gives the same game, so a rewrite or a speed-up can be
  compared with what it replaces - state hash equal, only the cycles differ
  (`trace.py`/`tracecmp.py`, `work3.py`).
- **Random play, seeded** (`soak.py` in both games): one thing every few
  seconds, chosen at random from what a player does, macros for what takes
  several steps (set a route: signal, fire, destination, fire). Seeded, so a
  failure can be had again.
- **The autopilot** plays every map to its full score: proof that the
  timetables can be kept, and the base for long checked runs.
- **Interrupts that come late**: an `php` ... `plp` around a routine that
  ends with `cli` gives the I flag back as it was before - set, the frame's
  raster interrupt waits till the next `cli`, and a handler that tells its
  lines apart by `$FF1D` alone (8 bits) takes line 304 for 48. Check the
  frames' lines on every way into a part (from the title, from a page, a
  saved game taken up), not only the usual one.
- **Every picture after an input**: a flicker of one frame is not seen in a
  screenshot taken "after". Take each of the next ten pictures and compare
  the area pixel by pixel with the picture before and the one after: each
  must be one of the two, and what should not change must not
  (`simple-soccer/tests/flagsplit.py`, every team on both sides - only a run
  through all of them found the slow flags; a few chosen by hand passed).
- **Where a frame's time goes**: plus4emu run 4 us at a time
  (`Plus4VM_Run`), the routine of the PC from the label file and the raster
  line printed as the routine changes (`flagsplit.py` TRACE=side:from). Leave
  out a music interrupt's code (Simple Soccer's in the zero page): with a
  digi player it takes most of the CPU, so short routines are long there -
  `show_rows`, 189 colour cells, took 6 ms.
- **Same cost**: when bytes are saved, measure old against new (`work3.py`
  seeds 3 and 5); +100 cycles with the same hash is usually a table that moved
  over a page boundary - pad the saved bytes back to check, then put such tables
  at a fixed page.
- **A wrong picture: the data first.** Render the ground from the build's
  own data (map, characters, colours) as a picture, the same area as the
  report's screenshot: if the fault is there too, it is in the data, not
  the engine. Maps taken from another machine's memory can end in what
  followed them there (Simple Soccer's bottom right corner: the C64's table
  of row places, 0, 79, 158 ... as characters), and a row used twice can be
  right in one place and wrong in the other. Then `consistency.py ends`:
  every cell against the map.
- **Listening samples**: a song changed is made into old and new `.mp3`
  (the model, and a plus4emu recording) for the user to hear before the build.

## Test catalogues

- `trainschedule/tests/` - `maps.py` (all maps, autopilot, full score,
  checked), `soak.py` (random player), `stuck.py` (jam / dead end / leaving a
  map), `best.py` (best scores saved and read back), `music.py` (player
  timing and registers, plus4emu and Yape), `trace.py`/`tracecmp.py`
  (builds compared), profiling (`loopprof.py`, `fprof.py`, `drawcost.py`,
  `calls.py`), `yape_smooth.py`, `loadtime.py`, `screenshots.py`.
- `simple-soccer/tests/` - the most of them: `soak.py`, `work3.py`,
  `snow.py`, `consistency.py`, `league.py`, `flagsplit.py` (the title's
  flags, every picture of every change), `twoplayer.py` (both joysticks,
  all three emulators), `title_music.py`, `trailer.py`/`demo.py` (videos).

## A new project

1. Copy `tests/onetest.py`, `p4emu.py`, `yape.py`, `vice.py` from the newest
   project (change the cache paths and the VICE port).
2. Give the game its hooks from the start: `dbg_keys`, a fixed loop step,
   an autopilot or computer player, a test build by patched bytes.
3. Write down its invariants early and check them in a `game.py` on a
   breakpoint where the state is whole; `maps.py`/`soak.py` on top.
4. Test in plus4emu and Yape, not only VICE; look for snow in plus4emu.
5. Sound: a player model in Python, the registers compared per picture.
