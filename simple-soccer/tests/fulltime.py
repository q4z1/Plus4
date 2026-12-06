#!/usr/bin/env python3
"""Half time and full time (play.s clock, spot, new_match; simple-soccer.s
place), scenes set up through the monitor in a match in VICE.

    tests/fulltime.py [case ...]

half     the 45th minute, the ball near a goal: no whistle 40 pictures
         on, the score and the minute shown (at 44 not); the ball in the
         middle: half time (Luca: 90 minutes and the end of the action) -
         the sides changed, the yellow team's kick-off; then a break as
         full time's (Luca 05.12.): all off into the tunnel (one sent off
         before too), the view in the middle, the crowd murmuring, no
         kick-off 150 pictures on; fire: all back on but the one sent off
         (o_off 1 again, the rest 0), coming out of the tunnel (enter,
         WALK_FROM on), the crowd roaring, then the kick-off waiting for
         the yellow team's centre forward (20) at the middle spot - 45
         through it all (Luca: the second half began at 46); 2 - 1 at
         the break, and no one cheering (Luca 06.12.); screenshots
         halftime-break.png, halftime-walkon.png
full     the same at 90: full time only once the ball is in the middle
         half; then one of them lying (as after a slide) is up again, the
         crowd roars, the teams stand where they are some 2 seconds
         (STAND_T: no one moves from the 10th picture to the 30th), then
         all 22 walk off into the tunnel between the benches on the
         halfway line (ft_spot, TUN_X: Luca) - one sent off before
         counted as gone too (the view stuck on the benches), the view
         going there - each gone there (o_off $81, one sent off $83), full one less, 23 to 1;
         then the view to the middle spot, up and down to the very middle
         (Luca: it stopped CAM_DZ higher), and the score 10 - 12, in two
         figures each, in the middle of it (draw_hud: HUD_MID); the crowd
         roaring loud till the last is gone (new_match: fx_hold again,
         never fx_goal's fading meanwhile), then murmuring on and on till
         fire (voice 1 never quiet 150 pictures after all are gone - Luca);
         the winners cheering (play.s pose_of @cheer);
         screenshots fulltime-stand.png, fulltime-benches.png, fulltime-tunnel.png
         (half of them gone), fulltime.png
goal     a goal at the top, a minute 100 frames: the clock stands from
         the goal till the kick-off is taken (Luca: the score and the
         minute shown while the scorer cheers, and the minute went on)
foul     a foul in the middle at 90 minutes, the computer's free kick: no
         full time while the ball is dead nor while the kick waits - it
         is taken and played out, then the whistle, the reason gone (Luca:
         full time at once, FOUL still shown)

A line each, OK or WRONG; the exit code counts the wrong ones.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from keep import Scene, BALL  # noqa: E402
from shot import labels  # noqa: E402

CACHE = os.path.expanduser('~/.cache/simple-soccer')
CAM_X = (304 - 23 - (40 * 4 - 8)) & 0xFE        # (follow: the middle spot's)
CAM_Y = 369 + 58 - 88                           # (and the middle of the rows shown)
BENCH_CAM = 304                                 # (the view past this: on the benches)


def wait_end(s, flag, minute):
    """the minute set, the ball near the top goal: no whistle; in the
    middle: the whistle - the score and the minute shown from the minute
    on, not before it (Luca: the time up, the ball in play)"""
    s.put('game_min', 0, minute - 1)
    s.put('min_t', 0, 0)
    s.put('half', 0, 1 if minute == 90 else 0)
    s.obj(BALL, 200, 120)
    s.picture()
    if s.get('hud'):
        return False, 'the score shown at %d minutes, the ball in play' % (minute - 1)
    s.put('game_min', 0, minute)
    s.put('min_t', 0, 0)
    s.put('half', 0, 1 if minute == 90 else 0)
    s.obj(BALL, 200, 120)
    for k in range(40):
        s.picture()
        if s.get(flag):
            return False, 'whistled after %d pictures, the ball at y %d' % (k, s.where(BALL)[1])
        s.obj(BALL, 200, 120)
    if not s.get('hud'):
        return False, 'the time up, the score not shown'
    s.obj(BALL, 300, 380)
    for k in range(10):
        s.picture()
        if s.get(flag):
            return True, 'none near the goal (the score shown), at once in the middle (%d pictures)' % k
    return False, 'no whistle with the ball in the middle'


WALK_FROM = 72 * 8 + 23 + 230  # (play.s: coming on, back in the tunnel)


def cheering(s):
    """from now on a picture with cheering_picture: a break at pose_of's
    @cheer as well (a player's arms up, cheering)"""
    s.v.cmd('break %04x' % s.lab['@cheer'])


def cheering_picture(s):
    """a picture on: the cheers in it (stops at @cheer)"""
    at, n = '.c:%04x' % s.lab['@cheer'], 0
    while at in s.v.cmd('x').lower():
        n += 1
    return n


def half(lab):
    s = Scene(lab)
    try:
        s.put('min_frames', 0, 100)             # (3 minutes a match: fewer frames to a
        ok, text = wait_end(s, 'half', 45)      # minute than the break has)
        if not ok:
            return ok, text
        first, sides = s.get('full'), (s.get('flip'), s.get('rs_team'))
        s.put('o_off', 14, 1)                   # (one sent off before)
        s.put('score', 0, 2)                    # (one team ahead: no one cheers
        s.put('score', 1, 1)                    # at the break - Luca 06.12.)
        cheering(s)
        gone, minutes, cheers = None, set(), 0
        for k in range(1500):
            cheers += cheering_picture(s)
            minutes.add(s.get('game_min'))
            if gone is None and s.get('full') == 1:
                gone = k
            if gone is not None and k > gone + 150:
                break
        s.v.cmd('del')                          # (picture by picture again)
        s.v.cmd('break %04x' % lab['eng_end'])
        cam = s.get('cam_x') | s.get('cam_x', 1) << 8
        cam_y = s.get('cam_y') | s.get('cam_y', 1) << 8
        at = s.get('v_lo', 1) | s.get('v_hi', 1) << 8
        murmur = s.get('v_left', 1) and lab['fx_murmur'] <= at < lab['fx_murmur'] + 8
        waiting = s.get('full') == 1 and s.get('dead_t') and not s.get('kickoff')
        s.v.screenshot(os.path.join(CACHE, 'halftime-break.png'))
        text += '; full %d at first, sides %s; all gone after %s pictures, the view at %d,%d ' \
            '(%d,%d), murmuring %s, waiting %s, cheers at 2 - 1 %d' % (
                first, sides, gone, cam, cam_y, CAM_X, CAM_Y, bool(murmur), bool(waiting), cheers)
        if not (first == 23 and sides == (1, 1) and gone is not None and abs(cam - CAM_X) <= 2
                and cam_y == CAM_Y and murmur and waiting and not cheers):
            return False, text
        s.v.poke(lab['dbg_joy'], [16])          # (fire)
        s.picture()
        s.picture()
        s.v.poke(lab['dbg_joy'], [0])
        offs = [s.get('o_off', i) for i in range(22)]
        back = [s.where(i)[0] for i in range(22)]
        text += '; fire: enter %d, full %d, o_off %s, in the tunnel from x %d' % (
            s.get('enter'), s.get('full'), [(i, o) for i, o in enumerate(offs) if o] or 'none', min(back))
        if s.get('full') or not s.get('enter') or offs != [1 if i == 14 else 0 for i in range(22)] \
                or min(back) < WALK_FROM - 24:   # (two pictures on their way)
            return False, text
        roar = 0
        for k in range(2000):
            s.picture()
            minutes.add(s.get('game_min'))
            at = s.get('v_lo', 1) | s.get('v_hi', 1) << 8
            roar += s.get('v_left', 1) > 0 and lab['fx_goal'] <= at <= lab['fx_goal_w']
            if k == 120:
                s.v.screenshot(os.path.join(CACHE, 'halftime-walkon.png'))
            if s.get('kickoff') and not s.get('dead_t') and not s.get('enter'):
                break
        else:
            return False, text + '; no kick-off'
        ball = s.where(BALL)
        taker = s.get('taker')
        text += '; the kick-off after %d pictures, the crowd loud %d, taker %d, the ball at %d,%d, ' \
            'minutes %s' % (k, roar, taker, ball[0], ball[1], sorted(minutes))
        return taker == 20 and ball == (304, 369) and minutes == {45} and roar > 100, text
    finally:
        s.stop()


def full(lab):
    s = Scene(lab)
    try:
        ok, text = wait_end(s, 'full', 90)
        if not ok:
            return ok, text
        first = s.get('full')
        s.put('score', 0, 10)
        s.put('score', 1, 12)
        s.obj(BALL, 120, 640)           # (the ball left down near a goal)
        s.put('o_slide', 5, 1)          # (one lying)
        s.put('o_off', 14, 1)           # (one sent off before: counted too -
                                        # full stuck at 2 once, Luca saw)
        up, gone, benches, quiet, fading = None, None, 0, 0, 0
        murmur = False
        tun = os.path.join(CACHE, 'fulltime-tunnel.png')
        if os.path.exists(tun):
            os.remove(tun)
        pos = lambda: [s.where(i) for i in range(22) if i not in (5, 14)]    # noqa: E731
        cheering(s)
        cheers = 0
        for k in range(1500):
            cheers += cheering_picture(s)
            if up is None and s.get('o_slide', 5) == 0:
                up = k
            if k == 10:
                p10 = pos()
            if k == 30:
                moved = [i for i, (a, b) in enumerate(zip(p10, pos())) if a != b]
                s.v.screenshot(os.path.join(CACHE, 'fulltime-stand.png'))
            if gone is not None and k > gone and not s.get('v_left', 1):
                quiet += 1
            at = s.get('v_lo', 1) | s.get('v_hi', 1) << 8     # (voice 1's next step)
            if gone is None and (not s.get('v_left', 1) or at > lab['fx_fade']):
                fading += 1                 # (the roar dying, the teams still on)
            if gone is not None and at == lab['fx_murmur'] + 4:
                murmur = True
            cam = s.get('cam_x') | s.get('cam_x', 1) << 8
            if s.get('full') > 1 and cam > BENCH_CAM:
                benches += 1
                if benches == 1:
                    s.v.screenshot(os.path.join(CACHE, 'fulltime-benches.png'))
            if s.get('full') == 12 and not os.path.exists(tun):
                s.v.screenshot(tun)
            if gone is None and s.get('full') == 1:
                gone = k
            if gone is not None and k > gone + 150:
                break
        left = [i for i in range(22) if not s.get('o_off', i) & 0x80]
        cam = s.get('cam_x') | s.get('cam_x', 1) << 8
        cam_y = s.get('cam_y') | s.get('cam_y', 1) << 8
        s.v.screenshot(os.path.join(CACHE, 'fulltime.png'))
        ok = up is not None and first == 23 and gone is not None and not left and benches > 0 \
            and abs(cam - CAM_X) <= 2 and cam_y == CAM_Y and not moved and not quiet \
            and not fading and murmur and cheers
        return ok, '%s; full %d at first; up after %s pictures; standing from the 10th picture to ' \
            'the 30th (moved: %s); all gone after %s (still on: %s); the view on the benches %d ' \
            'pictures, at last at x %d (the middle spot\'s %d), y %d (%d); the roar dying %d ' \
            'pictures while they were on; the crowd quiet %d pictures after, murmuring %s; ' \
            'cheers at 10 - 12 %d' % (
                text, first, up, moved or 'none', gone, left or 'none', benches,
                cam, CAM_X, cam_y, CAM_Y, fading, quiet, murmur, cheers)
    finally:
        s.stop()


def foul(lab):
    s = Scene(lab)
    try:
        s.put('game_min', 0, 90)
        s.put('min_t', 0, 0)
        s.put('half', 0, 1)
        s.obj(BALL, 300, 380)
        s.put('rs_kind', 0, 5)          # (R_FREE, the yellow team's)
        s.put('rs_team', 0, 1)
        s.v.poke(lab['rs_x'], [300 & 255, 300 >> 8])
        s.v.poke(lab['rs_y'], [380 & 255, 380 >> 8])
        s.put('why', 0, 1)              # (WHY_FOUL)
        s.put('dead_t', 0, 40)
        taken = None
        for k in range(600):
            s.picture()
            if taken is None and k > 2 and not s.get('dead_t') and not s.get('kickoff'):
                taken = k
            if s.get('full'):
                ok = taken is not None and not s.get('why')
                return ok, 'full time after %d pictures, the free kick taken after %s, the reason ' \
                    'shown %d' % (k, taken, s.get('why'))
        return False, 'no full time in 600 pictures (the kick taken after %s)' % taken
    finally:
        s.stop()


def goal(lab):
    s = Scene(lab)
    try:
        s.put('min_frames', 0, 100)
        s.put('game_min', 0, 20)
        s.put('min_t', 0, 0)
        s.obj(11, 120, 300)             # (the keeper out of the way)
        s.obj(BALL, 304, 90, ty=90 - 32 * 100, speed=1536)
        s.put('last_team', 0, 0)
        s.put('last_pl', 0, 9)
        for k in range(30):
            s.picture()
            if s.get('goal'):
                break
        else:
            return False, 'no goal'
        at = (s.get('game_min'), s.get('min_t'))
        for k in range(300):
            s.picture()
            if s.get('kickoff'):
                now = (s.get('game_min'), s.get('min_t'))
                return now == at, 'minute %d + %d frames at the goal, %d + %d at the kick-off (%d pictures)' % (
                    at + now + (k,))
        return False, 'no kick-off'
    finally:
        s.stop()


CASES = {'half': half, 'full': full, 'goal': goal, 'foul': foul}


def main():
    lab = labels()
    names = sys.argv[1:] or list(CASES)
    wrong = 0
    for name in names:
        ok, text = CASES[name](lab)
        print('%-8s %s %s' % (name, text, 'OK' if ok else 'WRONG'))
        wrong += not ok
    sys.exit(wrong)


if __name__ == '__main__':
    main()
