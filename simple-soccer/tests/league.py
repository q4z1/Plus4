#!/usr/bin/env python3
"""The way back from a match, and the league, from the disk in VICE.

    tests/league.py [drive] [what]

drive: 1541 (the fast loader, the default) or 1551 (the KERNAL's way).
what:  back    a match to its full time, fire: the title again, the
               choices as they were
       league  a new league (LEAGUE), its page; its first match played to
               full time (the score poked); the page again - its result,
               the computer's of the matchday, the table; saved; back to
               the title (CONTINUE)
       saved   a league saved on the disk: the boot loads it, the title
               offers CONTINUE, its page
       two     two players: each one's match against the computer, then
               (a league saved before its last matchday) theirs, the end
               (saved as over, no word of it: Luca); fire on the winner's
               page: the title with the players' teams, LEAGUE (not the
               league's first and second)
       ask     a league going on, nothing saved: MODE alone (the second
               line hidden, passed over); LEAGUE comes with CONTINUE -
               its page as it was; back, the second line to NEW, its note
               (the home team's frame and name, nothing of the away
               team's, its line in reach); fire: a new league at once, no
               question
       keepsave a match and a league's match saved, each its own file:
               MATCH, CONTINUE first; LEAGUE, CONTINUE - the page with
               RESUME THE MATCH; LEAGUE, NEW drops the league's only
       look    the title's teams as the mode has them (the league: no
               away team with one player; PLAYER 1 and 2 with two)
       quit    a match left from its pause (pause.s): RUN/STOP, QUIT, not
               saved - the title, no winner's page; then a league's match so:
               its page, the league as it was; then training: QUIT, no
               SAVE THE MATCH? - the title, nothing saved
       savegame a match saved from its pause (QUIT, YES): the title,
               MATCH, CONTINUE first - the match as it was; then a
               league's match saved ("lmatch"): LEAGUE, CONTINUE, its
               page's RESUME THE MATCH - played out, its result in it
       ghost   a league going on, the stick through MODE and the second
               line: no write shows its note or a changing word that
               should not be seen (Luca 28.11.: a ghost line)
       walksave a match saved while the teams come on: taken up, its
               kick-off on the middle spot (Luca 28.11.: stuck at 0,0)
       halfsave a match at half time (Luca 05.12.: a break): the teams
               off, the match saved in the break and taken up - fire there
               brings them on again, the sides changed; saved again as they
               come on and taken up: the yellow team's kick-off on the
               middle spot, the sides still changed, taken
       flags   a league before its last matchday, a match saved meanwhile
               (MATCH is CONTINUE then, which shows no teams): the
               league's end - its winner's page with both flags and names
               (Luca 03.12.: text only); fire: LEAGUE, the player's team.
               Then a match while one is saved: its winner's page both
               teams, the title after it CONTINUE with none
       reset   the title's choices in RAM (LEAGUE, two teams, 7 minutes,
               two players), a soft reset, the disk loaded anew: the
               title the first time's again (Luca: the same team and
               LEAGUE after a reset)
       all     all of them (the default)

The match is not played out: its minute is poked to 89. The joystick is
the engine's dbg_joy. Screens go to ~/.cache/simple-soccer/league-*.png.
"""
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vice import Vice  # noqa: E402
from shot import labels  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
D64 = os.path.join(HERE, '..', 'build', 'simple-soccer.d64')
CLOCK = 1773447                 # the TED's CPU clock (VICE's stopwatch)
CACHE = os.path.expanduser('~/.cache/simple-soccer')
FIRE, UP, DOWN = 0x10, 0x01, 0x02
K_VARS, K_CH, L_BLOCK = 0xFCE0, 0xFCE7, 0xFFC8
PAGE_BG = 0x05                  # (game.inc: the pages' ground, title's too)

lab = labels()
# the teams' numbers, by their names (title.s's list: new teams move the
# numbers of those after them)
T = {n: i for i, n in enumerate(re.findall(r'^\s+team "([^"]+)"', open(
    os.path.join(HERE, '..', 'title.s')).read(), re.M))}
CAN, CRO, GER, BRA, ITA = T['CANADA'], T['CROATIA'], T['GERMANY'], T['BRAZIL'], T['ITALY']
# a league: Germany, Denmark, Canada, Belgium, Australia, Argentina,
# Sweden, Hungary
LG_TEAMS = [GER, T['DENMARK'], CAN, T['BELGIUM'], T['AUSTRALIA'], T['ARGENTINA'],
            T['SWEDEN'], T['HUNGARY']]


def ram(v, addr, n):
    """RAM, not the ROM over it"""
    v.cmd('bank ram')
    out = v.mem(addr, n)
    v.cmd('bank cpu')
    return out


def screen(v, base=0x0C00):
    """the text screen as lines: the ROM's screen codes, or cup.s's page's
    (its characters at $E000: "D" to "_" from 0, " " to "C" from 64, the
    name's big letters between)"""
    codes = v.mem(base, 1000)
    page = v.mem(0xFF13, 1)[0] & 0xFC == 0xE0
    lines = []
    for r in range(25):
        s = ''
        for c in codes[r * 40:r * 40 + 40]:
            c &= 0x7F
            if page:
                s += chr(c + 68) if c < 28 else chr(c - 32) if 64 <= c < 100 else '?'
            else:
                s += chr(c + 64) if 1 <= c <= 26 else (chr(c) if 32 <= c < 64 else ' ' if c == 0 else '?')
        lines.append(s.rstrip())
    return lines


def wait(v, test, what, seconds=120):
    t = time.time()
    while time.time() - t < seconds:
        if test():
            return
        v.run_for(0.2)
    v.screenshot(os.path.join(CACHE, 'league-stuck.png'))
    raise RuntimeError('waited in vain: ' + what)


def title_text(v):
    """the title's screen (its own font: ASCII), as lines"""
    codes = v.mem(0xEC00, 1000)
    return [''.join(chr(c) if 32 <= c < 96 else ' ' for c in codes[r * 40:r * 40 + 40]).rstrip()
            for r in range(25)]


def winner(v, head, second, vs, name):
    """the winner's page: its lines; fire, and it is the title"""
    v.run_for(1)
    t = title_text(v)
    print('\n'.join(l for l in t if l))
    v.screenshot(os.path.join(CACHE, f'league-{name}.png'))
    assert head in t[5] and second in t[7] and vs in t[14], 'not the winner\'s page'
    assert not t[3].strip() and not t[8].strip() and not t[22].strip() and not t[24].strip(), \
        'the foot (or the second line) still there'
    press(v)
    v.run_for(1)
    t = title_text(v)
    assert 'MATCH LENGTH' in t[5] and 'VS' in t[14] and 'KICK OFF' in t[20] and 'PORT' in t[22], \
        'not the title after it'
    v.screenshot(os.path.join(CACHE, f'league-{name}-title.png'))


def at_title(v):
    return v.mem(0xFFFE, 2) == [lab['synth'], 0] and v.mem(0xFF06, 1)[0] & 0x10


def in_match(v):
    """the match's pictures (from $C000) shown, multicolour - not the
    loading screens (at $0800, multicolour too: the ball)"""
    return v.mem(0xFFFE, 2)[1] != 0 and v.mem(0xFF06, 1)[0] & 0x10 and \
        v.mem(0xFF07, 1)[0] & 0x10 and v.mem(0xFF14, 1)[0] >= 0xC0


