; simple-soccer.s - Simple Soccer for the Commodore Plus/4, after Sensible Soccer
; (Sensible Software, Amiga), looking like Arlasoft Soccer on the C64.
;
; For now: both teams lined up, the ball on the centre spot; the joystick
; (or the cursor keys and the space bar) runs the cyan player nearest the
; ball, who dribbles it and passes it with fire. The match itself is
; play.s; this file has the loop, the view and the drawing. All of it is
; assembly, as Paradroid and trainschedule.

        .include "game.inc"
        .include "data.inc"
        .include "bootmus.inc"  ; (the boot's music: build.sh)

        .import eng_init, eng_begin, eng_end, fig_draw, joy_read
        .import cam_x, cam_y, frames, fig_x, fig_y, fig_img, fig_col
        .import play_init, play_frame, play_picture, pose_of, score, game_min, hud, lift
        .importzp ctrl, ctrl_b, pic_n
        .import __MATCHZP_RUN__, __MATCHZP_SIZE__
        .import o_off, card_pl, card_c, fine_on, sp_way_of, sin4, why, jumps, HEAD_T
        .import cam_way, full, enter, TUN_IN, two
        .export team_col, team_flk, start, played
        .import pause_chk, pause, resume, squares, border
        .import title
        .import o_xl, o_xh, o_yl, o_yh, o_zl, o_dir, o_step
        .import __BSS_RUN__, __BSS_SIZE__, __LOWV_START__, __LOWV_SIZE__
        .import __PAUSEUI_LOAD__, __PAUSEUI_RUN__, __PAUSEUI_SIZE__
.assert __PAUSEUI_SIZE__ <= $100, lderror, "pause.s: PAUSEUI over a page (main copies one)"

MAX_X       = (MAP_W - SCR_W) * 8 + 7
MAX_Y       = (MAP_H - VIS_H) * 8 + 7

PLAYERS     = 22                ; 0-10 cyan, the joystick's; 11-21 yellow
BALL        = PLAYERS           ; the figures' last
FIGS        = PLAYERS + 1

; the pitch onto the ground: x - 23, y + 58 (the touchlines at 49 and 558
; onto the ground's at 26 and 535, the goal lines at 49 and 689 onto its
; rows 107 and 747 - the ground as the C64 shows it, the grass rows
; repeated: seg*_*)
GROUND_X    = 23
GROUND_Y    = 58

; where a figure's feet are in its sprite; the ball's middle in its
; sprite, and its shadow's
FOOT_X      = 6
FOOT_Y      = 14
BALL_X      = 7
BALL_Y      = 11
SHADOW_Y    = 12
CARD_X      = 6                 ; a card this far right of the feet
CARD2_X     = 5                 ; a second yellow's yellow this far left
AIM_D       = 16                ; (draw_aim: the nearer dot ~16 pixels off)
DOT_X       = 2                 ; the aim's dot's middle in its picture
DOT_Y       = 2

MAX_STEPS   = 4                 ; frames of play caught up in a turn at most

        .zeropage
tmp:    .res 1                  ; (scratch, the drawing's: on the zero page)
tmp2:   .res 1
vw_l:   .res 2                  ; the view's point, x and y (place: set
vw_h:   .res 2                  ; before it is read - not cleared)

; The start, where the program's BASIC line SYSes to - and where cup.s
; starts it again after a match: the ROM out, the variables cleared; no
; C, no cc65 start-up.
        .segment "STARTUP"
start:  sei
        cld
        ldx #$FF
        txs
        sta TED_RAM
        lda K_STORED            ; the boot's way back to the disk where the
        cmp #K_MAGIC_0          ; game leaves it (resident.s), the first
        bne :++                 ; time (before the variables over its copy
        lsr K_STORED            ; are cleared)
        inx
:       lda RES_STORE,x
        sta RES,x
        lda RES_STORE + $100,x
        sta RES + $100,x
        inx
        bne :-
:       lda K_MAGIC             ; (no boot - a test: port 1 the home
        cmp #K_MAGIC_0          ; team's, K_HOME as the boot sets it)
        beq :+
        lda #0
        sta K_HOME
:       lda $FFFE               ; the boot's music playing (boot.s)? On,
        cmp #<BM_SYNTH          ; into the title (music.s: mus_start)
        bne :+
        lda $FFFF
        cmp #>BM_SYNTH
        bne :+
        cli
:       jsr border              ; (in the border: no page half gone)
        lda TED_SCROLLY         ; the screen blank till the title's is
        and #$EF                ; made: LOWV is the boot's screen codes
        sta TED_SCROLLY         ; ($0C00-$0FFF), 0 an "@" each
        lda #0                  ; the variables cleared: BSS's four pages
        tax                     ; whole (pause.s saves them so), and
:       sta __BSS_RUN__,x       ; those down low (LOWV: 256 to 511 bytes,
        sta __BSS_RUN__ + $100,x    ; up to the test's word at $0FF8)
        sta __BSS_RUN__ + $200,x
        sta __BSS_RUN__ + $300,x
        sta __LOWV_START__,x
        cpx #<(__LOWV_SIZE__ - $100)
        bcs :+
        sta __LOWV_START__ + $100,x
:       inx
        bne :--
        jmp main
.assert <__BSS_RUN__ = 0 && __BSS_SIZE__ <= $400, error, "BSS: four pages from a page's start"

        .segment "HIBSS2"       ; (not cleared: simple-soccer.cfg)
; the figures on the ground, worked out each turn: where their feet are
s_xl:   .res FIGS
s_xh:   .res FIGS
s_yl:   .res FIGS
s_yh:   .res FIGS
tick:   .res 1                  ; turns of the loop
played: .res 1                  ; frames played up to
aim_r:  .res 1                  ; (draw_aim's: how far, the dot's offset)
aim_t:  .res 2
order:  .res FIGS               ; the figures from the top down
cg_xl:  .res 1                  ; (sort's: the view's corner as the players'
cg_xh:  .res 1                  ; places go)
cg_yl:  .res 1
cg_yh:  .res 1
vis_n:  .res 1                  ; the players in the view (order's)
hud_n:  .res 1                  ; draw_hud's place
s_i:    .res 1                  ; sort's
s_j:    .res 1
s_key:  .res PLAYERS            ; (order's)

        .segment "HIBSS3"       ; (each picture's own: not saved)
s_off:  .res FIGS               ; 1: not in this picture (seen)
p_key:  .res PLAYERS            ; (sort's: each player's key, $FF listed)

        .bss
why_i:  .res 1                  ; (draw_why's next letter)
cam_o:  .res 2                  ; the view's lean, x and y (follow)
keep_col: .res 1                ; the keepers' shirts (keep_kit)
team_col:   .res 2              ; each team's shirts, multicolour (title.s)
team_flk:   .res 2              ; and the colour its joystick's player
                                ; flickers to: white, black on a light shirt

        .rodata
; the image for each step of the run: standing, a foot forward, standing,
; the other foot
step_img: .byte 0, 1, 0, 2

        .code

main:
        jsr title               ; (the title first: the length of the match)
        ldx #<__PAUSEUI_SIZE__  ; the pause's page from the title's place
:       lda __PAUSEUI_LOAD__ - 1,x  ; (pause.s)
        sta __PAUSEUI_RUN__ - 1,x
        dex
        bne :-
        lda #0                  ; the match's zero page cleared, the title's
        ldx #<(__MATCHZP_SIZE__ - 1)    ; synth's till now (play.s)
:       sta <__MATCHZP_RUN__,x
        dex
        bpl :-
        jsr resume              ; (pause.s: a match saved, taken up: C set)
        php
        jsr squares             ; (their places may have held the save)
        jsr eng_init
        plp
        cli                     ; (plp gave I back as before eng_init: set
                                ; on a league's match, the title straight
                                ; to chosen - play_init ran with it, the
                                ; interrupt of line 205 came at 304, which
                                ; it took for the cut's: no frame's end
                                ; till 511, Luca's "screen goes crazy")
        bcc @new
        jsr pause               ; (a saved match taken up: its pause page
        bcs @on                 ; first, fire to go on - Luca; C set: it
                                ; ends with eng_init's, whose lsr of 1 sets
                                ; it - a byte for the cli, the code after
                                ; where it was: else five branches' places
                                ; over a page, 69 cycles a turn)
@new:   jsr play_init
        ldx #0                  ; an order to sort from (none in it yet)
        stx vis_n
:       txa
        sta order,x
        inx
        cpx #FIGS
        bne :-
@on:    jsr keep_kit            ; (the keepers' shirts, from the teams')
        lda #<HEAD_T            ; (a saved match's headers' jumps run
        sta jumps               ; down: play.s jumps is not saved)
        lda frames
        sta played
loop:
        jsr joy_read
        jsr pause_chk           ; (pause.s: fire held, P, RUN/STOP)
        inc tick
        ; the match a frame for each frame shown since the last turn, then
        ; what goes once a picture for those frames
        lda frames
        sec
        sbc played
        beq draw_it
        cmp #MAX_STEPS + 1
        bcc :+
        lda #MAX_STEPS
:       sta tmp
        sta pic_n
loop_n:                         ; (tests: the frames this turn set here)
        lda frames
        sta played
:       jsr play_frame
        dec tmp
        bne :-
        jsr play_picture
draw_it: jsr place
        jsr follow
        jsr eng_begin
        jsr sort
        jsr draw
        jsr draw_hud
        jsr draw_why
        jsr draw_card
        jsr draw_aim
        jsr eng_end             ; (waits while a picture is still waiting)
        jmp loop

; place: the ball's feet on the ground (follow's, seen's, draw_ball's;
; the players' are worked out from their places where they are needed)
place:
        ldx #BALL
        ldy card_pl             ; (one walking off for a red card: on him,
        bmi :+                  ; the ball dead meanwhile - Luca: he wanted
        lda o_off,y             ; to see him go)
        cmp #2
        bne :+
        tya
        tax
:       lda o_xl,x
        sec
        sbc #GROUND_X
        sta s_xl,x
        lda o_xh,x
        sbc #0
        sta s_xh,x
        lda o_yl,x
        clc
        adc #GROUND_Y
        sta s_yl,x
        lda o_yh,x
        adc #0
        sta s_yh,x
        lda full                ; the view's point (follow): the ball's -
        bne @full               ; after full time, PAN_S a picture on to
        ldy enter               ; the benches where they all go, then the
        beq @ball               ; middle spot (Luca: not the ball left
        iny                     ; alone). Coming on (walk_on: enter counts
        beq @mid                ; the pictures, up to 255) the middle spot
        sty enter               ; a second, the ball there, then the
        cpy #ENTER_MID          ; tunnel they come out of, from ENTER_BACK
        bcc @ball               ; back to the middle, as the last of them
        cpy #ENTER_BACK         ; get to their places (Luca)
        bcc @bench
        bcs @mid
@ball:  lda s_xl,x
        sta vw_l
        lda s_xh,x
        sta vw_h
        lda s_yl,x
        sta vw_l + 1
        lda s_yh,x
        sta vw_h + 1
        rts
@full:  ldy full                ; (anyone still on: the benches)
        cpy #2
        bcs @bench
@mid:   lda #0
        .byte $2C               ; (bit: over the lda)
@bench: lda #2
@pan:   sta tmp2                ; (the target: vw_tl's first or second;
        ldx #1                  ; y, then x)
@ax:    txa
        ora tmp2
        tay
        lda vw_tl,y
        sec
        sbc vw_l,x
        sta tmp
        lda vw_th,y
        sbc vw_h,x
        bmi @neg
        bne @up
        lda tmp
        cmp #PAN_S
        bcc @set
@up:    lda vw_l,x              ; (carry set)
        adc #PAN_S - 1
        sta vw_l,x
        bcc @nx
        inc vw_h,x
        bcs @nx
@neg:   cmp #$FF
        bne @dn
        lda tmp
        cmp #<-PAN_S
        bcs @set
@dn:    lda vw_l,x              ; (carry clear)
        sbc #PAN_S - 1
        sta vw_l,x
        bcs @nx
        dec vw_h,x
        bcc @nx
@set:   lda vw_tl,y
        sta vw_l,x
        lda vw_th,y
        sta vw_h,x
@nx:    dex
        bpl @ax
        rts
PAN_S       = 6
ENTER_MID   = 18                ; (pictures: 17 a second)
ENTER_BACK  = 84                ; (as the last of them leaves the tunnel's
                                ; row and the view: back in the middle a
                                ; little before all stand - Luca: at 104
                                ; it came late, the benches long empty)
BENCH_X     = 520               ; (the view on the benches: play.s TUN_X)
vw_tl:  .byte <(304 - GROUND_X), <(369 + GROUND_Y)
        .byte <(BENCH_X - GROUND_X), <(369 + GROUND_Y)
vw_th:  .byte >(304 - GROUND_X), >(369 + GROUND_Y)
        .byte >(BENCH_X - GROUND_X), >(369 + GROUND_Y)

; follow: the view on the ball, as far as the ground goes - across on it,
; up and down within CAM_DZ of it
CAM_DZ      = 16
LEAN_S      = 4                 ; (the lean's step a picture)
follow:
        jsr cam_way             ; the view's lean (cam_o: x, y): towards
        ldx #0                  ; lean_x, lean_y the way cam_way says,
        ldy #0                  ; LEAN_S a picture - else back to none
        cmp #8
        bcs :+
        tay
        ldx lean_x,y
        lda lean_y,y
        tay
:       txa
        ldx #0
        jsr follow_ease
        tya
        ldx #1
        jsr follow_ease
        lda vw_l                ; (the view's point: the ball's, place)
        sec
        sbc #<(SCR_W * 4 - 8)   ; (the middle of the 38 columns shown)
        sta cam_x
        lda vw_h
        sbc #>(SCR_W * 4 - 8)
        sta cam_x + 1
        ldy #0                  ; (and the lean)
        lda cam_o
        bpl :+
        dey
:       clc
        adc cam_x
        sta cam_x
        tya
        adc cam_x + 1
        sta cam_x + 1
        bpl :+
        lda #0
        sta cam_x
        sta cam_x + 1
:       lda cam_x
        cmp #<MAX_X
        lda cam_x + 1
        sbc #>MAX_X
        bcc :+
        lda #<MAX_X
        sta cam_x
        lda #>MAX_X
        sta cam_x + 1
:       lda cam_x               ; (across in steps of two, a multicolour
        and #$FE                ; pixel: fig_draw puts the figures on even
        sta cam_x               ; pixels of the ground - at odd ones the
                                ; score and the minute shook, said Luca)
        lda vw_l + 1            ; up and down only as far as the ball is
        sec                     ; more than CAM_DZ off the middle of the
        sbc #<(88 + CAM_DZ)     ; 22 rows shown (engine.s CUT_LINE): each
        sta tmp                 ; row it goes costs a coarse scroll, and the
        lda vw_h + 1            ; ball dribbled to and fro made one in
        sbc #0                  ; many pictures (tmp: the lowest the view
        sta tmp2                ; may be, the ball CAM_DZ below the middle)
        ldy #0                  ; (and the lean)
        lda cam_o + 1
        bpl :+
        dey
:       clc
        adc tmp
        sta tmp
        tya
        adc tmp2
        sta tmp2
        lda cam_y
        cmp tmp
        lda cam_y + 1
        sbc tmp2
        bvc :+
        eor #$80
:       bpl :+                  ; (higher than that: down to it)
        lda tmp
        sta cam_y
        lda tmp2
        sta cam_y + 1
:       lda tmp                 ; (the highest: the ball CAM_DZ above)
        clc
        adc #2 * CAM_DZ
        sta tmp
        lda tmp2
        adc #0
        sta tmp2
        lda tmp
        cmp cam_y
        lda tmp2
        sbc cam_y + 1
        bvc :+
        eor #$80
:       bpl :+
        lda tmp
        sta cam_y
        lda tmp2
        sta cam_y + 1
:       lda full                ; after full time on to the very middle,
        beq @mid                ; PAN_S a picture (Luca: it stopped CAM_DZ
        lda tmp                 ; higher; tmp: its highest, CAM_DZ over -
        sec                     ; the step a byte, signed: within CAM_DZ
        sbc #CAM_DZ             ; and a pan's step of it)
        sec
        sbc cam_y
        bmi @neg
        cmp #PAN_S
        bcc @to
        lda #PAN_S
        bne @to
@neg:   cmp #<-PAN_S
        bcs @to
        lda #<-PAN_S
@to:    ldy #0
        ora #0
        bpl :+
        dey
:       clc
        adc cam_y
        sta cam_y
        tya
        adc cam_y + 1
        sta cam_y + 1
@mid:   lda cam_y + 1
        bpl :+
        lda #0
        sta cam_y
        sta cam_y + 1
:       lda cam_y
        cmp #<MAX_Y
        lda cam_y + 1
        sbc #>MAX_Y
        bcc :+
        lda #<MAX_Y
        sta cam_y
        lda #>MAX_Y
        sta cam_y + 1
:       rts

; sort: order, the players in the view by where their feet are, from the
; top down - picked first (as seen has it, from their places: most of
; them are out of it), then sorted by insertion; s_off for all
; (1: not in this picture), the ball's by seen
sort:
        lda cam_x               ; the view's corner as the players' places
        clc                     ; go: cam_x + GROUND_X, cam_y - GROUND_Y
        adc #GROUND_X
        sta cg_xl
        lda cam_x + 1
        adc #0
        sta cg_xh
        lda cam_y
        sec
        sbc #GROUND_Y
        sta cg_yl
        lda cam_y + 1
        sbc #0
        sta cg_yh
        ldy #0                  ; (the players in the view)
        ldx #PLAYERS - 1
@pick:  lda #1                  ; (out of it till found in it)
        sta s_off,x
        lda o_off,x             ; (one sent off: never - 2, walking
        lsr a                   ; off, still)
        bcs @no
        lda o_yl,x              ; down: from 8 above to 14 below (first:
        sec                     ; fewer are in the view's height than in
        sbc cg_yl               ; its width)
        sta tmp2
        lda o_yh,x
        sbc cg_yh
        beq @down
        cmp #$FF
        bne @no
        lda tmp2
        cmp #<(-8)
        bcc @no
        bcs @x
@down:  lda tmp2
        cmp #VIS_H * 8 + 14
        bcs @no
@x:     lda o_xl,x              ; (past the tunnel's mouth: in it, not
        cmp #<TUN_IN            ; drawn on the benches - coming on, walk_on)
        lda o_xh,x
        sbc #>TUN_IN
        bcs @no
        lda o_xl,x              ; across: from 18 left of it to 10 right
        sec
        sbc cg_xl
        sta tmp
        lda o_xh,x
        sbc cg_xh
        beq @vis
        cmp #1
        beq @right
        cmp #$FF
        bne @no
        lda tmp
        cmp #<(-18)
        bcc @no
        bcs @vis
@right: lda tmp
        cmp #<(SCR_W * 8 + 10)
        bcs @no
@vis:   lda #0
        sta s_off,x
        lda tmp2                ; its key: how far down, -8..197, plus 8
        clc
        adc #8
        sta p_key,x
        iny
@no:    dex
        bpl @pick
        sty s_j
        ldx #BALL               ; the ball's, as seen has it
        jsr seen
        lda #0
        rol a
        sta s_off,x
        ; the list: the last picture's order first, those of it still in
        ; the view (they hardly move: mostly in order already), then any
        ; new to it - their keys $FF in p_key once listed
        lda #0
        sta s_i
        tay
@old:   ldx s_i
        cpx vis_n
        beq @new
        inc s_i
        lda order,x
        tax
        lda s_off,x
        bne @old                ; (out of the view now)
        txa
        sta order,y
        lda p_key,x
        sta s_key,y
        lda #$FF
        sta p_key,x
        iny
        bne @old
@new:   cpy s_j                 ; (all of them listed: none new)
        beq @sort
        ldx #PLAYERS - 1
@add:   lda s_off,x
        bne :+
        lda p_key,x
        cmp #$FF
        beq :+
        sta s_key,y
        txa
        sta order,y
        iny
:       dex
        bpl @add
@sort:  sty vis_n
        cpy #2                  ; (none or one: sorted)
        bcs :+
        rts
        ; by the key, the same key the higher number first: one order
        ; whatever the list's (as the players' numbers went in before)
:       ldx #1
@next:  lda s_key,x             ; (mostly in place: next)
        cmp s_key - 1,x
        bcc @move               ; (lower: up)
        bne @in
        lda order,x             ; (the same: up past a lower number)
        cmp order - 1,x
        bcc @in
        lda s_key,x
@move:  stx s_i
        sta tmp                 ; it, the gap X
        lda order,x
        sta s_j
@back:  lda s_key - 1,x         ; the one above the gap: after it, it
        sta s_key,x             ; moves down into the gap
        lda order - 1,x
        sta order,x
        dex
        beq @put
        lda s_key - 1,x
        cmp tmp
        bcc @put
        bne @back
        lda order - 1,x
        cmp s_j
        bcc @back
@put:   lda tmp
        sta s_key,x
        lda s_j
        sta order,x
        ldx s_i
@in:    inx
        cpx vis_n
        bne @next
        rts

; draw: every figure, from the top down - the lower in front; the ball
; last
draw:
        lda #0
        sta tmp
@next:  ldx tmp                 ; (the players in the view: sort's)
        cpx vis_n
        bne :+
        jmp @end
:       lda order,x
        tax
        lda o_xl,x              ; (its feet on the ground less FOOT_X,
        sec                     ; FOOT_Y: from its place)
        sbc #GROUND_X + FOOT_X
        sta fig_x
        lda o_xh,x
        sbc #0
        sta fig_x + 1
        lda o_yl,x
        clc
        adc #GROUND_Y - FOOT_Y
        sta fig_y
        lda o_yh,x
        adc #0
        sta fig_y + 1
        jsr pose_of             ; (lying, diving, holding the ball)
        cmp #$FF
        bne @img
        lda o_step,x
        and #3
        tay
        lda o_dir,x
        sta tmp2
        asl a
        adc tmp2                ; direction * 3
        adc step_img,y
@img:   sta fig_img
        ldy o_zl,x              ; (a header's jump: his own picture,
        bne @up                 ; pose_of's, shadow and all; a throw-in:
        cmp #IMG_HOLD           ; three lines higher, the hands over the
        bcc :+                  ; head; the arms up as well - a keeper's,
                                ; one cheering)
@up:    lda fig_y
        sec
        sbc #3
        sta fig_y
        bcs :+
        dec fig_y + 1
:       ldy #0                  ; the team's shirts (the title's choice)
        cpx #11
        bcc :+
        iny
        cpx #11                 ; (the keepers: keep_col)
        beq @kp
:       lda team_col,y
        cpx #0
        bne @fc
@kp:    lda keep_col
@fc:    pha                     ; a joystick's player: his shirt white
        cpx ctrl                ; two pictures in four, flickering as the
        beq @fl                 ; C64 shows him (white 4 frames in 8; two
        cpx ctrl_b              ; pictures are 6) - the yellow team's only
        bne @no                 ; with two players: alone, ctrl_b is the
        lda two                 ; computer's (its taker, its runner), and
        beq @no                 ; he flickered too (Luca: "a color clash")
@fl:    lda tick
        lsr a
        lsr a
        bcc @no
        pla
        lda team_flk,y          ; (or black, his shirt light itself)
        pha
@no:    pla
        sta fig_col
        jsr fig_draw
        inc tmp
        jmp @next
@end:   ldx #BALL               ; the ball in front of all: its cells white
        lda s_off,x             ; (engine.s)
        bne :+
        jmp draw_ball
:       rts

; draw_ball: its shadow when it is up, and the ball as high above where
; it is as it is - the shadow as the C64 casts it, h / 2 to the right and
; h / 4 down. Never into the boards' row (TOP_Y), nor into the stands'
; coloured rows at the bottom (BOT_Y: from the row shown 99 on, its 15
; lines - the shadow's - above them): restore puts white back where a
; figure was, the boards and the crowd are coloured.
TOP_Y       = 9 * 8
BOT_Y       = 99 * 8 - 15
draw_ball:
        ldx #BALL
        lda #COL_LINE
        sta fig_col
        lda o_zl,x
        beq @ball
        lsr a
        sta tmp2
        lda s_xl,x
        clc
        adc tmp2
        sta fig_x
        lda s_xh,x
        adc #0
        sta fig_x + 1
        lsr tmp2
        lda s_yl,x
        clc
        adc tmp2
        sta fig_y
        lda s_yh,x
        adc #0
        sta fig_y + 1
        lda fig_y               ; (its picture's top a line higher)
        sec
        sbc #SHADOW_Y - BALL_Y
        sta fig_y
        bcs :+
        dec fig_y + 1
:       lda #IMG_SHADOW
        sta fig_img
        jsr ball_at
        ldx #BALL
@ball:  lda s_xl,x
        sta fig_x
        lda s_xh,x
        sta fig_x + 1
        lda o_zl,x
        clc
        adc lift                ; (a throw-in's: over the taker's head)
        sta tmp2
        lda s_yl,x
        sec
        sbc tmp2
        sta fig_y
        lda s_yh,x
        sbc #0
        sta fig_y + 1
        lda o_step,x
        and #3
        clc
        adc #IMG_BALL
        sta fig_img
        ; (on to ball_at)

; ball_at: the ball's picture fig_img for the place fig_x, fig_y on the
; ground: its top left, kept below the boards and above the stands
ball_at:
        lda fig_x
        sec
        sbc #BALL_X
        sta fig_x
        bcs :+
        dec fig_x + 1
:       lda fig_y
        sec
        sbc #BALL_Y
        sta fig_y
        bcs :+
        dec fig_y + 1
:       lda fig_y + 1
        bmi @top
        bne @draw
        lda fig_y
        cmp #TOP_Y
        bcs @draw
@top:   lda #TOP_Y
        sta fig_y
        lda #0
        sta fig_y + 1
@draw:  lda #<BOT_Y
        cmp fig_y
        lda #>BOT_Y
        sbc fig_y + 1
        bcs :+
        lda #<BOT_Y
        sta fig_y
        lda #>BOT_Y
        sta fig_y + 1
:       jmp fig_draw

; follow_ease: the view's lean cam_o,x a step (LEAN_S at most) towards A
follow_ease:
        sec
        sbc cam_o,x
        beq @done
        bmi @neg
        cmp #LEAN_S
        bcc @add
        lda #LEAN_S
        bne @add
@neg:   cmp #<-LEAN_S
        bcs @add
        lda #<-LEAN_S
@add:   clc
        adc cam_o,x
        sta cam_o,x
@done:  rts
lean_x:     .byte 0, 28, 40, 28, 0, <-28, <-40, <-28
lean_y:     .byte <-40, <-28, 0, 28, 40, 28, 0, <-28

; draw_hud: while the ball is dead or a set piece waits, the score and
; the minute at the top left of the view - at its right while a
; whistle's reason is shown (draw_why) - drawn as figures, at a place on
; the ground that moves with the view, so they keep still on the screen
; (Luca: the score at every stop)
HUD_X       = 20                ; (from the view's left, top - or bottom,
HUD_Y       = 10                ; the stands at the top of the view: no
HUD_LOW     = 154               ; figure goes over them, see engine.s tint;
                                ; above the cut, engine.s CUT_LINE)
HUD_HIGH    = 80                ; (the view higher than this: at the bottom)
HUD_R       = 19                ; (beside a reason: from this place on -
                                ; its last figure left of the benches'
                                ; roof, view at MAX_X: 25 took its
                                ; colours, Luca saw)
HUD_MID     = 12                ; (full time, everyone gone: in the middle -
HUD_MID_Y   = 80                ; Luca)
draw_hud:
        lda hud
        bne :+
        rts
:       lda #COL_LINE
        sta fig_col
        ldy #0
        lda why
        beq :+
        ldy #HUD_R
:       lda full                ; (full time, everyone gone: in the
        cmp #1                  ; middle)
        bne :+
        ldy #HUD_MID
:       sty hud_n
        lda score               ; cyan - yellow
        jsr hud_num
        lda #10                 ; (the dash)
        jsr hud_digit
        lda score + 1
        jsr hud_num
        inc hud_n               ; (a gap)
        lda game_min            ; the minute
; hud_two: A (0-99) in two figures; hud_num: in one under 10 (Luca: the
; score went nuts at 10 - its 10 was the dash)
hud_two:
        sec
        .byte $24               ; (bit zp: the clc passed over)
hud_num:
        clc
        php
        ldx #0
:       cmp #10
        bcc :+
        sbc #10
        inx
        bne :-
:       plp
        pha
        txa
        bcs :+                  ; (two figures: the tens even if none)
        beq :++
:       jsr hud_digit
:       pla
        jmp hud_digit

; draw_why: while a whistle's set piece waits, its reason (play.s why)
; in letters at the HUD's place
draw_why:
        ldx why
        beq @none
        lda #COL_LINE
        sta fig_col
        lda #0
        sta hud_n
        lda why_at - 1,x
        sta why_i
@next:  ldx why_i
        inc why_i
        lda why_w,x
        bmi @none               ; ($FF: the end)
        bne :+
        inc hud_n               ; (0: a gap)
        bne @next
:       clc
        adc #IMG_DIGIT - 1
        jsr hud_img
        jmp @next
@none:  rts

; the reasons' letters - images from IMG_DIGIT, one more (0 a gap, $FF
; the end): the digits 0 and 5 for O and S, then IMG_LETTER's
W_O = 1
W_S = 6
W_D = IMG_LETTER - IMG_DIGIT + 1
W_F = W_D + 1
W_I = W_D + 2
W_E = W_D + 3
W_U = W_D + 4
W_L = W_D + 5
W_B = W_D + 6
W_T = W_D + 7
W_C = W_D + 8
W_H = W_D + 9
why_w:
why_fl: .byte W_F, W_O, W_U, W_L, $FF
why_of: .byte W_O, W_F, W_F, W_S, W_I, W_D, W_E, $FF
why_tw: .byte W_D, W_O, W_U, W_B, W_L, W_E, 0, W_T, W_O, W_U, W_C, W_H, $FF
why_at: .byte why_fl - why_w, why_of - why_w, why_tw - why_w

        .segment "CODE"

; keep_kit: the keepers' shirts, as a match starts (a saved one too):
; unlike both teams' (team_col) - the first of grey, purple, a dark yellow
; that is another hue than each or two shades apart; else black. Luca
; wanted keepers in their own colours.
keep_kit:
        ldy #0
@try:   lda keep_try,y
        ldx #0
        jsr unlike
        bcc @next
        inx
        jsr unlike
        bcs @set
@next:  iny
        cpy #3
        bne @try
        lda keep_try,y          ; (black)
@set:   sta keep_col
        rts
keep_try:   .byte $49, $4C, $2F, $08    ; (multicolour, as team_col)

; unlike: carry set if shirt A (luminance, hue 0-7, multicolour) is
; unlike team X's - another hue, or two shades apart. Keeps A, X, Y.
unlike:
        sta tmp
        eor team_col,x
        and #$07
        bne @yes
        lda tmp                 ; (the same hue, both multicolour: the
        sec                     ; shades' way apart, times 16)
        sbc team_col,x
        bcs :+
        eor #$FF                ; (|a - b|)
        adc #1
:       cmp #$20
        lda tmp
        rts
@yes:   lda tmp
        sec
        rts

; hud_digit: digit A (9 at most; 10 the dash) at the HUD's next place
hud_digit:
        cmp #11
        bcc :+
        lda #9
:       clc
        adc #IMG_DIGIT
hud_img:                        ; (image A)
        sta fig_img
        lda #0                  ; x: the view's + HUD_X + n * 9 (over 255
        sta fig_x + 1           ; from the 27th place on: beside a reason
        lda hud_n               ; it went back to the left)
        asl a
        asl a
        asl a
        clc
        adc hud_n               ; (* 9)
        bcc :+
        inc fig_x + 1
        clc
:       adc #HUD_X
        bcc :+
        inc fig_x + 1
        clc
:       adc cam_x
        sta fig_x
        lda cam_x + 1
        adc fig_x + 1
        sta fig_x + 1
        ldx #HUD_Y              ; (the stands in view at the top: at the
        lda cam_y + 1           ; bottom)
        bne :+
        lda cam_y
        cmp #HUD_HIGH
        bcs :+
        ldx #HUD_LOW
:       lda full                ; (full time, everyone gone: in the
        cmp #1                  ; middle)
        bne :+
        ldx #HUD_MID_Y
:       txa
        clc
        adc cam_y
        sta fig_y
        lda cam_y + 1
        adc #0
        sta fig_y + 1
        inc hud_n
        jmp fig_draw

; draw_aim: a joystick's throw-in or corner waiting, its aim (play.s's
; fine_aim) shown by two dots on the ground, AIM_D and twice as far from
; the ball
draw_aim:
        jsr fine_on
        bcs @none
        lda #AIM_D
        jsr @dot
        lda #AIM_D * 2
@dot:   sta aim_r               ; (sin4's 1000 times aim_r / 1024)
        jsr sp_way_of
        jsr @part
        clc
        adc s_xl + BALL
        sta fig_x
        lda aim_t + 1
        adc s_xh + BALL
        sta fig_x + 1
        jsr sp_way_of
        clc
        adc #64
        jsr @part
        lda s_yl + BALL
        sec
        sbc aim_t
        sta fig_y
        lda s_yh + BALL
        sbc aim_t + 1
        sta fig_y + 1
        lda fig_x
        sec
        sbc #DOT_X
        sta fig_x
        bcs :+
        dec fig_x + 1
:       lda fig_y
        sec
        sbc #DOT_Y
        sta fig_y
        bcs :+
        dec fig_y + 1
:       lda #IMG_DOT
        sta fig_img
        lda #COL_LINE
        sta fig_col
        jmp fig_draw
@none:  rts
@part:  jsr sin4                ; aim_t = sin * aim_r / 1024 (aim_r 16,
        sta aim_t               ; 32: / 64, / 32)
        sty aim_t + 1
        ldy #6
        lda aim_r
        cmp #AIM_D * 2
        bne :+
        dey
:       lda aim_t + 1
        cmp #$80
        ror aim_t + 1
        ror aim_t
        dey
        bne :-
        lda aim_t
        rts

; draw_card: while the ball is dead for a foul with a card, the card by
; the fouler's head
draw_card:
        ldx card_pl
        bmi @none
        lda s_off,x
        bne @none
        lda card_c              ; (a second yellow, card_c 2: a yellow
        cmp #2                  ; card left of the red - Luca: was it a
        bne :+                  ; red or two yellows?)
        lda #COL_YELLOW
        ldy #CARD2_X
        jsr @one
        ldx card_pl
:       ldy #COL_YELLOW
        lda card_c
        beq :+
        ldy #COL_RED
:       tya
        ldy #0
@one:   sta fig_col
        sty tmp2
        lda #IMG_CARD
        sta fig_img
        lda o_xl,x              ; (from its place, as draw's)
        sec
        sbc #GROUND_X + FOOT_X - CARD_X
        sta fig_x
        lda o_xh,x
        sbc #0
        sta fig_x + 1
        lda fig_x
        sec
        sbc tmp2
        sta fig_x
        bcs :+
        dec fig_x + 1
:
        lda o_yl,x
        clc
        adc #GROUND_Y - FOOT_Y
        sta fig_y
        lda o_yh,x
        adc #0
        sta fig_y + 1
        jmp fig_draw
@none:  rts

; seen: carry clear if figure X may be in the view at all - its feet
; from 18 pixels left of it to 10 right, 8 above to 14 below (its sprite
; around them; the ball's height left out); a rough test that spares
; fig_draw the far ones
seen:
        lda s_xl,x
        sec
        sbc cam_x
        sta tmp2
        lda s_xh,x
        sbc cam_x + 1
        beq @y                  ; 0..255 to the right of the left edge
        cmp #1
        beq @right
        cmp #$FF
        bne @no
        lda tmp2                ; left of it: -18..-1
        cmp #<(-18)
        bcc @no
        bcs @y
@right: lda tmp2                ; 256..329
        cmp #<(SCR_W * 8 + 10)
        bcs @no
@y:     lda s_yl,x
        sec
        sbc cam_y
        sta tmp2
        lda s_yh,x
        sbc cam_y + 1
        beq @down
        cmp #$FF
        bne @no
        lda tmp2                ; above: -8..-1
        cmp #<(-8)
        bcc @no
        clc
        rts
@down:  lda tmp2                ; 0..213
        cmp #VIS_H * 8 + 14
        rts
@no:    sec
        rts