def press(v, bits=FIRE, hold=0.02):
    v.poke(lab['dbg_joy'], [bits])
    v.run_for(hold)
    v.poke(lab['dbg_joy'], [0])
    v.run_for(0.3)


def full_time(v, goals=None):
    """the match to its 89th minute, the score as given; then till full
    time"""
    wait(v, lambda: in_match(v) and ram(v, lab['enter'], 1)[0] == 0,
         'the teams on (play.s walk_on)')
    if goals:
        v.poke(lab['score'], goals)
    v.poke(lab['game_min'], [89])
    for _ in range(100):        # (the kick-off: the stick)
        if v.mem(lab['full'], 1)[0]:
            break
        v.poke(lab['dbg_joy'], [UP | FIRE])
        v.run_for(0.02)
        v.poke(lab['dbg_joy'], [0])
        v.run_for(0.1)
    print('full time', v.mem(lab['full'], 1), 'minute', v.mem(lab['game_min'], 1),
          'score', v.mem(lab['score'], 2))
    assert v.mem(lab['full'], 1)[0]
    if goals:
        v.poke(lab['score'], goals)
    v.run_for(1)                # (the result shown 2 seconds at least)
    assert v.mem(lab['full'], 1)[0], 'gone on from full time'
    return v.mem(lab['score'], 2)


def page(v, name):
    lines = screen(v)
    print('\n'.join(lines))
    v.screenshot(os.path.join(CACHE, f'league-{name}.png'))
    return lines


def on_page(v):
    """cup.s's page: its menu drawn, the screen at $0C00"""
    return v.mem(0xFF14, 1)[0] == 0x08 and any('NEXT MATCH' in l or 'TITLE' in l or 'LEAGUE' in l
                                               for l in screen(v)[23:25])


def back(v):
    wait(v, lambda: at_title(v), 'the title')
    v.run_for(1)
    v.screenshot(os.path.join(CACHE, 'league-title1.png'))
    print('choices', ram(v, K_CH, 7))
    v.poke(K_CH, [1, 0, 0, CAN, CRO, 2, 3])     # 5 minutes, Canada - Croatia
    press(v)                                # (fire: let go of)
    wait(v, lambda: in_match(v), 'the match', 60)
    print('match: teams', ram(v, K_CH + 3, 2), 'min_frames', v.mem(lab['min_frames'], 1))
    sc = full_time(v)
    press(v)
    t = time.time()
    wait(v, lambda: at_title(v), 'the title again', 180)
    print(f'back at the title after {time.time() - t:.1f} s (warp)')
    winner(v, 'FULL TIME', 'A DRAW' if sc[0] == sc[1] else
           ('CANADA WINS' if sc[0] > sc[1] else 'CROATIA WINS'), '%d - %d' % tuple(sc), 'winner')
    print('choices', ram(v, K_CH, 7))
    assert ram(v, K_CH, 7)[:5] == [1, 0, 0, CAN, CRO], 'the choices lost'
    v.screenshot(os.path.join(CACHE, 'league-title2.png'))


def league(v):
    wait(v, lambda: at_title(v), 'the title')
    v.run_for(1)
    v.poke(K_CH, [0, 0, 2, GER, BRA, 0, 0])    # LEAGUE: Germany
    press(v)
    wait(v, lambda: on_page(v), 'the page', 180)
    v.run_for(2)
    lines = page(v, 'new')
    lg = ram(v, L_BLOCK, 42)
    print('league', lg)
    assert lg[1] == 1 and sum(lg) & 255 == 0
    press(v)                                # PLAY THE NEXT MATCH
    wait(v, lambda: in_match(v), 'the league match', 60)
    print('match: teams', ram(v, K_CH + 3, 2), 'two', ram(v, K_CH + 1, 1))
    full_time(v, [3, 1])
    press(v)
    wait(v, lambda: on_page(v), 'the page after', 180)
    v.run_for(2)
    lines = page(v, 'played')
    lg = ram(v, L_BLOCK, 42)
    print('league', lg)
    assert sum(lg) & 255 == 0
    assert any('SAVED' in l for l in lines), 'not saved'
    press(v, DOWN)                          # BACK TO THE TITLE
    press(v)
    wait(v, lambda: at_title(v), 'the title after the page', 180)
    v.run_for(1)
    print('choices', ram(v, K_CH, 7))
    v.screenshot(os.path.join(CACHE, 'league-title3.png'))


def paused(v):
    """the pause's page (pause.s): its "PAUSE" at row 9"""
    return v.mem(0xFF14, 1)[0] == 0xE8 and bytes(v.mem(0xEC00 + 9 * 40 + 17, 5)) == bytes([16, 1, 21, 19, 5])


def resumed(v, stop=None):
    """a saved match taken up: its pause page first (Luca: fire to go on),
    nothing played meanwhile - then fire, CONTINUE (a break at stop first:
    the match held at its first frame, not played on in the warp)"""
    wait(v, lambda: paused(v), 'the pause page of the match taken up', 240)
    fr = v.mem(lab['frame_n'], 1)[0]
    v.run_for(2)
    v.screenshot(os.path.join(CACHE, 'league-save-paused.png'))
    assert paused(v) and v.mem(lab['frame_n'], 1)[0] == fr, 'the match went on without fire'
    if stop is not None:
        v.cmd('break %04x' % stop)
    press(v)
    print('resumed: the pause page first, fire goes on')


def ball_turns(v, done, what, seconds=240):
    """till done(): while the loading screen's ball is there (cup.s ld_go:
    its codes at row 11, the screen at $0C00), it turns - its interrupt's
    frame count (ld_f) on, never the same for more than a few frames of
    VICE's own time (Luca 27.11.: it stood still while a match was saved
    and taken up again)"""
    v.cmd('sw reset')
    t, seen, longest, cur = time.time(), 0, 0, None
    while not done():
        if time.time() - t > seconds:
            v.screenshot(os.path.join(CACHE, 'league-stuck.png'))
            raise RuntimeError('waited in vain: ' + what)
        ball = (v.mem(0x0C00 + 11 * 40 + 18, 1)[0] == 73
                and v.mem(0xFF14, 1)[0] & 0xF8 == 0x08)
        f = v.mem(lab['ld_f'], 1)[0]
        cyc = int(re.search(r'Stopwatch:\s*(\d+)', v.cmd('sw')).group(1))
        if not ball:
            cur = None
        elif cur and cur[0] == f:
            longest = max(longest, cyc - cur[1])
        else:
            cur = (f, cyc)
        seen += ball
        v.run_for(0.02)
    still = longest / CLOCK
    print('%s: the ball seen %d times, still at most %.2f s' % (what, seen, still))
    assert seen >= 3, what + ': no ball'
    assert still < 0.15, what + ': the ball still for %.2f s' % still


def pause_quit(v, name):
    """the match on: RUN/STOP (pause.s dbg_key) - the pause - then QUIT"""
    wait(v, lambda: in_match(v), 'the match', 60)
    v.run_for(1)
    v.poke(lab['dbg_key'], [0x80])
    wait(v, lambda: paused(v), 'the pause', 30)
    v.poke(lab['dbg_key'], [0])
    v.run_for(0.5)
    v.screenshot(os.path.join(CACHE, f'league-{name}-pause.png'))
    press(v, DOWN)
    press(v)                                # QUIT
    v.run_for(0.5)
    press(v)                                # SAVE THE MATCH? NO (the first)


def savegame(v):
    if on_page(v):                          # (after quit: the league's page)
        press(v, DOWN)                      # BACK TO THE TITLE
        press(v)
    wait(v, lambda: at_title(v), 'the title', 180)
    v.run_for(1)
    v.poke(K_CH, [1, 0, 0, CAN, CRO, 2, 3])     # a match: Canada - Croatia
    press(v)
    wait(v, lambda: in_match(v), 'the match', 60)
    v.run_for(1)
    v.poke(lab['score'], [2, 1])
    v.poke(lab['game_min'], [37])
    v.run_for(0.5)
    v.poke(lab['dbg_key'], [0x80])          # RUN/STOP
    wait(v, lambda: paused(v), 'the pause', 30)
    v.poke(lab['dbg_key'], [0])
    v.run_for(0.5)
    press(v, DOWN)
    press(v)                                # QUIT
    v.run_for(0.5)
    v.screenshot(os.path.join(CACHE, 'league-save-ask.png'))
    q = bytes(v.mem(0xEC00 + 9 * 40 + 12, 15))
    assert q == bytes([19, 1, 22, 5, 32, 20, 8, 5, 32, 13, 1, 20, 3, 8, 63]), 'not the question: %r' % q
    press(v, DOWN)
    press(v)                                # YES (the second)
    ball_turns(v, lambda: at_title(v), 'the match saved')
    v.run_for(1)
    lg = ram(v, L_BLOCK, 43)
    print('saved: L_SAVED', lg[42], 'sum ok', sum(lg) & 255 == 0)
    assert lg[42] == 1 and sum(lg) & 255 == 0, 'not saved'
    v.screenshot(os.path.join(CACHE, 'league-save-title.png'))
    t = title_text(v)
    assert ram(v, K_CH + 2, 1) == [4] and 'MATCH' in t[7] and 'CONTINUE' in t[8], \
        'the match saved: not MATCH, CONTINUE first'
    press(v)                                # MATCH, CONTINUE
    ball_turns(v, lambda: paused(v), 'the match taken up')
    resumed(v)
    wait(v, lambda: in_match(v), 'the match again', 240)
    v.run_for(1)
    sc, mi = v.mem(lab['score'], 2), v.mem(lab['game_min'], 1)[0]
    lg = ram(v, L_BLOCK, 43)
    print('resumed: score', sc, 'minute', mi, 'L_SAVED', lg[42])
    v.screenshot(os.path.join(CACHE, 'league-save-resumed.png'))
    assert sc == [2, 1] and 37 <= mi <= 38 and lg[42] == 0, 'not the match saved'
    print('savegame: saved and taken up again')
    # a league's match saved, taken up (CONTINUE: the match first), played
    # out: its result in the league
    v.poke(lab['dbg_key'], [0x80])          # (this one left first)
    wait(v, lambda: paused(v), 'the pause', 30)
    v.poke(lab['dbg_key'], [0])
    v.run_for(0.5)
    press(v, DOWN)
    press(v)                                # QUIT
    v.run_for(0.5)
    press(v)                                # NO (the first)
    wait(v, lambda: at_title(v), 'the title', 240)
    v.run_for(1)
    going = ram(v, L_BLOCK + 1, 1)[0] == 1
    v.poke(K_CH, [0, 0, 3 if going else 2, GER, BRA, 0, 0])   # LEAGUE: Germany
    press(v)
    wait(v, lambda: on_page(v), 'the page', 180)
    v.run_for(2)
    before = ram(v, L_BLOCK, 43)
    press(v)                                # PLAY THE NEXT MATCH
    wait(v, lambda: in_match(v), 'the league match', 60)
    v.run_for(1)
    v.poke(lab['dbg_key'], [0x80])
    wait(v, lambda: paused(v), 'the pause', 30)
    v.poke(lab['dbg_key'], [0])
    v.run_for(0.5)
    press(v, DOWN)
    press(v)                                # QUIT
    v.run_for(0.5)
    press(v, DOWN)
    press(v)                                # YES (the second)
    wait(v, lambda: at_title(v), 'the title after saving', 240)
    v.run_for(1)
    assert ram(v, L_BLOCK + 42, 1)[0] == 4, 'the league\'s match not saved as a league\'s'
    v.poke(K_CH + 2, [3])                   # LEAGUE, CONTINUE: its page,
    press(v)                                # RESUME THE MATCH there
    wait(v, lambda: on_page(v), 'the page with the match saved', 180)
    v.run_for(2)
    lines = page(v, 'save-league-page')
    assert 'RESUME THE MATCH' in lines[23], 'not RESUME THE MATCH'
    press(v)
    ball_turns(v, lambda: paused(v), 'the league\'s match taken up')
    resumed(v)
    wait(v, lambda: in_match(v), 'the league match again', 240)
    full_time(v, [4, 0])
    press(v)
    wait(v, lambda: on_page(v), 'the page after it', 240)
    v.run_for(2)
    page(v, 'save-league')
    after = ram(v, L_BLOCK, 43)
    print('league before', before, '\nleague after ', after)
    m = before.index(255, 14)                # (the first match still to play)
    assert after[m] in (0x40, 0x04) and after[42] == 0, 'its result not in the league'
    print('savegame: a league\'s match saved, taken up, its result in the league')


def ghost(drive):
    """a league going on: the stick through MODE and the second line
    (MATCH, TRAINING, LEAGUE; CONTINUE, NEW and back), every write to
    the second line's colours or words watched - each column seen then
    as it was seen before the move or as it is seen after it, never
    anything else (Luca 28.11.: a ghost line for a frame from LEAGUE to
    TRAINING - the note, OLD ONE GOES, coloured to be seen with each move,
    then hidden again; the word changed while seen)"""
    lg = [0, 1, 0, 0, 0, 0] + LG_TEAMS + [0x13, 0x21, 0x00, 0x03] + [255] * 24
    v = boot_with(lg, drive)
    col = 0xE800 + 8 * 40 + 7               # (title.s TCOL, GAME_ROW,
    code = col + 0x400                      # LINE_COL; MENU_W 27)
    hits, wrong = 0, []

    def look():
        c, w = v.mem(col, 27), v.mem(code, 27)
        return [w[i] if c[i] & 0x7F != PAGE_BG else None for i in range(27)]

    def text(lk):
        return ''.join('.' if x is None else chr(x + 64 if 0 < x < 27 else x) for x in lk)
    try:
        v.cmd('break %04x' % lab['joy_scan'])
        v.cmd('watch store %04x %04x' % (col, col + 26))
        v.cmd('watch store %04x %04x' % (code, code + 26))

        def frames(n, bits, seen):
            nonlocal hits
            v.poke(lab['dbg_joy'], [bits])
            while n:
                pc = int(re.findall(r'\(C:\$([0-9a-f]{4})\)', v.cmd('x'))[-1], 16)
                if pc == lab['joy_scan']:
                    n -= 1
                else:
                    hits += 1
                    seen.append(look())
        moves = [UP, UP, UP, DOWN, DOWN, 0x08, 0x08, DOWN, 0x08, 0x04, 0x08, UP,
                 0x04, 0x08, 0x04, 0x04, 0x08, 0x08, DOWN, 0x08, UP, 0x04, 0x04]
        before = look()
        looks = {text(before)}
        for m in moves:                     # (from the length: MODE, then
            seen = []                       # RIGHT, LEFT and the second line)
            frames(3, m, seen)
            frames(6, 0, seen)
            after = look()
            looks.add(text(after))
            for lk in seen:
                if any(x is not None and x != before[i] and x != after[i] for i, x in enumerate(lk)):
                    wrong.append('%s between %s and %s' % (text(lk), text(before), text(after)))
            before = after
        v.cmd('del')
        v.screenshot(os.path.join(CACHE, 'league-ghost.png'))
    finally:
        v.stop()
    print('ghost: %d writes watched, %d wrong; the line seen as %s' % (hits, len(wrong), sorted(looks)))
    for w in wrong[:8]:
        print('  ', w)
    assert hits > 50 and len(looks) == 3 and not wrong, 'a ghost line'


def walksave(drive):
    """a match saved while the teams come on (play.s walk_on), taken up:
    no coming on then (enter not saved) - its kick-off through restart,
    the ball on the middle spot, the stick able to take it (Luca 28.11.:
    the view in the corner, 0,0, the match stuck)"""
    v = Vice(D64, CACHE, drive=drive, title=True)
    try:
        wait(v, lambda: at_title(v), 'the title')
        v.run_for(1)
        v.poke(K_CH, [1, 0, 0, CAN, CRO, 2, 3])
        v.cmd('break %04x' % lab['play_frame'])
        press(v)
        for _ in range(60):                 # (60 frames: half of them out)
            v.cmd('x')
        enter = v.mem(lab['enter'], 1)[0]
        v.cmd('del')
        assert enter, 'not coming on'
        v.poke(lab['dbg_key'], [0x80])
        wait(v, lambda: paused(v), 'the pause', 30)
        v.poke(lab['dbg_key'], [0])
        v.run_for(0.5)
        press(v, DOWN)
        press(v)                            # QUIT
        v.run_for(0.5)
        press(v, DOWN)
        press(v)                            # YES
        wait(v, lambda: at_title(v), 'the title after saving', 240)
        v.run_for(1)
        press(v)                            # MATCH, CONTINUE
        resumed(v)
        v.run_for(2)
        ball = [v.mem(lab[n] + 22, 1)[0] for n in ('o_xl', 'o_xh', 'o_yl', 'o_yh')]
        cam = v.mem(lab['cam_x'], 4)
        print('taken up: the ball', ball, 'the view', cam)
        v.screenshot(os.path.join(CACHE, 'league-walksave.png'))
        assert ball == [304 & 255, 304 >> 8, 369 & 255, 369 >> 8], 'the ball not on the middle spot'
        assert cam[1] or cam[0], 'the view in the corner'
        for _ in range(30):                 # (the kick-off: the stick)
            if v.mem(lab['kickoff'], 1)[0] == 0:
                break
            press(v, UP | FIRE)
        assert v.mem(lab['kickoff'], 1)[0] == 0, 'no kick-off'
        print('walksave: saved while coming on, the kick-off taken')
    finally:
        v.stop()


def save_resume(v, stop=None):
    """RUN/STOP, QUIT, YES; the title's CONTINUE: the match taken up,
    its pause page, fire"""
    v.poke(lab['dbg_key'], [0x80])
    wait(v, lambda: paused(v), 'the pause', 30)
    v.poke(lab['dbg_key'], [0])
    v.run_for(0.5)
    press(v, DOWN)
    press(v)                                # QUIT
    v.run_for(0.5)
    press(v, DOWN)
    press(v)                                # YES
    wait(v, lambda: at_title(v), 'the title after saving', 240)
    v.run_for(1)
    press(v)                                # MATCH, CONTINUE
    resumed(v, stop)


def halfsave(drive):
    """half time's break (play.s clock, new_match, second) saved and
    taken up, then the second half's coming on saved and taken up"""
    m = lambda n, i=0: v.mem(lab[n] + i, 1)[0]     # noqa: E731
    v = Vice(D64, CACHE, drive=drive, title=True)
    try:
        wait(v, lambda: at_title(v), 'the title')
        v.run_for(1)
        v.poke(K_CH, [1, 0, 0, CAN, CRO, 2, 3])
        press(v)
        wait(v, lambda: in_match(v) and not m('enter') and m('kickoff'), 'the kick-off', 120)
        v.poke(lab['score'], [2, 1])        # (45 before the kick-off: the
        v.poke(lab['game_min'], [45])       # whistle as soon as it is taken,
        for _ in range(30):                 # the ball still in the middle)
            if m('full'):
                break
            press(v, UP | FIRE)
        wait(v, lambda: m('full'), 'half time', 120)
        assert m('half') == 1 and m('flip') == 1, 'half time: not the second half'
        wait(v, lambda: m('full') == 1, 'all gone', 120)
        v.run_for(1)
        v.screenshot(os.path.join(CACHE, 'league-halfsave-break.png'))
        save_resume(v)
        v.run_for(2)
        assert m('full') == 1 and m('game_min') == 45 and not m('kickoff'), 'the break gone (full %d)' % m('full')
        offs = [m('o_off', i) for i in range(22)]
        assert all(o & 0x81 == 0x81 for o in offs), 'not all gone: %s' % offs
        print('halfsave: the break taken up, all gone, waiting')
        v.cmd('break %04x' % lab['play_frame'])     # (frame by frame: the
        v.poke(lab['dbg_joy'], [FIRE])              # warp would run the walk
        for _ in range(60):                         # on to its end)
            v.cmd('x')
            if m('enter'):
                break
        v.poke(lab['dbg_joy'], [0])         # (the second half: coming on)
        for _ in range(60):
            v.cmd('x')
        v.cmd('del')
        assert m('enter') and not m('full'), 'not coming on (enter %d, full %d)' % (m('enter'), m('full'))
        assert not any(m('o_off', i) for i in range(22)), 'one still off'
        save_resume(v, lab['play_frame'])   # (frame by frame: the warp
        for _ in range(10):                 # plays on)
            v.cmd('x')
        ball = [m(n, 22) for n in ('o_xl', 'o_xh', 'o_yl', 'o_yh')]
        v.screenshot(os.path.join(CACHE, 'league-halfsave.png'))
        assert ball == [304 & 255, 304 >> 8, 369 & 255, 369 >> 8], \
            'the ball not on the middle spot: %s, kick-off %d, dead %d, enter %d, minute %d, score %d-%d' % (
                ball, m('kickoff'), m('dead_t'), m('enter'), m('game_min'), m('score'), m('score', 1))
        assert m('kickoff') and m('taker') == 20 and m('rs_team') == 1 and m('flip') == 1, \
            'kick-off %d, taker %d, team %d, flip %d' % (m('kickoff'), m('taker'), m('rs_team'), m('flip'))
        for _ in range(3000):               # (the computer's, after a while)
            v.cmd('x')
            if not m('kickoff'):
                break
        v.cmd('del')
        assert not m('kickoff'), 'the kick-off not taken'
        assert m('game_min') == 45 and m('score') == 2 and m('score', 1) == 1, 'minute %d' % m('game_min')
        print('halfsave: saved while coming on, the yellow team kicked off, the sides changed')
    finally:
        v.stop()


def quit_(v):
    wait(v, lambda: at_title(v), 'the title')
    v.run_for(1)
    v.poke(K_CH, [1, 0, 0, CAN, CRO, 2, 3])     # a match: Canada - Croatia
    press(v)
    pause_quit(v, 'quit')
    wait(v, lambda: at_title(v), 'the title after quitting', 180)
    v.run_for(1)
    t = title_text(v)
    v.screenshot(os.path.join(CACHE, 'league-quit-title.png'))
    assert 'MATCH LENGTH' in t[5] and 'KICK OFF' in t[20], 'not the title (a winner\'s page?)'
    print('quit: the title, no winner\'s page')
    going = ram(v, L_BLOCK + 1, 1)[0] == 1  # (one going on: CONTINUE)
    v.poke(K_CH, [0, 0, 3 if going else 2, GER, BRA, 0, 0])   # LEAGUE: Germany
    press(v)
    wait(v, lambda: on_page(v), 'the page', 180)
    v.run_for(2)
    before = ram(v, L_BLOCK, 42)
    press(v)                                # PLAY THE NEXT MATCH
    pause_quit(v, 'quit-league')
    wait(v, lambda: on_page(v), 'the page after quitting', 180)
    v.run_for(2)
    page(v, 'quit-league')
    after = ram(v, L_BLOCK, 42)
    print('league before', before, '\nleague after ', after)
    assert after == before, 'the league changed'
    print('quit: the league\'s page, the match still to play')
    # training: QUIT, no SAVE THE MATCH? (Luca, 28.11.: none to continue)
    press(v, DOWN)
    press(v)                                # BACK TO THE TITLE
    wait(v, lambda: at_title(v), 'the title', 180)
    v.run_for(1)
    v.poke(K_CH, [0, 0, 1, CAN, CRO, 2, 3])     # training
    press(v)
    wait(v, lambda: in_match(v), 'the training', 60)
    v.run_for(1)
    v.poke(lab['dbg_key'], [0x80])
    wait(v, lambda: paused(v), 'the pause', 30)
    v.poke(lab['dbg_key'], [0])
    v.run_for(0.5)
    press(v, DOWN)
    press(v)                                # QUIT: the title at once
    wait(v, lambda: at_title(v), 'the title after training', 180)
    v.run_for(1)
    lg = ram(v, L_BLOCK, 43)
    assert lg[42] & 1 == 0 and v.mem(lab['alt_of'], 1) == [0], 'training saved'
    print('quit: training left, no question, nothing saved')


SECTORS = [0] + [21] * 17 + [19] * 7 + [18] * 6 + [17] * 5


def d64_put(image, name, data):
    """data into the file's first sector, after its load address (as the
    fast loader saves: into the file as it is)"""
    d = bytearray(open(image, 'rb').read())
    off = lambda t, s: (sum(SECTORS[1:t]) + s) * 256
    t, s = 18, 1
    while t:
        sec = d[off(t, s):off(t, s) + 256]
        for e in range(8):
            ent = sec[e * 32:e * 32 + 32]
            if ent[2] and ent[5:21].rstrip(b'\xa0') == name.upper().encode():
                o = off(ent[3], ent[4]) + 4
                d[o:o + len(data)] = bytes(data)
                return d
        t, s = sec[0], sec[1]
    raise KeyError(name)


def saved(drive):
    """a league saved on the disk (matchday 1 played): the boot loads it,
    the title offers CONTINUE, the page shows it"""
    lg = [0, 1, 0, 0, 0, 0] + LG_TEAMS + [0x13, 0x21, 0x00, 0x03] + [255] * 24
    lg[0] = -sum(lg[1:]) & 255
    img = os.path.join(CACHE, 'league-saved.d64')
    open(img, 'wb').write(d64_put(D64, 'league', lg))
    v = Vice(img, CACHE, drive=drive, title=True)
    try:
        wait(v, lambda: at_title(v), 'the title')
        v.run_for(1)
        assert ram(v, L_BLOCK, 42) == lg, 'the league not loaded'
        print('modes up to', v.mem(lab['t_modes'], 1), 'CONTINUEs', v.mem(lab['alt_of'], 3))
        assert v.mem(lab['alt_of'] + 2, 1)[0] == 3, 'no CONTINUE for the league'
        v.poke(K_CH + 2, [3])
        press(v)
        wait(v, lambda: on_page(v), 'the page', 180)
        v.run_for(2)
        lines = page(v, 'continue')
        assert 'NEXT: BELGIUM - GERMANY' in lines[20], 'not the league saved'
    finally:
        v.stop()


def boot_with(lg, drive):
    """VICE on a copy of the disk with league lg saved on it, at the title"""
    lg = list(lg)
    lg[0] = -sum(lg[1:]) & 255
    img = os.path.join(CACHE, 'league-saved.d64')
    open(img, 'wb').write(d64_put(D64, 'league', lg))
    v = Vice(img, CACHE, drive=drive, title=True)
    wait(v, lambda: at_title(v), 'the title')
    v.run_for(1)
    return v


def play(v, goals, name):
    """from the page: the next match, its score as given, the page after"""
    press(v)
    wait(v, lambda: in_match(v), 'the league match', 60)
    ch = ram(v, K_CH, 7)
    print('match: teams', ch[3:5], 'two', ch[1], 'forms', ch[5:7])
    full_time(v, goals)
    press(v)
    wait(v, lambda: on_page(v), 'the page after', 180)
    v.run_for(2)
    return ch, page(v, name)


def two(drive):
    """two players: Germany the first's, Italy the second's.
    A new league: the first's match, then the second's (cyan: his team,
    one player); then the last matchday (from the disk): the two against
    each other, the league over"""
    lg = [0, 1, 1, 0, 0, 0, GER, ITA] + LG_TEAMS[2:] + [255] * 28
    v = boot_with([0] * 42, drive)
    try:
        v.poke(K_CH, [0, 1, 2, GER, ITA, 1, 2])   # LEAGUE, two players
        press(v)
        wait(v, lambda: on_page(v), 'the page', 180)
        v.run_for(2)
        page(v, 'two-new')
        ch, lines = play(v, [2, 0], 'two-1')
        assert ch[1] == 0 and ch[3] == GER and ch[5] == 1, 'the first player\'s match'
        ch, lines = play(v, [1, 1], 'two-2')
        assert ch[1] == 0 and ch[3] == ITA and ch[5] == 2, 'the second player\'s match'
        assert 'MATCHDAY 1' in lines[4]
    finally:
        v.stop()
    for m in range(24):                 # matchdays 1-6 played, all 1:0
        lg[14 + m] = 0x10
    v = boot_with(lg, drive)
    try:
        v.poke(K_CH + 2, [3])           # CONTINUE
        press(v)
        wait(v, lambda: on_page(v), 'the page', 180)
        v.run_for(2)
        page(v, 'two-last')
        ch, lines = play(v, [0, 4], 'two-over')
        assert ch[1] == 1 and ch[3:5] == [GER, ITA], 'the players\' match'
        assert 'WON BY' in lines[20], 'not over'
        assert not any('SAV' in l for l in lines), 'the league over, and it says it saves it'
        print('league', ram(v, L_BLOCK, 42))
        assert ram(v, L_BLOCK + 1, 1) == [0], 'still on'
        press(v)                        # (the title only)
        wait(v, lambda: at_title(v), 'the title', 180)
        winner(v, 'THE LEAGUE IS WON BY', 'ITALY', '', 'champion')
        t = title_text(v)               # (the players' teams again, LEAGUE -
        ch = ram(v, K_CH, 7)            # Luca: the first and second stayed)
        print('\n'.join(l for l in t if l))
        assert ch[2] == 2 and ch[3:5] == [GER, ITA], 'not the players\' teams after the league'
        text = '\n'.join(t)
        assert 'LEAGUE' in text and 'GERMANY' in text and 'ITALY' in text and 'PLAYER 2' in text \
            and 'AUSTRALIA' not in text, 'the title not the players\' league'
        print('CONTINUEs', v.mem(lab['alt_of'], 3), 'choices', ram(v, K_CH, 7))
        assert v.mem(lab['alt_of'] + 2, 1)[0] == 2, 'CONTINUE after the end'
    finally:
        v.stop()


def team_name(v, i):
    """team i's name (title.s teams: shirts, level, stars, the name's
    length and the name - each record as long as it)"""
    at = lab['teams']
    for _ in range(i):
        at += 6 + v.mem(at + 5, 1)[0]
    n = v.mem(at + 5, 1)[0]
    return bytes(v.mem(at + 6, n)).decode('ascii')


def continue_to_league(v):
    """on the title in LEAGUE, CONTINUE (the stick on MODE): the second
    line CONTINUE, the length and the players "-", out of the stick's
    reach, the ports' line both ports' (Luca, 26.11.: he set one player,
    CONTINUE went on with two); down to it, left: NEW, with its note that
    the league going on goes - the length's and the players' digits
    theirs again, the home team there with its flag's frame and name, its
    line in reach (Luca, 24.11.: the flags flickered; the home flag came
    without its frame and name)"""
    assert v.mem(K_CH + 2, 1)[0] == 3 and v.mem(lab['t_row'], 1)[0] == 2, 'not on MODE'
    t = title_text(v)
    print('CONTINUE:\n' + '\n'.join(t[5:10] + t[22:23]))
    assert t[5][24] == '-' and t[6][24] == '-', 'CONTINUE: the length or the players shown'
    assert 'HOME: PORT' in t[22], 'CONTINUE: not both ports'
    assert 'LEAGUE' in t[7] and 'CONTINUE' in t[8], 'not LEAGUE, CONTINUE'
    assert v.mem(lab['t_gv'], 1)[0] == 12, 'CONTINUE: the note shown, or the line hidden'
    press(v, UP)
    press(v, 0x08)                      # (RIGHT: on the length's, 7 minutes)
    assert v.mem(lab['t_row'], 1)[0] == 2, 'up past MODE'
    sel = ram(v, K_CH, 2)
    press(v, DOWN)                      # the second line
    assert v.mem(lab['t_row'], 1)[0] == 3, 'not down to CONTINUE'
    press(v, 0x04)                      # LEFT: NEW
    v.run_for(0.5)
    t = title_text(v)
    assert v.mem(K_CH + 2, 1)[0] == 2 and 'NEW' in t[8] and 'OLD ONE GOES' in t[8], 'not NEW'
    assert v.mem(lab['t_gv'], 1)[0] == 0, 'NEW: the note not shown'
    assert t[5][24] == '357'[sel[0]] and t[6][24] == '12'[sel[1]], 'NEW: not the digits'
    press(v, UP)
    press(v, UP)
    press(v, UP)
    assert v.mem(lab['t_row'], 1)[0] == 0, 'NEW: not up to the length'
    press(v, DOWN)
    press(v, DOWN)
    t = title_text(v)
    print('LEAGUE, NEW:\n' + '\n'.join(t[7:19]))
    v.screenshot(os.path.join(CACHE, 'league-continue-to-new.png'))
    home = team_name(v, ram(v, K_CH + 3, 1)[0])
    codes = v.mem(0xEC00, 1000)
    assert 'LEAGUE' in t[7] and 'TEAM SETTINGS' in t[9], 'not LEAGUE'
    assert 'PLAYER 1' in t[11] and home in t[12], 'the home team\'s name not there'
    assert codes[10 * 40 + 4] == 0 and codes[14 * 40 + 4] == 5, 'the home flag\'s frame not there'
    assert 'VS' not in t[14] and not t[15].strip() and not t[16].strip() and \
        not t[17].strip() and codes[14 * 40 + 28] == 32, 'the away team\'s things there'
    assert v.mem(lab['t_last'], 1)[0] == 5, 'the team\'s line out of reach'
    for _ in range(4):
        press(v, DOWN)
    assert v.mem(lab['t_row'], 1)[0] == 5, 'not down to the team'


def ask(drive):
    """a league going on, nothing saved: the title MATCH (no second line);
    LEAGUE, CONTINUE (the stick: right twice) its page with its own menu,
    back from there at the title, LEAGUE, CONTINUE, the league as it was;
    then LEAGUE, NEW - a new one at once, no question (Luca, 28.11.: one
    model - the title chooses, the page only shows)"""
    lg = [0, 1, 0, 0, 0, 0] + LG_TEAMS + [0x13, 0x21, 0x00, 0x03] + [255] * 24
    lg[0] = -sum(lg[1:]) & 255
    v = boot_with(lg, drive)
    try:
        assert ram(v, K_CH + 2, 1) == [0] and v.mem(lab['t_gv'], 1)[0] == 27, \
            'nothing saved: not MATCH, or a second line'
        assert v.mem(lab['alt_of'], 3) == [0, 1, 3], 'not the league\'s CONTINUE only'
        assert v.mem(lab['t_row'], 1)[0] == 0, 'not on the length'
        press(v, DOWN)
        press(v, DOWN)                      # MODE (the second line hidden:
        press(v, DOWN)                      # over it, to TEAM SETTINGS)
        assert v.mem(lab['t_row'], 1)[0] == 4, 'the hidden second line chosen'
        press(v, UP)
        press(v, 0x08)
        press(v, 0x08)                      # (RIGHT: training, the league)
        assert ram(v, K_CH + 2, 1) == [3], 'LEAGUE: not CONTINUE first'
        press(v)
        wait(v, lambda: on_page(v), 'the page', 180)
        v.run_for(2)
        lines = page(v, 'ask')
        assert 'NEXT: BELGIUM - GERMANY' in lines[20] and 'PLAY THE NEXT MATCH' in lines[23] and \
            'BACK TO THE TITLE' in lines[24] and \
            not any('KEEP' in l or 'ONE LEAGUE ONLY' in l for l in lines), 'CONTINUE: not the league\'s page'
        assert ram(v, L_BLOCK, 42) == lg, 'CONTINUE: the league changed'
        press(v, DOWN)
        press(v)                            # BACK TO THE TITLE
        wait(v, lambda: at_title(v), 'the title', 180)
        v.run_for(1)
        ch = ram(v, K_CH, 7)
        print('back: choices', ch, 'CONTINUEs', v.mem(lab['alt_of'], 3))
        assert ch[2] == 3 and ram(v, L_BLOCK, 42) == lg, 'not LEAGUE, CONTINUE'
        continue_to_league(v)
        press(v)                            # LEAGUE, NEW: a new one
        wait(v, lambda: on_page(v) and 'MATCHDAY 1' in screen(v)[4] and
             any('SAVED' in l for l in screen(v)), 'the new league', 180)
        v.run_for(1)
        page(v, 'ask-new')
        new = ram(v, L_BLOCK, 42)
        print('new', new)
        assert new[1] == 1 and new[14:] == [255] * 28, 'not a new league'
        lines = screen(v)
        assert 'PLAY THE NEXT MATCH' in lines[22] and 'BACK TO THE TITLE' in lines[23] and \
            'START A NEW LEAGUE' in lines[24], \
            'the new league\'s menu not its own (nothing played: a new one third)'
        # the third: another one drawn, the player's team kept (Luca, 24.11.)
        press(v, DOWN)
        press(v, DOWN)
        press(v, DOWN)                      # (no further than the third)
        press(v)
        wait(v, lambda: on_page(v) and ram(v, L_BLOCK, 42) != new and
             any('SAVED' in l for l in screen(v)), 'another new league', 180)
        v.run_for(1)
        page(v, 'ask-again')
        again = ram(v, L_BLOCK, 42)
        print('again', again)
        assert again[1] == 1 and again[14:] == [255] * 28 and again[2:7] == new[2:7], \
            'not another new league for the same player'
        assert again[7:14] != new[7:14], 'the same teams drawn'
        lines = screen(v)
        assert 'START A NEW LEAGUE' in lines[24], 'no third choice after it'
        # drawn anew again and again: the characters still from the RAM
        # (Luca, 26.11.: the 4th time $FF12 $FC - the ROM's, garbage)
        for n in range(5):
            last = ram(v, L_BLOCK, 42)
            press(v, DOWN)
            press(v, DOWN)
            press(v)                        # START A NEW LEAGUE
            wait(v, lambda: on_page(v) and ram(v, L_BLOCK, 42) != last and
                 any('SAVED' in l for l in screen(v)), 'new league %d' % n, 180)
            v.run_for(1)
            ff12 = v.mem(0xFF12, 1)[0]
            print('drawn anew %d: $FF12 $%02X' % (n, ff12))
            assert not ff12 & 4, 'the characters from the ROM after %d' % (n + 1)
        page(v, 'ask-many')
    finally:
        v.stop()


def keepsave(drive):
    """a match saved and a league's match saved (L_SAVED 5, each its own
    file - Luca, 28.11.: the one took the other's place): the title MATCH,
    CONTINUE first; LEAGUE, CONTINUE its page with RESUME THE MATCH and
    BACK TO THE TITLE only; back at the title, LEAGUE, NEW: a new league
    drops its match, the match saved stays (L_SAVED 1)"""
    lg = [0, 1, 0, 0, 0, 0] + LG_TEAMS + [0x13, 0x21, 0x00, 0x03] + [255] * 24
    v = boot_with(lg + [5], drive)
    try:
        assert ram(v, L_BLOCK + 42, 1) == [5], 'L_SAVED not loaded'
        t = title_text(v)
        print('both saved:\n' + '\n'.join(t[5:10]))
        assert v.mem(lab['alt_of'], 3) == [4, 1, 3], 'not both CONTINUEs'
        assert ram(v, K_CH + 2, 1) == [4] and 'MATCH' in t[7] and 'CONTINUE' in t[8], \
            'not MATCH, CONTINUE first'
        v.poke(K_CH + 2, [3])               # LEAGUE, CONTINUE
        press(v)
        wait(v, lambda: on_page(v), 'the page', 180)
        v.run_for(2)
        lines = page(v, 'keepsave')
        assert 'RESUME THE MATCH' in lines[23] and 'BACK TO THE TITLE' in lines[24] and \
            not any('NEXT MATCH' in l or 'NEW LEAGUE' in l for l in lines), \
            'a league\'s match saved: not RESUME THE MATCH'
        press(v, DOWN)
        press(v)                            # BACK TO THE TITLE
        wait(v, lambda: at_title(v), 'the title', 180)
        v.run_for(1)
        assert ram(v, K_CH + 2, 1) == [3] and ram(v, L_BLOCK + 42, 1) == [5], \
            'back: not LEAGUE, CONTINUE, or L_SAVED changed'
        v.poke(K_CH + 2, [2])               # LEAGUE, NEW
        press(v)
        wait(v, lambda: on_page(v) and 'MATCHDAY 1' in screen(v)[4] and
             any('SAVED' in l for l in screen(v)), 'the new league', 180)
        v.run_for(1)
        new = ram(v, L_BLOCK, 43)
        print('a new league - L_SAVED %d' % new[42])
        assert new[1] == 1 and sum(new) & 255 == 0, 'not a new league'
        assert new[42] == 1, 'the new league: L_SAVED %d' % new[42]
    finally:
        v.stop()


def look(drive):
    """the title's teams as the mode has them, by the stick: LEAGUE with
    one player no away team (nor its line to choose), with two PLAYER 1
    and PLAYER 2, a match HOME and AWAY again"""
    v = Vice(D64, CACHE, drive=drive, title=True)
    RIGHT, LEFT = 0x08, 0x04
    try:
        wait(v, lambda: at_title(v), 'the title')
        v.run_for(1)

        def name(i):
            """a team's name (title.s teams: shirts, level, stars, the name's
            length and the name - each record as long as it)"""
            at = lab['teams']
            for _ in range(i):
                at += 6 + v.mem(at + 5, 1)[0]
            n = v.mem(at + 5, 1)[0]
            return bytes(v.mem(at + 6, n)).decode('ascii')
        tm = K_CH + 3                       # t_team (the first at random:
        away = ram(v, tm + 1, 1)[0]         # title.s k_init)
        an = name(away)
        print('teams', ram(v, tm, 2), name(ram(v, tm, 1)[0]), '-', an)

        def shot(name):
            v.run_for(0.5)
            t = title_text(v)
            print(name + ':\n' + '\n'.join(t[11:19]))
            v.screenshot(os.path.join(CACHE, f'league-look-{name}.png'))
            return t
        press(v, DOWN)
        press(v, DOWN)                      # MODE
        press(v, RIGHT)
        press(v, RIGHT)                     # LEAGUE
        t = shot('one')
        assert 'LEAGUE' in t[7] and 'PLAYER 1' in t[11] and an not in t[17] \
            and 'VS' not in t[14] and 'AWAY' not in t[16], 'the away team still there'
        for _ in range(6):                  # down as far as it goes
            press(v, DOWN)
        print('t_row', v.mem(lab['t_row'], 1))
        assert v.mem(lab['t_row'], 1)[0] == 5, 'the away line to choose'
        while v.mem(tm, 1)[0] != away:
            was = v.mem(tm, 1)[0]
            press(v, RIGHT)
            now = v.mem(tm, 1)[0]
            assert now == was + 1 or now == 0 or now == away, 'a team passed over'
            assert now != was, 'stuck'
        t = shot('brazil')
        h, a = v.mem(tm, 2)
        print('teams', h, a)
        assert an in t[12] and a != h, f'not {an} at home'
        for _ in range(2):
            press(v, 0x01)                  # up to MODE
        press(v, LEFT)
        press(v, LEFT)                      # MATCH: another away team
        t = shot('brazil-match')
        assert an in t[12] and an not in t[17] and 'VS' in t[14], \
            'the away team as the home team'
        press(v, RIGHT)
        press(v, RIGHT)                     # LEAGUE again
        for _ in range(2):
            press(v, DOWN)
        for _ in range(3):
            press(v, 0x01)                  # up to PLAYERS
        press(v, RIGHT)                     # 2
        t = shot('two')
        assert 'PLAYER 1' in t[11] and 'PLAYER 2' in t[16] and name(ram(v, tm + 1, 1)[0]) in t[17] \
            and 'VS' in t[14], 'not the players'
        press(v, DOWN)
        press(v, LEFT)
        press(v, LEFT)                      # MATCH, two players: theirs still
        t = shot('match2')
        assert 'PLAYER 1' in t[11] and 'PLAYER 2' in t[16] and 'VS' in t[14], 'not the players'
        press(v, 0x01)
        press(v, LEFT)                      # one player: HOME and AWAY
        t = shot('match')
        assert 'HOME' in t[11] and 'AWAY' in t[16] and 'PLAYER' not in t[11] + t[16], \
            'not HOME and AWAY'
    finally:
        v.stop()


def reset(drive):
    """the choices as a league left them, a reset (the RAM kept), LOAD and
    RUN: the title as at the first start - 3 minutes, one player, MATCH,
    its own two teams"""
    v = Vice(D64, CACHE, drive=drive, title=True)
    try:
        wait(v, lambda: at_title(v), 'the title')
        v.run_for(1)
        kept = [2, 1, 2, CAN, CRO, 1, 2]        # 7 min, 2 players, LEAGUE
        v.cmd('bank ram')
        v.poke(K_CH, kept)
        v.cmd('bank cpu')
        assert ram(v, K_CH, 7) == kept, 'not poked'
        v.sock.sendall(b'reset 0\n')     # (no prompt after it: it runs on)
        time.sleep(3)
        v.cmd('r')
        v.cmd('keybuf load\\x22*\\x22,8\\nrun\\n')    # (VICE types what is quoted, quotes too)
        v.run_for(1)
        wait(v, lambda: at_title(v), 'the title after the reset', 240)
        v.run_for(1)
        ch = ram(v, K_CH, 7)
        print('after the reset:', ch)
        v.screenshot(os.path.join(CACHE, 'league-reset.png'))
        assert ch[:3] == [0, 0, 0], 'the choices of before the reset'
        assert ch[3:5] != [CAN, CRO], 'the teams of before the reset'
    finally:
        v.stop()


def flag_names(v, rows):
    """the names on the rows given, and both flags' cells not blank (the
    title's TCODE $EC00: FLAG_ROW 11, HOME_COL 5; the away one DROP 4
    rows lower, AWAY_COL 29 - title.s)"""
    t = title_text(v)
    home = v.mem(0xEC00 + 11 * 40 + 5, 6)
    away = v.mem(0xEC00 + 15 * 40 + 29, 6)
    print('names', [t[r].strip() for r in rows], 'flag cells', home, away)
    return all(t[r].strip() for r in rows) and any(c != 32 for c in home) \
        and any(c != 32 for c in away)


def flags(drive):
    lg = [0, 1, 0, 0, 0, 0] + LG_TEAMS + [0x10] * 24 + [255] * 4
    v = boot_with(lg, drive)
    try:
        v.poke(K_CH, [1, 0, 0, CAN, CRO, 2, 3])     # a match, saved
        press(v)
        wait(v, lambda: in_match(v), 'the match', 60)
        v.run_for(1)
        v.poke(lab['dbg_key'], [0x80])
        wait(v, lambda: paused(v), 'the pause', 30)
        v.poke(lab['dbg_key'], [0])
        v.run_for(0.5)
        press(v, DOWN)
        press(v)                                # QUIT
        v.run_for(0.5)
        press(v, DOWN)
        press(v)                                # YES
        wait(v, lambda: at_title(v), 'the title after saving', 240)
        v.run_for(1)
        assert ram(v, L_BLOCK + 42, 1) == [1], 'not saved'
        v.poke(K_CH, [0, 0, 3, GER, BRA, 0, 0])     # LEAGUE, CONTINUE
        press(v)
        wait(v, lambda: on_page(v), 'the page', 180)
        v.run_for(2)
        ch, lines = play(v, [3, 0], 'flags-over')
        assert 'WON BY' in lines[20], 'not over'
        press(v)
        wait(v, lambda: at_title(v), 'the winner\'s page', 180)
        v.run_for(1)
        v.screenshot(os.path.join(CACHE, 'league-flags.png'))
        assert flag_names(v, (12, 17)), 'the league\'s winner\'s page without its teams'
        press(v)
        v.run_for(1)
        t = title_text(v)
        print('\n'.join(l for l in t if l))
        assert ram(v, K_CH + 2, 1) == [2] and 'GERMANY' in '\n'.join(t), 'not LEAGUE after it'
        v.poke(K_CH, [1, 0, 0, CAN, CRO, 2, 3])     # a match, one saved
        press(v)
        full_time(v, [2, 1])
        press(v)
        wait(v, lambda: at_title(v), 'the winner\'s page', 180)
        v.run_for(1)
        v.screenshot(os.path.join(CACHE, 'league-flags-match.png'))
        assert flag_names(v, (12, 17)), 'the match\'s winner\'s page without its teams'
        press(v)
        v.run_for(1)
        t = title_text(v)
        print('\n'.join(l for l in t if l))
        assert ram(v, K_CH + 2, 1) == [4] and 'CROATIA' not in '\n'.join(t), \
            'not CONTINUE with no teams after it'
        print('flags: both winner\'s pages with their teams')
    finally:
        v.stop()


def main():
    drive = sys.argv[1] if len(sys.argv) > 1 else '1541'
    what = sys.argv[2] if len(sys.argv) > 2 else 'all'
    v = Vice(D64, CACHE, drive=drive, title=True)
    try:
        if what in ('back', 'all'):
            back(v)
        if what in ('league', 'all'):
            league(v)
        if what in ('quit', 'all'):
            quit_(v)
        if what in ('savegame', 'all'):
            savegame(v)
    finally:
        v.stop()
    if what in ('saved', 'all'):
        saved(drive)
    if what in ('two', 'all'):
        two(drive)
    if what in ('ask', 'all'):
        ask(drive)
    if what in ('keepsave', 'all'):
        keepsave(drive)
    if what in ('look', 'all'):
        look(drive)
    if what in ('reset', 'all'):
        reset(drive)
    if what in ('ghost', 'all'):
        ghost(drive)
    if what in ('walksave', 'all'):
        walksave(drive)
    if what in ('halfsave', 'all'):
        halfsave(drive)
    if what in ('flags', 'all'):
        flags(drive)
    print('ok')


if __name__ == '__main__':
    main()
