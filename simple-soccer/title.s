; title.s - the title before the first match: the name, the length of
; the match, one player or two, and the two teams with their flags to
; choose (the joystick up and down to a line, left and right on it), fire
; to kick off. A second page of the four lines at the top (TEAM SETTINGS,
; right on it; back: left on MAIN SETTINGS) has each team's formation.
;
; It lies at $C000, loaded with the program but where the pictures go
; once the match is on (engine.s): it runs first, on a screen of its own
; (MAT2's and FNT2's place), and is gone after; what it keeps in the
; program (the teams, the choosing) is in the CODE and RODATA segments.
; Its music is music.s's.
;
; The screen is multicolour text: the text's colours are all hires ones
; (hues 0-7, bit 3 clear - the name's too), the flags' cells multicolour,
; with the background (a dark green), white and red shared and one colour
; of each cell's own. The flags come from the disk (tools/mkflags.py, at
; FLAGS, with the title's font): their cells' patterns, all of them once,
; which the two flags shown have copied into the codes the font leaves
; free - each side two sets of 18: a flag chosen is made ready in the set
; not shown (prep),
; and only its 18 cells change over (commit), just below the picture's
; last line - nothing is ever drawn half. A line chosen only changes
; colours. No team plays itself: choosing passes the other side's by.

        .include "game.inc"
        .include "data.inc"
        .include "flags.inc"    ; (tools/mkflags.py: the flags' file's parts)
        .include "resident.inc" ; (K_GO: build.sh)

        .repeat 256, I          ; (text as it is, ASCII: the title's font
        .charmap I, I           ; has its characters at their ASCII codes,
        .endrepeat              ; not the Plus/4's PETSCII)

        .import joy_scan, joy, joy_a, joy_b, min_frames, two, train, enter, team_col, team_flk, sk
        .import lib_ix, lib_x0l, lib_xs, lib_y0l, lib_ys, lib_hh
        .import tac_x0l, tac_x0h, tac_xs, tac_y0l, tac_y0h, tac_ys
        .import sk_duel, jog_lo, jog_hi, kp_gl, kp_gh, kp_sl, kp_sh, kp_dn, kp_dv
        .import mus_start, mus_frame, mus_stop
        .importzp s_cnt
        .export title, teams, TEAMS_N
        .export t_hook1, t_hook2, draw_menu, draw_lines, lines, look, l_lab, t_shown   ; (cup.s: the winner)
        .export hue_of, T_LOGO_ROW = LOGO_ROW, T_LOGO_COL = LOGO_COL ; (cup.s: its page)
        .exportzp t_ptr, t_s, t_d
        .export T_LEN_ROW = LEN_ROW, T_MODE_ROW = MODE_ROW, T_FIRE_ROW = FIRE_ROW
        .export T_NAME_ROW = NAME_ROW, T_NAME_COL = NAME_COL, T_FIELD_W = FIELD_W
        .export T_LABEL_ROW = LABEL_ROW, T_LABEL_COL = LABEL_COL, T_DROP = TEXT_DROP
        .export T_VS_ROW = FLAG_ROW + FLAG_H, T_MORE_ROW = MORE_ROW
        .export T_PORTS_ROW = PORTS_ROW, T_CREDIT_ROW = CREDIT_ROW, T_SUB_ROW = SUB_ROW

TCOL        = MAT2              ; the title's colours,
TCODE       = MAT2 + $400       ; codes,
TFONT       = FNT2              ; characters

C_BG        = PAGE_BG           ; dark green (the flags' too)
C_BORDER    = PAGE_BORDER
C_TEXT      = $71               ; white
C_DIM       = $51               ; grey: a line not chosen
C_FIRE0     = $75               ; light green, and white, by turns
C_FIRE1     = $71
C_FRAME     = $49               ; a flag's frame: grey, multicolour
FLAG_WHITE  = $71               ; the flags' shared colours ($FF16, $FF17;
FLAG_RED    = $32               ; tools/mkflags.py's WHITE, RED)

SKIP        = $0FF8             ; "TS" here: a test, no title (tests/vice.py,
                                ; yape.py) - behind the KERNAL's screen,
                                ; not loaded, not cleared
LOGO_ROW    = 1
LOGO_COL    = 7
CUP_COL     = LOGO_COL + 12     ; the cup in the gap between the words,
CUP_CODE    = '['               ; its four characters ([ \ ] ^),
CUP_TOP     = $77               ; gold, lighter above as the letters
CUP_FOOT    = $57
SUB_ROW     = 3                 ; (under the name: a row free above the menu)
LEN_ROW     = 5
PLAYERS_ROW = 6
MODE_ROW    = 7
GAME_ROW    = 8                 ; (CONTINUE or NEW, under the mode)
MORE_ROW    = 9                 ; (TEAM SETTINGS, MAIN SETTINGS)
.assert MORE_ROW = LEN_ROW + 4, error, "the menu's rows one after the other (show_rows)"
FORMS       = 11                ; formations to choose: data/tactics.txt's
                                ; ten, then RANDOM
LINE_COL    = 7                 ; (their text,
VALUE_COL   = 24                ; the digits, the mode)
FLAG_ROW    = 11                ; the home flag's first row, 3 rows of 6
FLAG_W      = 6                 ; cells - the away one's DROP rows lower:
FLAG_H      = 3                 ; no line of the picture has both, so each
DROP        = FLAG_H + 1        ; has a second shared colour of its own
FLAG_REC    = FLAG_W * FLAG_H * 3 / 2   ; a team's: cells, colours
HOME_COL    = 5                 ;   the home team's first column
AWAY_COL    = 29                ;   the away team's
LABEL_ROW   = FLAG_ROW          ; "HOME" beside the home flag, "AWAY" beside
NAME_ROW    = FLAG_ROW + 1      ; the away one (TEXT_DROP rows lower), each over
NAME_COL    = 14                ; its name, a field of FIELD_W - all in the
FIELD_W     = 12                ; middle between the flags, as "VS"
REC_LEVEL   = 2                 ; a team's record (teams): its shirt, its
REC_STARS   = 3                 ; second, its level, its stars (2), its
REC_NAME    = 5                 ; name's length, its name
LABEL_COL   = NAME_COL + (FIELD_W - 4) / 2
TEXT_DROP   = DROP + 1          ; (the away side's words at its flag's foot,
                                ; the home side's at its top: "VS" between)
FIRE_ROW    = 20
PORTS_ROW   = 22                ; (where the joysticks go)
PORTS_COL   = 6
P_HOME      = 12                ; (the digits in ports_2: ports_dig)
P_AWAY      = 27
CREDIT_ROW  = 24
LINE_0      = 3                 ; the raster line of the text's first row
SPLIT_HOME  = LINE_0 + (FLAG_ROW - 1) * 8           ; (the frame's row
SPLIT_AWAY  = LINE_0 + (FLAG_ROW + DROP - 1) * 8    ; above each flag,
SPLIT_BELOW = LINE_0 + (FLAG_ROW + DROP + FLAG_H) * 8   ; and below)

                                ; (FLAGS: the patterns, FLAGS_TEAMS each
                                ; team's 18 cells and 9 colour bytes,
                                ; FLAGS_PAL the palette, FLAGS_SIG "F" if
                                ; they are there - a test has none -,
                                ; FLAGS_2ND each team's second shared
                                ; colour, FLAGS_FONT the title's font)
LOC         = $E200             ; (prep's: a pattern's code, 256 bytes,
CBUF        = $E300             ; the cells' codes and colours made ready)
CCOL        = $E320
P_LO        = $E500             ; (pstarts': where each pattern starts in
P_HI        = $E600             ; FLAGS - free while the title runs: the
                                ; boot's music has gone, cup.s is done)
FRAME_CODE  = 0                 ; the frames' 8 characters' first code

        .zeropage
t_ptr:  .res 2                  ; (the title's)
t_dst:  .res 2
t_cd:   .res 2
t_s:    .res 2                  ; (new_code's)
t_d:    .res 2

        .segment "TITLE"

title:
        jsr k_init              ; (the choices as last time)
        jsr first               ; (the stick on the first line it may be on)
        stx t_row
        lda K_REQ               ; a league's match (cup.s): kicked off at
        cmp #K_PLAYED           ; once, as cup.s has chosen it - a saved
        beq :+                  ; one too (K_RESUME: pause.s)
        cmp #K_RESUME
        bne :++
:       jmp chosen
:       jsr skip                ; (a test: none)
        bcc :+
        rts
:       jsr joy_scan            ; (fire held from the match before: let
        lda joy                 ; go of first - its letting go kicks off)
        and #J_FIRE
        bne :-
        lda TED_SCROLLY         ; blank while it is drawn (the boot's
        and #$EF                ; screen goes now)
        sta TED_SCROLLY
        jsr mus_start           ; (its interrupt the only one: the ROM is
                                ; out, the match's is not set up yet)
        ldx #0                  ; the characters (from the flags' file:
:       lda FLAGS_FONT,x        ; codes 32 on), the frames', the screen
        sta TFONT + $100,x      ; blank
        lda FLAGS_FONT + $100,x
        sta TFONT + $200,x
        lda FLAGS_FONT + $200,x
        sta TFONT + $300,x
        lda FLAGS_FONT + $300,x
        sta TFONT + $400,x
        lda #' '
        sta TCODE,x
        sta TCODE + $100,x
        sta TCODE + $200,x
        sta TCODE + $300,x
        lda #C_TEXT
        sta TCOL,x
        sta TCOL + $100,x
        sta TCOL + $200,x
        sta TCOL + $300,x
        inx
        bne :-
        ldx #PORTS_W - 1        ; the joysticks' line grey (its text:
        lda #C_DIM              ; show_values)
:       sta TCOL + PORTS_ROW * 40 + PORTS_COL,x
        dex
        bpl :-
        ldx #8 * 8 - 1
:       lda frame_chars,x
        sta TFONT + FRAME_CODE * 8,x
        dex
        bpl :-
        ; the name, twice the size, a colour each letter (lighter above)
        ldx #0
@logo:  lda name,x
        cmp #' '
        beq @gap
        ldy #0                  ; its place in the big letters
:       cmp big_of,y
        beq :+
        iny
        bne :-
:       tya
        asl a
        asl a
        adc #96                 ; (carry clear: under 64)
        sta t_code
        txa
        asl a
        tay                     ; (its column: 2 a letter)
        lda t_code
        sta TCODE + LOGO_ROW * 40 + LOGO_COL,y
        clc
        adc #1
        sta TCODE + LOGO_ROW * 40 + LOGO_COL + 1,y
        adc #1
        sta TCODE + (LOGO_ROW + 1) * 40 + LOGO_COL,y
        adc #1
        sta TCODE + (LOGO_ROW + 1) * 40 + LOGO_COL + 1,y
        lda hue_of,x
        ora #$70                ; (above: the lightest)
        sta TCOL + LOGO_ROW * 40 + LOGO_COL,y
        sta TCOL + LOGO_ROW * 40 + LOGO_COL + 1,y
        and #$57                ; (below: two shades darker)
        sta TCOL + (LOGO_ROW + 1) * 40 + LOGO_COL,y
        sta TCOL + (LOGO_ROW + 1) * 40 + LOGO_COL + 1,y
@gap:   inx
        cpx #NAME_LEN
        bne @logo
        ldx #1                  ; between the words a cup, in the letters'
                                ; gold (its characters: tools/mkdata.py)
:       txa
        clc
        adc #CUP_CODE
        sta TCODE + LOGO_ROW * 40 + CUP_COL,x
        adc #2
        sta TCODE + (LOGO_ROW + 1) * 40 + CUP_COL,x
        lda #CUP_TOP
        sta TCOL + LOGO_ROW * 40 + CUP_COL,x
        lda #CUP_FOOT
        sta TCOL + (LOGO_ROW + 1) * 40 + CUP_COL,x
        dex
        bpl :-
        ; the lines of text
        lda #<lines
        sta t_ptr
        lda #>lines
        sta t_ptr + 1
        jsr draw_lines          ; (on into title_on)

; title_on: the title drawn on, and then chosen on
title_on:
        jsr draw_menu
        jsr draw_frames
        jsr kits
        jsr pstarts             ; (the flags' patterns: where each starts)
        ldx #0
        jsr prep
        jsr commit
        ldx #1
        jsr prep
        jsr commit
        jsr draw_names
        jsr show_rows
        jsr show_values
        lda t_hook1             ; (cup.s's winner's page to come: both
        cmp #$4C                ; teams, whatever the mode - k_init made a
        bne :+                  ; match its CONTINUE, one being saved, and
        lda t_train             ; that shows none: the page had neither
        sta t_wtr               ; flags nor names, Luca 03.12.; the mode
        lda #MODE_MATCH         ; back once the page is gone)
        sta t_train
:       jsr look                ; (the teams as the mode has them)
        jsr t_hook1             ; (cup.s: the winner's page over it)
        ; the TED: multicolour text, 40 columns, 25 rows, the title's
        ; matrix and characters
        lda TED_CTRL2
        and #$40                ; (PAL or NTSC kept)
        ora #$98                ; 256 characters, multicolour, 40 columns
        sta TED_CTRL2
        lda TED_BMBASE
        and #$FB                ; characters from RAM
        sta TED_BMBASE
        lda TED_CHBASE
        and #$03
        ora #>TFONT
        sta TED_CHBASE
        lda #>TCOL
        sta TED_VMBASE
        lda #C_BG
        sta TED_BG
        lda #FLAG_WHITE
        sta TED_COL1
        lda #FLAG_RED
        sta TED_COL2
        lda #C_BORDER
        sta TED_BORDER
        lda #$1B                ; on, text, 25 rows
        sta TED_SCROLLY
        lda #0
        sta t_was
        sta t_tick
        ; the choice; fire to kick off (on its letting go)
@wait:  lda TED_LINE            ; a frame: the beam into lines 200-215 (a
        sec                     ; window: a line could pass unseen while
        sbc #200                ; the music's interrupt runs) - below the
        cmp #16                 ; picture: what changes is drawn now
        bcs @wait
        ldx t_pend              ; a flag made ready: in now, with the names
        beq :+
        dex
        jsr commit
        jsr draw_names
        lda #0
        sta t_pend
:       bit s_cnt               ; (64 on: the music's own frame was just
        lda #113                ; now - none of ours; its next put off:
        sta s_cnt               ; a little over this one - music.s)
        bvs :+
        jsr mus_frame
:
        inc t_tick
        lda t_tick              ; "fire" in light green and white by turns
        and #32
        beq :+
        lda #C_FIRE1
        bne :++
:       lda #C_FIRE0
:       ldx #39
:       sta TCOL + FIRE_ROW * 40,x
        dex
        bpl :-
        jsr skip
        bcc :+
        jmp @go
:       jsr joy_scan            ; (joy_read, but the music not held up)
        jsr t_hook2             ; (cup.s: the winner's page, its stick -
        bcc :+                  ; C set: nothing for the title)
        jmp @next
:       ldx t_wtr               ; (the winner's page gone: the mode as
        bmi :+                  ; k_init made it - unless it is the
        lda t_train             ; league's now, cup.s t_league)
        bne :+
        stx t_train
:       lda #$FF
        sta t_wtr
        jsr look                ; (the teams as the mode has them)
        jsr home_stick
        lda t_was               ; let go of: held before, not now
        eor #$FF
        and joy
        sta t_new               ; (pushed: now, not before)
        lda joy
        eor #$FF
        and t_was
        ldx joy
        stx t_was
        and #J_FIRE
        beq :+
        jmp @go
:       lda t_new               ; up, down: a line up or down
        and #J_UP
        beq @down
        jsr first               ; (not past the first line)
        beq @down
:       dec t_row
        jsr hole                ; (the empty lines: over them)
        beq :-
        jsr show_rows
@down:  lda t_new
        and #J_DOWN
        beq @side
        lda t_row
        cmp t_last              ; (the away team's: not in a league of one)
        beq @side
:       inc t_row
        jsr hole
        beq :-
        jsr show_rows
@side:  lda t_new               ; left, right: the choice on it
        and #J_LEFT | J_RIGHT
        beq @next
        and #J_RIGHT            ; (0: left)
        ldx t_row
        jsr change
        bcc :+
        lda t_row               ; (a team: its flag made ready, in with the
        sec                     ; next picture's end)
        sbc #MENU_N
        tax
        jsr prep
        inx
        stx t_pend
        bne @next               ; (no value of show_values' a team's: it
                                ; and show_rows, 12 ms under the music's
                                ; interrupt, put change and prep over a
                                ; frame - split too late, a frame both
                                ; flags in the logo's red, Luca's Brazil)
:       jsr show_values
@next:  lda TED_LINE            ; (out of the window before the next)
        sec
        sbc #200
        cmp #16
        bcc @next
        jsr split
        jmp @wait
@go:    jsr mus_stop
        ldx t_train             ; the league, a new one or the one going
        lda req_of,x            ; on: its page from the disk (cup.s); the
        sta K_REQ               ; match saved: from the disk too, cup.s
        beq :+                  ; kicks it off; a match, training: back
        jmp K_GO                ; here after (K_TITLE)
:       jmp chosen

; home_stick: the joystick used in the title the home team's (K_HOME):
; the away one's pushed or pressed while the home one's is not, they
; swap - with one player in either port, his the home team with two (the
; one port 1 always, Luca found it the wrong way about); the ports' line
; anew. In MAIN, as ports_dig: the title has no room left.
        .code
home_stick:
        lda joy_b
        beq @done
        lda joy_a
        bne @done
        lda K_HOME
        eor #1
        sta K_HOME
        jmp show_values
@done:  rts

; lp_dig: show_values' start - the length's and the players' digits: the
; length "-" in training, both "-" under CONTINUE, which goes on with the
; saved match's or the league's own (Luca set one player, CONTINUE went on
; with two - the stick no more on them there: first). t_c not 0: the
; ports' line with both ports - two players, or CONTINUE. Y t_train.
lp_dig: ldx t_two               ; (X: 0, 1, '-' less '1')
        lda t_train
        cmp #MODE_ON            ; (MODE_ON, MODE_SAVED)
        bcc :+
        ldx #<('-' - '1')
:       txa
        clc
        adc #'1'
        sta TCODE + PLAYERS_ROW * 40 + VALUE_COL
        stx t_c
        ldx t_sel
        lda digit_of,x
        ldy t_train
        cpy #MODE_TRAIN
        beq :+
        cpy #MODE_ON
        bcc :++
:       lda #'-'
:       sta TCODE + LEN_ROW * 40 + VALUE_COL
        rts

; ports_dig: show_values' end - with both ports named (lp_dig) the ports'
; line's digits as K_HOME has them (" HOME: PORT 2   AWAY: PORT 1")
ports_dig:
        lda t_c
        beq @done
        lda K_HOME
        and #1
        clc
        adc #'1'
        sta TCODE + PORTS_ROW * 40 + PORTS_COL + P_HOME
        eor #'1' ^ '2'
        sta TCODE + PORTS_ROW * 40 + PORTS_COL + P_AWAY
@done:  rts

        .segment "TITLE"

; k_init: the choices kept from the match before (K_CH), the first time
; the first of each - 3 minutes, one player, a match - and two teams at
; random (the beam and the timer: when the disk got the title going),
; never the same; the modes there
; are to choose: the league only from the disk, going on with one only
; if there is one (L_ON)
k_init:
        lda K_CHOK
        cmp #K_MAGIC_0
        bne :+
        lda K_CHOK + 1
        cmp #K_MAGIC_1
        beq @kept
:       ldx #K_CH_N - 1
:       lda ch_first,x
        sta K_CH,x
        dex
        bpl :-
        ldx #1
@rnd:   lda $FF1E
        eor TED_LINE
        eor $FF02
        and #63
        cmp #TEAMS
        bcs @rnd
        sta t_team,x
        dex
        bpl @rnd
        cmp t_team + 1          ; (A: the home team's)
        bne :+
        inx                     ; (X 0: the home team again)
        beq @rnd
:       ldx #0                  ; (their formations their own)
        jsr own_form
        inx
        jsr own_form
        lda #K_MAGIC_0
        sta K_CHOK
        lda #K_MAGIC_1
        sta K_CHOK + 1
@kept:  ldx #MODE_TRAIN         ; (no disk: no league)
        lda K_MAGIC
        cmp #K_MAGIC_0
        bne @none
        lda K_MAGIC + 1
        cmp #K_MAGIC_1
        bne @none
        lda L_SAVED             ; CONTINUE for a match: one saved (bit 0)
        lsr a
        bcc :+
        lda #MODE_SAVED
        sta alt_of + MODE_MATCH
:       lda L_ON                ; for the league: one going on
        beq :+
        lda #MODE_ON
        sta alt_of + MODE_LEAGUE
:       inx                     ; (the league)
        bne @set
@none:  lda #K_TITLE            ; (a test: nothing of cup.s)
        sta K_REQ
@set:   stx t_modes
        ldy t_train             ; the mode last time - its CONTINUE if
        ldx base_of,y           ; there is one (Luca: CONTINUE first), as
        cpx t_modes             ; it may be no more; the league with no
        bcc :+                  ; disk a match
        beq :+
        ldx #MODE_MATCH
:       lda alt_of,x
        sta t_train
        rts

        .segment "TITLELO"      ; (the choosing's only: under $C000, where a
                                ; saved match taken up goes - simple-soccer.cfg)
; look: the teams as the mode has them - in a league of one player no
; away team (its flag and frame, its name, "VS" gone, its line not to be
; chosen: t_last), "PLAYER 1" over his; with two players "PLAYER 1" and
; "PLAYER 2" over the names, else "HOME" and "AWAY"; drawn anew only
; when that changes
look:   ldy #0                  ; (HOME and AWAY)
        lda t_train             ; (CONTINUE: no teams - the match is the
        ldx #$FE                ; league's next or the one saved; nor
        cmp #MODE_ON            ; their settings: t_last the second line)
        bcs @set
        ldx #1                  ; (the away team shown)
        ldy t_two               ; (two players: theirs, Y 1)
        bne @set
        cmp #MODE_LEAGUE
        bne @set
        dex                     ; (a league of one: no away team, PLAYER 1
        iny                     ; over his)
@set:   cpx t_shown
        bne @redo
        cpy t_lab
        bne @redo
        rts
@redo:  txa                     ; the last line to choose: the mode's
        clc                     ; (none), the home team's, the away team's
        adc #ROWS - 2           ; (from X: CONTINUE to LEAGUE left the
        sta t_last              ; team's line out of reach)
        lda t_shown             ; (from none: the home team's flag again,
        stx t_shown             ; its frame and name - Luca: none of them
        sty t_lab               ; after CONTINUE - and TEAM SETTINGS)
        bpl @texts
        ldx #0
        jsr prep
        jsr commit
        jsr frame_x             ; (X 0: its frame only)
        jsr draw_names
        jsr menu_text           ; (the lines not blanked first)
@texts: lda t_shown             ; the texts again, only those that stay:
        bmi @away               ; the arrows round each name shown, VS
        asl a                   ; with the away team, HOME and AWAY
        ora t_lab               ; unless PLAYER 1, 2 go there (Luca:
        tax                     ; CONTINUE to LEAGUE drew the away
        lda l_sel - 1,x         ; team's, then took them away - a
        sta t_ptr               ; flicker)
        lda l_selh - 1,x
        sta t_ptr + 1
        jsr draw_lines
        lda t_lab
        beq @away
        ldx #7                  ; PLAYER 1, PLAYER 2 (that one with the
:       lda t_player,x          ; away team only)
        sta TCODE + LABEL_ROW * 40 + LABEL_COL - 2,x
        ldy t_shown
        beq :+
        sta TCODE + (LABEL_ROW + TEXT_DROP) * 40 + LABEL_COL - 2,x
:       dex
        bpl :--
        ldy t_shown
        beq @away
        inc TCODE + (LABEL_ROW + TEXT_DROP) * 40 + LABEL_COL + 5
@away:  lda t_shown
        bpl :+
        ldx #10 * 20            ; (none: TEAM SETTINGS's row and both
        lda #' '                ; teams' blank, to the away name's)
@none:  sta TCODE + MORE_ROW * 40 - 1,x
        sta TCODE + MORE_ROW * 40 + 10 * 20 - 1,x
        dex
        bne @none
        beq @both
:       bne @show
        ldx #AWAY_COL + FLAG_W - NAME_COL + 1   ; (from the name's "<" to
        lda #' '                                ; the frame's right edge)
:       sta TCODE + (FLAG_ROW + DROP - 1) * 40 + NAME_COL - 1,x
        sta TCODE + (FLAG_ROW + DROP) * 40 + NAME_COL - 1,x
        sta TCODE + (FLAG_ROW + DROP + 1) * 40 + NAME_COL - 1,x
        sta TCODE + (FLAG_ROW + DROP + 2) * 40 + NAME_COL - 1,x
        sta TCODE + (FLAG_ROW + DROP + 3) * 40 + NAME_COL - 1,x
        dex
        bpl :-
        bmi @both
@show:  jsr draw_frames         ; (its frame, its flag, its name again)
        ldx #1
        jsr prep
        inx
        stx t_pend
@both:  jsr show_values
        jmp show_rows
t_player:   .byte "PLAYER 1"
.assert LABEL_ROW + TEXT_DROP = FLAG_ROW + DROP + 1 && NAME_ROW + TEXT_DROP = FLAG_ROW + DROP + 2, error, "look: the away team's rows"
.assert FLAG_ROW + DROP - 1 = FLAG_ROW + FLAG_H, error, "look: VS in the away frame's top row"
.assert MORE_ROW + 10 > FLAG_ROW + DROP + 3 && MORE_ROW = FLAG_ROW - 2, error, "look: the rows CONTINUE blanks"

        .segment "TITLE"

; t_hook1, t_hook2: as the title is loaded nothing (none, C clear); after
; a match cup.s makes them jumps to its winner's page (cup.s WIN): drawn
; once the title is, and the stick its own till fire leaves it
t_hook1:
        rts
        .byte 0, 0
t_wtr:  .byte $FF               ; (the mode the winner's page put aside)
t_hook2:
        clc
        rts
        .byte 0

; skip: carry set if a test asks for no title (SKIP: "TS", "TT" for
; training), the ask taken back - the match then 3 minutes, one player,
; the first teams
skip:
        lda SKIP
        cmp #'T'
        bne @no
        lda SKIP + 1
        cmp #'S'
        beq @go
        cmp #'T'
        bne @no
        inc t_train
@go:    lda #0
        sta SKIP
        sta SKIP + 1
        jsr chosen
        lda #0
        sta enter
        sec
        rts
@no:    clc
        rts

; show_rows: the line the stick is on in white, the others grey - the
; four lines' text at the top, a team's label and its arrows
show_rows:
        ldx #ROWS - 1
@row:   jsr s_due
        lda #C_DIM
        cpx t_row
        bne :+
        lda #C_TEXT
:       cpx #MENU_N
        bcs @team
        pha                     ; (TCOL: $400 below the codes)
        txa
        clc
        adc #LEN_ROW
        tay
        pla
        pha
        lda row_lo,y
        clc
        adc #LINE_COL
        sta t_dst
        lda row_hi,y
        adc #0
        sec
        sbc #>(TCODE - TCOL)
        sta t_dst + 1
        pla
        sta t_i                 ; (the line's colour)
        ldy #MENU_W - 1
@col:   lda t_i
        cpx #GAME_ROW - LEN_ROW ; (the second line: its first t_gv columns
        bne :+                  ; the background's - none of it, or only
        cpy t_gv                ; the note not - each column its own at
        bcs :+                  ; once: never all shown first, the note's
        lda #C_BG               ; OLD ONE GOES flashed up, Luca)
:       sta (t_dst),y
        dey
        bpl @col
        bmi @next
@team:  ldy field_at - MENU_N,x  ; "<" and ">" round the name (its label,
                                ; HOME, PLAYER 1 ..., white throughout)
        sta TCOL + NAME_ROW * 40 - 1,y
        sta TCOL + NAME_ROW * 40 + FIELD_W,y
@next:  dex
        bpl @row
        jmp s_due               ; (and after the last)

; show_values: the length's and the players' digits, the mode (training:
; no length, "-"), and where the joysticks go - on the second page the
; teams' formations; their colours the lines' (show_rows: the one the stick
; is on white - they were all yellow after each change, Luca found it
; confusing)
show_values:
        lda t_page
        bne @forms
        jsr lp_dig              ; (MAIN: the length, the players)
        ldx base_of,y           ; the second line: none if the mode has
        lda alt_of,x            ; no CONTINUE, else CONTINUE or NEW - the
        stx t_f                 ; note that the league going on goes too
        ldy #MENU_W             ; with NEW (show_rows: its columns
        cmp t_f                 ; hidden)
        beq :+
        ldy #NOTE_W
        lda t_train
        cmp #MODE_LEAGUE
        bne :+
        ldy #0
:       cpy t_gv                ; (more of it hidden: the colours first,
        sty t_gv                ; then the words - less: the words first;
        bcc :+                  ; never shown as they change - Luca: a
        jsr show_rows           ; ghost line from LEAGUE to TRAINING)
:       lda t_f                 ; (the mode's name, the first line's)
        ldy #MODE_W - 1
        jsr put_mode
        lda #MODE_ON - 1        ; (CONTINUE from MODE_ON on, else NEW)
        cmp t_train
        lda #4
        sbc #0
        ldy #40 + MODE_W - 1
        jsr put_mode
        ldx #PORTS_W - 1
:       lda ports_1,x
        ldy t_c                 ; (lp_dig's)
        beq :+
        lda ports_2,x
:       sta TCODE + PORTS_ROW * 40 + PORTS_COL,x
        dex
        bpl :--
        jsr ports_dig
        jmp show_rows           ; (the second line's colours: t_gv)
@forms: ldx #0                  ; (X: the home line's place, the away's
        ldy t_form              ; 40 on)
        jsr @name
        lda t_shown             ; (a league of one: the home team's only,
        bne :+                  ; m_set)
        rts
:       ldx #40
        ldy t_form + 1
@name:  tya                     ; (its name: FORM_W letters)
        asl a
        sta t_c
        asl a
        adc t_c
        tay
        lda #FORM_W
        sta t_i
:       lda form_names,y
        sta TCODE + LEN_ROW * 40 + VALUE_COL,x
        inx
        iny
        dec t_i
        bne :-
        rts

; m_set: X the four lines' set - t_page's, but 2 for the second page in a
; league of one: only the player's team there (look), so only its
; formation, FORMATION, the line under it empty - the computer's teams
; play their own (cup.s side), an AWAY FORMATION changed nothing (Luca)
m_set:  ldx t_page
        beq :+
        lda t_shown
        bne :+
        inx
:       rts

; put_mode: name A of modes (MODE_W letters) on the mode's line, Y
; MODE_W - 1, or the one under it, Y 40 + MODE_W - 1
put_mode:
        asl a
        asl a
        asl a
        ora #MODE_W - 1
        tax
        lda #MODE_W
        sta t_i
:       lda modes,x
        sta TCODE + MODE_ROW * 40 + VALUE_COL,y
        dex
        dey
        dec t_i
        bne :-
        rts

; draw_menu: the five lines at the top, the page's (t_page)
draw_menu:
        ldx #MENU_W - 1
        lda #' '
:       sta TCODE + LEN_ROW * 40 + LINE_COL,x
        sta TCODE + PLAYERS_ROW * 40 + LINE_COL,x
        sta TCODE + MODE_ROW * 40 + LINE_COL,x
        sta TCODE + GAME_ROW * 40 + LINE_COL,x
        sta TCODE + MORE_ROW * 40 + LINE_COL,x
        dex
        bpl :-
menu_text:                      ; (look: what is there drawn over)
        jsr m_set
        lda menu_lo,x
        sta t_ptr
        lda menu_hi,x
        sta t_ptr + 1
        jsr draw_lines
        jsr m_set               ; "<" and ">" round the values
        ldy arrows_n,x
:       tya
        sec
        sbc #40
        tay
        lda #'<'
        sta TCODE + LEN_ROW * 40 + VALUE_COL - 2,y
        lda #'>'
        sta TCODE + LEN_ROW * 40 + LINE_COL + MENU_W - 1,y
        tya
        bne :-
        jsr show_values
        jmp show_rows

; draw_frames: a grey frame round each flag's place
draw_frames:
        ldx #1
frame_x:                        ; (X 0: the home team's only)
@side:  lda flag_lo,x           ; the row above the flag, a column left
        sec
        sbc #41
        sta t_dst
        sta t_cd
        lda flag_hi,x
        sbc #0
        sta t_dst + 1
        sec
        sbc #>(TCODE - TCOL)
        sta t_cd + 1
        ldy #0
        jsr @row                ; the top: corner, edge, corner
        .byte FRAME_CODE, FRAME_CODE + 1, FRAME_CODE + 2
        lda #FLAG_H             ; the sides
        sta t_i
:       jsr @down
        ldy #0
        jsr @row
        .byte FRAME_CODE + 3, ' ', FRAME_CODE + 4
        dec t_i
        bne :-
        jsr @down
        ldy #0
        jsr @row                ; the bottom
        .byte FRAME_CODE + 5, FRAME_CODE + 6, FRAME_CODE + 7
        dex
        bpl @side
        rts
@down:  lda t_dst               ; a row on
        clc
        adc #40
        sta t_dst
        sta t_cd
        bcc :+
        inc t_dst + 1
        inc t_cd + 1
:       rts
@row:   pla                     ; the three codes after the jsr: the left
        sta t_ptr               ; one, the middle ones (' ': left as they
        pla                     ; are), the right one
        sta t_ptr + 1
        ldy #1
        lda (t_ptr),y
        ldy #0
        jsr @put
        ldy #2
        lda (t_ptr),y
        cmp #' '
        beq :++
        ldy #FLAG_W
:       jsr @put
        dey
        bne :-
:       ldy #3
        lda (t_ptr),y
        ldy #FLAG_W + 1
        jsr @put
        lda t_ptr               ; back past the three
        clc
        adc #3
        tay
        lda t_ptr + 1
        adc #0
        pha
        tya
        pha
        rts
@put:   sta (t_dst),y           ; (keeps A: the code)
        pha
        lda #C_FRAME
        sta (t_cd),y
        pla
        rts

;  prep: team side X's (0 home, 1 away) flag made ready in its set of
; codes not shown: its patterns copied there, its cells' codes and colours
; to CBUF, CCOL (commit puts them on the screen). Keeps X.
prep:
        stx t_x
        lda FLAGS_SIG           ; (no flags: a test)
        cmp #'F'
        beq :+
        rts
:       lda t_bank,x            ; the other set
        eor #1
        sta t_nb
        txa                     ; (its codes: code_* at side * 2 + set)
        asl a
        ora t_nb
        sta t_k2
        lda #<FLAGS_TEAMS       ; t_ptr: its cells, FLAGS_TEAMS + team *
        sta t_ptr               ; FLAG_REC
        lda #>FLAGS_TEAMS
        sta t_ptr + 1
        ldy t_team,x
        beq @at
:       lda t_ptr
        clc
        adc #FLAG_REC
        sta t_ptr
        bcc :+
        inc t_ptr + 1
:       dey
        bne :--
@at:
        ldy #FLAG_W * FLAG_H - 1        ; its patterns: none given a code yet
        lda #$FF
:       pha
        lda (t_ptr),y
        tax
        pla
        sta LOC,x
        dey
        bpl :-
        lda #0
        sta t_n                 ; (codes given)
        sta t_i
@cell:  jsr s_due               ; (a flag of many patterns: prep over 130
        ldy t_i                 ; lines - the split in it) cell i: its
                                ; pattern's code, a new one the
        lda (t_ptr),y           ; first time
        tax
        lda LOC,x
        cmp #$FF
        bne :+
        jsr new_code
        sta LOC,x
:       ldy t_i
        sta CBUF,y
        tya                     ; its colour: the four bits of the byte
        lsr a                   ; 24 + i / 2 (the high ones for odd i)
        php
        clc
        adc #FLAG_W * FLAG_H
        tay
        lda (t_ptr),y
        plp
        bcc :+
        lsr a
        lsr a
        lsr a
        lsr a
:       and #15
        tax
        lda FLAGS_PAL,x
        ldy t_i
        sta CCOL,y
        iny
        sty t_i
        cpy #FLAG_W * FLAG_H
        bne @cell
        ldx t_x
        rts

; commit: side X's flag made ready (prep) on the screen - its cells'
; codes and colours, and its set of codes the one shown now. Keeps X.
commit:
        lda FLAGS_SIG
        cmp #'F'
        bne @none
        lda flag_lo,x           ; where it goes: codes, colours $400 below
        sta t_dst
        sta t_cd
        lda flag_hi,x
        sta t_dst + 1
        sec
        sbc #>(TCODE - TCOL)
        sta t_cd + 1
        stx t_x
        ldx #0
@row:   ldy #0
:       lda CBUF,x
        sta (t_dst),y
        lda CCOL,x
        sta (t_cd),y
        inx
        iny
        cpy #FLAG_W
        bne :-
        lda t_dst
        clc
        adc #40
        sta t_dst
        sta t_cd
        bcc :+
        inc t_dst + 1
        inc t_cd + 1
:       cpx #FLAG_W * FLAG_H
        bne @row
        ldx t_x
        lda t_bank,x
        eor #1
        sta t_bank,x
        ldy t_team,x            ; (its second shared colour: split)
        lda FLAGS_2ND,y
        sta t_2nd,x
@none:  rts

; draw_lines: the lines at t_ptr (lines' form: row, column, colour, the
; text, 0 - $FF the end)
draw_lines:
@line:  ldy #0
        lda (t_ptr),y           ; row ($FF: no more)
        bmi @done
        tax
        lda row_lo,x
        clc
        iny
        adc (t_ptr),y           ; + column
        sta t_dst
        lda row_hi,x
        adc #0
        sta t_dst + 1
        iny
        lda (t_ptr),y           ; its colour
        sta t_col
        lda t_ptr               ; on to its text
        clc
        adc #3
        sta t_ptr
        bcc :+
        inc t_ptr + 1
:       ldy #0
:       lda (t_ptr),y
        beq @end
        sta (t_dst),y
        lda t_dst + 1           ; (the colour: $400 below)
        pha
        sec
        sbc #4
        sta t_dst + 1
        lda t_col
        sta (t_dst),y
        pla
        sta t_dst + 1
        iny
        bne :-
@end:   iny                     ; past the 0
        tya
        clc
        adc t_ptr
        sta t_ptr
        bcc @line
        inc t_ptr + 1
        bne @line
@done:  rts

; split: $FF17 each flag's second shared colour while it is drawn - from
; the frame's row above it - and red again below them (the logo's); each
; written in the right border (anywhere else the TED shows a white pixel
; there). Interrupts held off for that line at most (and as they were
; after it: s_due may call it while the title is drawn with them off).
split:
        ldx #0
@one:   lda TED_LINE            ; (its row: from its first line, 6 lines)
        sec
        sbc split_at,x
        cmp #6
        bcs @one
        lda t_2nd,x
        php
        sei
:       ldy $FF1E               ; (the beam's place across: the border)
        cpy #147
        bcc :-
        sta TED_COL2
        plp
        inx
        cpx #3
        bne @one
        rts

; s_due: split now if the beam is near the home flag's row (SPLIT_HOME:
; S_EARLY lines before it till 2 after) - before each of show_rows' lines
; and after the last: under the music's interrupt a line takes some 33
; raster lines, show_rows 6 ms, twice after a change of team; with change
; and prep that was over a frame - the loop's split came too late, and a
; frame showed both flags in the logo's red (Luca: Brazil's yellow went
; red for a frame, then back, then the new flag). Keeps X.
S_EARLY     = 48
s_due:  lda $FF1C               ; (lines 256 - 311: not yet - its unused
        lsr a                   ; bits read 1, bit 0 the line's 8th)
        bcs @no
        lda TED_LINE
        sec
        sbc #SPLIT_HOME - S_EARLY
        cmp #S_EARLY + 3
        bcs @no
        txa
        pha
        jsr split
        pla
        tax
@no:    rts

; new_code: the next free code of the set being made ready (t_k2: side *
; 2 + set) for pattern X, its pattern drawn there from FLAGS; the code in
; A. Keeps X. A pattern there is a mask - bit 7 row 0, a bit set for each
; row that is not the one above again (row 0's always) - and those rows.
new_code:
        stx t_f
        ldy t_k2
        lda t_n
        inc t_n
        clc                     ; (the set's codes)
        adc code_lo,y
        sta t_code
        lda #0                  ; to TFONT + code * 8
        sta t_d + 1
        lda t_code
        asl a
        rol t_d + 1
        asl a
        rol t_d + 1
        asl a
        rol t_d + 1
        sta t_d
        lda t_d + 1
        clc
        adc #>TFONT
        sta t_d + 1
        lda P_LO,x              ; from where it starts (pstarts)
        sta t_s
        lda P_HI,x
        sta t_s + 1
        ldx #0                  ; its rows
        ldy #0
        lda (t_s,x)
        sta t_m
@row:   asl t_m
        bcc @same               ; (the one above again)
        inc t_s
        bne :+
        inc t_s + 1
:       lda (t_s,x)
@same:  sta (t_d),y
        iny
        cpy #8
        bne @row
        ldx t_f
        lda t_code
        rts

; pstarts: where each pattern starts in FLAGS, to P_LO and P_HI (for
; new_code - they differ in length: a byte for the mask, one for each bit
; set in it)
pstarts:
        lda FLAGS_SIG           ; (no flags: a test)
        cmp #'F'
        bne @none
        lda #<FLAGS
        sta t_s
        lda #>FLAGS
        sta t_s + 1
        ldx #0
@one:   lda t_s
        sta P_LO,x
        lda t_s + 1
        sta P_HI,x
        ldy #0
        lda (t_s),y
        ldy #1
@bit:   beq @len                ; (no bit left)
        asl a
        bcc @bit
        iny
        bcs @bit
@len:   tya
        clc
        adc t_s
        sta t_s
        bcc :+
        inc t_s + 1
:       inx
        cpx #<FLAGS_N
        bne @one
@none:  rts
.assert FLAGS_N <= 256, error, "pstarts: 256 patterns at most"

; the four sets of 37 codes the flags have (tools/mkflags.py: MOST): the
; home team's 8-31 and 96-108, 109-127 and 164-181; the away team's
; 182-218, 219-255 - all the font leaves free but the frames' 0-7
code_lo:    .byte 8, 132, 150, 168  ; (18 each: the font has 32-131)

; draw_names: both teams' names, in the middle of their fields, in the
; shirts they play in
draw_names:
        ldx t_shown             ; (the away team's not in a league of one)
@side:  stx t_x
        lda t_team,x
        tax
        jsr rec                 ; t_ptr: its record
        ldy #REC_NAME           ; its length
        lda (t_ptr),y
        sta t_c
        lda #FIELD_W             ; in the middle: (FIELD_W - length) / 2 in
        sec
        sbc t_c
        lsr a
        sta t_f
        ldx t_x
        ldy field_at,x
        ldx #FIELD_W             ; the field blank
        lda #' '
:       sta TCODE + NAME_ROW * 40,y
        iny
        dex
        bne :-
        ldx t_x                 ; then the name
        lda field_at,x
        clc
        adc t_f
        tax
        ldy #REC_NAME + 1
:       lda (t_ptr),y
        sta TCODE + NAME_ROW * 40,x
        inx
        iny
        dec t_c
        bne :-
        ldx t_x                 ; its colour: the shirt's, hires, light
        lda team_col,x          ; enough on the blue
        and #$F7
        ora #$40
        ldy field_at,x
        ldx #FIELD_W
:       sta TCOL + NAME_ROW * 40,y
        iny
        dex
        bne :-
        ldx t_x
        dex
        bpl @side
        rts

MENU_N      = 5                 ; the lines to choose on: five at the top
ROWS        = MENU_N + 2        ; (the page's), the home team, the away team
MENU_W      = 27
NOTE_W      = 12                ; (its "OLD ONE GOES": menu_1)
menu_lo:    .byte <menu_1, <menu_2, <menu_3
menu_hi:    .byte >menu_1, >menu_2, >menu_3
team22:     .byte 0, 22         ; (each team's part of tac_*)
; the formations' names (back in the title: each area once, lib_ix, made
; room for them)
FORM_W      = 6
form_names: .byte "4-4-2 5-4-1 4-5-1 5-3-2 3-5-2 4-3-3 3-4-3 3-3-4 ATTACKDEFENDRANDOM"
.assert * - form_names = FORMS * FORM_W, error, "form_names"
; (the pages' lines and the flags' frame in MAIN: the title has no room
; left for them)
        .rodata
; the pages' four lines (as lines)
; (draw_menu puts the arrows round the values, arrows_n lines of them)
menu_1: .byte LEN_ROW, LINE_COL, C_TEXT
        .byte "MATCH LENGTH:", 0
        .byte LEN_ROW, VALUE_COL + 2, C_TEXT
        .byte "MIN", 0
        .byte PLAYERS_ROW, LINE_COL, C_TEXT
        .byte "PLAYERS:", 0
        .byte MODE_ROW, LINE_COL, C_TEXT
        .byte "MODE:", 0
        .byte GAME_ROW, LINE_COL, C_BG      ; (shown with NEW for the league
        .byte "OLD ONE GOES", 0            ; going on only: show_rows - drawn
                                        ; hidden, never seen till then: it
                                        ; flashed up as look drew it anew)
        .byte MORE_ROW, LINE_COL, C_TEXT
        .byte "TEAM SETTINGS >", 0
        .byte $FF
menu_2: .byte LEN_ROW, LINE_COL, C_TEXT
        .byte "HOME FORMATION", 0
        .byte PLAYERS_ROW, LINE_COL, C_TEXT
        .byte "AWAY FORMATION", 0
        .byte MORE_ROW, LINE_COL, C_TEXT
        .byte "< MAIN SETTINGS", 0
        .byte $FF
menu_3: .byte LEN_ROW, LINE_COL, C_TEXT ; (a league of one: m_set)
        .byte "FORMATION", 0
        .byte MORE_ROW, LINE_COL, C_TEXT
        .byte "< MAIN SETTINGS", 0
        .byte $FF
        .segment "TITLE"
arrows_n:   .byte 4 * 40, 2 * 40, 1 * 40
field_at:   .byte NAME_COL, TEXT_DROP * 40 + NAME_COL       ; (the away side's lower)
.assert TEXT_DROP * 40 + NAME_COL + FIELD_W < 256, error, "field_at"
flag_lo:    .byte <(TCODE + FLAG_ROW * 40 + HOME_COL), <(TCODE + (FLAG_ROW + DROP) * 40 + AWAY_COL)
flag_hi:    .byte >(TCODE + FLAG_ROW * 40 + HOME_COL), >(TCODE + (FLAG_ROW + DROP) * 40 + AWAY_COL)
split_at:   .byte SPLIT_HOME, SPLIT_AWAY, SPLIT_BELOW
ports_1:    .byte "  JOYSTICK IN EITHER PORT   "
PORTS_W     = * - ports_1
ports_2:    .byte " HOME: PORT 1   AWAY: PORT 2"
.assert * - ports_2 = PORTS_W, error, "ports_2: not PORTS_W"
.assert ports_2 + P_HOME + 1 <= * && ports_2 + P_AWAY + 1 = *, error, "ports_2: the digits"
modes:      .byte "MATCH   "    ; (t_train: MODE_*)
MODE_W      = * - modes
            .byte "TRAINING"
            .byte "LEAGUE  "
            .byte "CONTINUE"
            .byte "NEW     "    ; (the second line's: show_values)
.assert * - modes = MODE_W * 5, error, "modes: not MODE_W each"
.assert MODE_W = 8, error, "modes: 8 letters each (show_values)"
MODE_MATCH  = 0                 ; t_train: a new match,
MODE_TRAIN  = 1                 ;   training,
MODE_LEAGUE = 2                 ;   a new league (cup.s: K_NEW),
MODE_ON     = 3                 ;   the league going on (K_ON),
MODE_SAVED  = 4                 ;   the match saved (K_RESUME) - the
                                ;   last two the first line's MATCH and
                                ;   LEAGUE with the second's CONTINUE
base_of:    .byte MODE_MATCH, MODE_TRAIN, MODE_LEAGUE, MODE_LEAGUE, MODE_MATCH
req_of:     .byte K_TITLE, K_TITLE, K_NEW, K_ON, K_RESUME   ; (title's @go)
ch_first:   .byte 0, 0, MODE_MATCH, 0, 3, 0, 0  ; (k_init: K_CH's order)

        .rodata
; a flag's frame, multicolour, in the cells round it: a line next to the
; flag - corners top left, top, top right, left, right, bottom left,
; bottom, bottom right
frame_chars:
        .byte 0, 0, 0, 0, 0, 0, 0, $03
        .byte 0, 0, 0, 0, 0, 0, 0, $FF
        .byte 0, 0, 0, 0, 0, 0, 0, $C0
        .byte $03, $03, $03, $03, $03, $03, $03, $03
        .byte $C0, $C0, $C0, $C0, $C0, $C0, $C0, $C0
        .byte $03, 0, 0, 0, 0, 0, 0, 0
        .byte $FF, 0, 0, 0, 0, 0, 0, 0
        .byte $C0, 0, 0, 0, 0, 0, 0, 0
        .segment "TITLE"

; the cup: top left, top right, bottom left, bottom right
name:       .byte "SIMPLE SOCCER"
NAME_LEN    = * - name
big_of:     .byte "SIMPLECOR"           ; (mkdata's LOGO_LETTERS)
; a colour each letter, warm to cool round the hues a multicolour screen
; leaves to text (0-7) - the gap's the cup's gold (cup.s: its page)
hue_of:     .byte LOGO_HUES    ; (game.inc)
        .rodata                 ; (lp_dig's, in MAIN: the title had no
digit_of:   .byte "357"         ; byte left for the packed game's end)
        .segment "TITLE"

; the lines: row, column, colour, text, 0 - $FF the end
lines:
        .byte SUB_ROW, 5, $61
        .byte "A FOOTBALL GAME FOR THE PLUS/4", 0
        .byte FIRE_ROW, 9, C_FIRE0
        .byte "PRESS FIRE TO KICK OFF", 0
        .byte CREDIT_ROW, 8, $52        ; (the name's red, below)
        .byte "BY Q4Z1 2026 (& CLAUDE)", 0
        ; the teams' (look: from l_lab, l_away or l_home on, as shown)
l_lab:  .byte LABEL_ROW, LABEL_COL - 2, C_TEXT  ; (8 wide: "PLAYER 1" there
        .byte "  HOME  ", 0                     ; in a league of two, look)
        .byte LABEL_ROW + TEXT_DROP, LABEL_COL - 2, C_TEXT
        .byte "  AWAY  ", 0
l_away: .byte NAME_ROW + TEXT_DROP, NAME_COL - 1, C_TEXT
        .byte "<", 0
        .byte NAME_ROW + TEXT_DROP, NAME_COL + FIELD_W, C_TEXT
        .byte ">", 0
        .byte FLAG_ROW + FLAG_H, 19, C_DIM      ; (between the flags)
        .byte "VS", 0
l_home: .byte NAME_ROW, NAME_COL - 1, C_TEXT
        .byte "<", 0
        .byte NAME_ROW, NAME_COL + FIELD_W, C_TEXT
        .byte ">", 0
        .byte $FF
l_sel:  .byte <l_home, <l_lab, <l_away  ; (look: t_shown * 2 + t_lab - 1)
l_selh: .byte >l_home, >l_lab, >l_away

row_lo:
        .repeat 25, I
        .byte <(TCODE + I * 40)
        .endrepeat
row_hi:
        .repeat 25, I
        .byte >(TCODE + I * 40)
        .endrepeat

t_col:      .byte 0
t_code:     .byte 0
t_was:      .byte 0             ; the stick as it was
t_new:      .byte 0             ; what is pushed that was not
t_tick:     .byte 0
t_x:        .byte 0             ; (draw_team's, draw_names')
t_f:        .byte 0
t_m:        .byte 0             ; (new_code's: a pattern's mask)
t_c:        .byte 0
t_i:        .byte 0
t_n:        .byte 0
t_ccol:     .byte 0
t_bank:     .byte 0, 0          ; each side's set of codes shown
t_page:     .byte 0             ; the four lines' page: 0 the first
t_modes:    .byte 0             ; the last mode there is to choose (k_init)
alt_of:     .byte MODE_MATCH, MODE_TRAIN, MODE_LEAGUE   ; each mode's
                                ; CONTINUE if there is one (k_init: a match
                                ; saved, the league going on), else itself
t_gv:       .byte 0             ; show_values': the second line's columns
                                ; hidden - none, the note's, all (show_rows)
t_shown:    .byte 1             ; look's: 1 the away team shown, 0 not
t_lab:      .byte 0             ;   1 "PLAYER 1" / "2", 0 "HOME" / "AWAY"
t_last:     .byte ROWS - 1      ;   the last line to choose
t_2nd:      .byte FLAG_RED, FLAG_RED, FLAG_RED  ; $FF17 while each side's
                                ; flag is drawn (commit), and below them
t_nb:       .byte 0             ; (prep's: the set it fills,
t_k2:       .byte 0             ; that set's place in code_*)
t_pend:     .byte 0             ; a side's flag ready, 1 + side; 0 none

; chosen: the title's choices to the match - its length, one player or
; two, a match or training, the teams' shirts
chosen:
        ldx t_sel
        lda frames_of,x
        sta min_frames
        lda t_two
        sta two
        ldy #0                  ; (training: MODE_TRAIN only)
        lda t_train
        cmp #MODE_TRAIN
        bne :+
        iny
:       sty train
        tya                     ; (a match: the teams come on - play.s
        eor #1                  ; walk_on; a test's, skip: not)
        sta enter
        jsr skills
        jsr formations
        jmp kits

; formations: each team's formation chosen (RANDOM: one of the ten, as
; the beam has it) copied from lib_* into its part of play.s's tac_*
formations:
        ldx #1
@team:  stx t_x
        lda t_form,x
        cmp #FORMS - 1
        bcc :+
@rnd:   lda $FF1E               ; (RANDOM: any of the others)
        and #15
        cmp #FORMS - 1
        bcs @rnd
:       sta t_c                 ; its place in lib_ix: * 22
        asl a
        sta t_f
        asl a
        asl a
        adc t_f
        adc t_c
        asl a
        sta t_f
        lda team22,x            ; its team's in tac_*
        tax
        lda #22
        sta t_i
@copy:  ldy t_f                 ; (each player's area)
        lda lib_ix,y
        tay
        lda lib_x0l,y
        sta tac_x0l,x
        lda lib_xs,y
        sta tac_xs,x
        lda lib_y0l,y
        sta tac_y0l,x
        lda lib_ys,y
        sta tac_ys,x
        lda lib_hh,y            ; (the high bytes: x's in bits 0-1, y's in
        pha                     ; 2-3)
        and #3
        sta tac_x0h,x
        pla
        lsr a
        lsr a
        sta tac_y0h,x
        inc t_f
        inx
        dec t_i
        bne @copy
        ldx t_x
        dex
        bpl @team
        rts

; first: X the first line the stick may be on - the mode's under CONTINUE
; (the length and the players are the saved match's or the league's:
; lp_dig), else the length's; Z set if it is on it
first:  ldx #0
        lda t_train
        cmp #MODE_ON            ; (MODE_ON, MODE_SAVED)
        bcc :+
        ldx #2
:       cpx t_row
        rts

; hole: Z set if t_row is a line not to be on - the second page's empty
; ones (MODE_ROW's, GAME_ROW's; in a league of one PLAYERS_ROW's too,
; m_set), the first page's second line while it is hidden (show_values:
; nothing to continue)
hole:
        lda t_row
        ldx t_page
        bne :+
        cmp #GAME_ROW - LEN_ROW
        bne @rts
        lda t_gv
        cmp #MENU_W
@rts:   rts
:       cmp #1                  ; (the away team's formation: not in a
        bne :+                  ; league of one, m_set)
        ldx t_shown
        rts
:       and #$FE
        cmp #2
        rts

        .segment "TITLELO"
; change: the choice on line X a step left (A 0) or right; carry set if a
; team changed (its shirts worked out anew)
change:
        cpx #MENU_N
        bcc :+
        jmp @team
:
        ldy t_page
        bne @page2
        cpx #4
        beq @to2
        cpx #1
        beq @players
        bcs @more
        tay                     ; the length: 3, 5, 7 minutes
        beq :+
        lda t_sel
        cmp #2
        beq @done
        inc t_sel
        clc
        rts
:       lda t_sel
        beq @done
        dec t_sel
@done:  clc
        rts
@players:
        tay                     ; one player, two
        beq :+
        lda #1
:       sta t_two
        clc
        rts
@more:  ldy t_train             ; (the mode its first line's)
        cpx #2
        bne @game
        ldx base_of,y           ; a match, training, the league (k_init:
        tay                     ; what there is) - each one's CONTINUE
        beq :+                  ; if it has one
        cpx t_modes
        bcs @done
        inx
        bne @alt
:       dex
        bmi @done
@alt:   lda alt_of,x
@set:   sta t_train
        clc
        rts
@game:  ldx base_of,y           ; the second line: CONTINUE, NEW - the
        lda alt_of,x            ; mode's CONTINUE or itself (k_init;
        cmp t_train             ; hidden if it has none: hole)
        bne @set
        txa
        bcs @set
@to2:   tay                     ; TEAM SETTINGS: right, the second page
        beq @done
        lda #1
@page:  sta t_page
        jsr draw_menu
        clc
        rts
@page2: cpx #4                  ; MAIN SETTINGS: left, the first page
        bne @form
        tay
        bne @done
        tya
        beq @page
@form:  tay                     ; a team's formation: the one before or
        beq :+                  ; after
        lda t_form,x
        cmp #FORMS - 1
        beq @done
        inc t_form,x
        clc
        rts
:       lda t_form,x
        beq @done
        dec t_form,x
        clc
        rts
@team:  sta t_c                 ; a team: the one before or after, round
        txa                     ; the list - not the other side's
        sec
        sbc #MENU_N
        tax
@step:  lda t_c
        beq @prev
        inc t_team,x
        lda t_team,x
        cmp #TEAMS
        bcc @other
        lda #0
        sta t_team,x
        beq @other
@prev:  dec t_team,x
        bpl @other
        lda #TEAMS - 1
        sta t_team,x
@other: txa                     ; (on the other side's: past it - in a
        eor #1                  ; league of one, where it is not shown,
        tay                     ; the other side's on instead, cup.s
        lda t_team,x            ; draws the league's others anew)
        cmp t_team,y
        bne @kits
        lda t_shown
        bne @step
        tya
        tax
        bpl @step
@kits:  jsr own_form              ; (its formation the team's own)
        jsr kits
        sec
        rts

        .segment "TITLE"

; own_form: side X's formation the one its team has in Sensible Soccer
; (teams: the level's byte, 16 times it). Keeps X.
own_form:
        stx t_i
        lda t_team,x
        tax
        jsr rec
        ldy #REC_LEVEL
        lda (t_ptr),y
        lsr a
        lsr a
        lsr a
        lsr a
        ldx t_i
        sta t_form,x
        rts

; kits: the shirts the teams play in - the home team its own, the away
; team the first of its own, its second, white, red and dark blue that is
; not like the home team's (alike) - and the colour each joystick's
; player flickers to: his own a shade lighter or darker (kit)
kits:
        ldx t_team
        jsr rec
        ldy #0
        lda (t_ptr),y
        sta t_k                 ; (the home team's)
        ldx t_team + 1
        jsr rec
        ldy #0
        lda (t_ptr),y           ; its own, its second
        sta t_alt
        iny
        lda (t_ptr),y
        sta t_alt + 1
        ldy #0
:       lda t_alt,y
        jsr alike
        bne @set
        iny
        cpy #4
        bne :-                  ; (dark blue the last: never like a home
@set:   lda t_alt,y             ; shirt white and red are both like)
        ldx #1
        jsr kit
        lda t_k
        ldx #0
kit:    pha                     ; team X in shirt A (hires: luminance, hue)
        ora #$08                ; (multicolour)
        sta team_col,x
        pla
        cmp #$40                ; flickering: light, $30 darker; dark, $40
        bcs :+                  ; lighter - a dark green as light as the
        adc #$40                ; grass ($45) lighter still
        cmp #$55
        bne :++
        lda #$65
        bne :++
:       sbc #$30
:       ora #$08
        sta team_flk,x
        rts

; alike: Z clear if shirt A looks unlike the home team's (t_k) - not the
; same colour, nor as light within one shade. Keeps Y.
alike:
        sta t_c
        eor t_k
        and #7
        beq @no
        lda t_c                 ; |luminance - luminance| > 1
        lsr a
        lsr a
        lsr a
        lsr a
        sta t_c
        lda t_k
        lsr a
        lsr a
        lsr a
        lsr a
        sec
        sbc t_c
        bcs :+
        eor #$FF
        adc #1
:       cmp #2
        bcs @yes
@no:    lda #0
        rts
@yes:   lda #1
        rts

; rec: t_ptr = team X's record (teams: each as long as its name - a
; fixed 13 letters were 121 bytes more). Keeps X.
rec:    txa
        pha
        lda #<teams
        sta t_ptr
        lda #>teams
        sta t_ptr + 1
@next:  dex
        bmi @done
        ldy #REC_NAME
        lda (t_ptr),y
        clc
        adc #REC_NAME + 1
        adc t_ptr
        sta t_ptr
        bcc @next
        inc t_ptr + 1
        bcs @next
@done:  pla
        tax
        rts

; skills: each player's pace and each keeper (runs, keeps): as Sensible
; Soccer has them for the team's level and stars
skills:
        ldx #1                  ; the away team, then the home team
@side:  stx t_n
        lda t_team,x
        tax
        jsr rec
        jsr runs
        jsr keeps
        ldx t_n
        dex
        bpl @side
        rts

; runs: side t_n's pace (skills; t_ptr its record) and how fast its
; others go to their places (play.s jog_*: Sensible Soccer's c144dc - a
; computer's 1572 - 164 * level, a player's 1024 - but levels 7 and 8 as
; level 6, 588: at 260 a weak team crept to its places at a free kick and
; off at full time, said Luca; faster for all, the computer's wall and
; marking got every corner of yours)
JOG_MAXL    = 6
runs:
        ldy #REC_LEVEL
        lda (t_ptr),y
        and #$0F
        sta t_c                 ; (the level)
        ldx t_n
        lda #<1024
        sta jog_lo,x
        lda #>1024
        sta jog_hi,x
        lda t_two               ; two players: 120 either
        beq :+
        lda #120
        bne @put
:       lda #112                ; a player's: 112
        cpx #0                  ; (side 0: the joystick's)
        beq @put
        lda #<1572              ; the computer's places
        sta jog_lo,x
        lda #>1572
        sta jog_hi,x
        ldy t_c
        cpy #JOG_MAXL + 1
        bcc :+
        ldy #JOG_MAXL
:       lda jog_lo,x
        sec
        sbc #164
        sta jog_lo,x
        bcs :+
        dec jog_hi,x
:       dey
        bne :--
        lda #200                ; and pace
        ldy t_c
        sec
:       sbc #23
        dey
        bne :-
@put:   sta t_f
        ldy #REC_STARS          ; (its stars, a bit each, the keeper's
        lda (t_ptr),y           ; first: t_i, t_k)
        sta t_i
        iny
        lda (t_ptr),y
        sta t_k
        txa                     ; (pace: skill 0, side * 11 on)
        beq :+
        lda #11
:       tax
        ldy #11
@one:   lsr t_k                 ; (at the ball: 15 less the level, a
        ror t_i                 ; star one more, 7-15 - play.s duel; the
        php                     ; level 1 the best)
        lda t_c
        eor #$0F
        adc #0
        sta sk_duel,x
        plp                     ; a star 64 more
        lda t_f
        bcc :+
        adc #64 - 1             ; (carry set)
:       sta sk,x
        inx
        dey
        bne @one
        rts

; keeps: side t_n's keeper as Sensible Soccer's (c12d26, play.s kp_*):
; by his team's level - a star a level better - going for the ball
; at 1056 - 32 * level, edging across at 272 - 16 * level, guessing 0-7
; or else level - 1; a player's team's as level 4 but guessing 4 (two
; players': 3, 2) - its star keeper guessing his own but 0-5
keeps:
        ldx t_n
        ldy #REC_STARS
        lda (t_ptr),y           ; (the keeper's a star: bit 0, to bit 7)
        lsr a
        ror a
        and #$80
        sta t_i
        lda #8
        sta kp_dn,x
        lda t_two
        bne @two
        cpx #0                  ; (side 0: the joystick's)
        bne @cpu
        lda #4
        tay
        bne @hum
@two:   lda #3
        ldy #2
@hum:   bit t_i
        bpl @set
        pha
        lda #6
        sta kp_dn,x
        pla
        bne @set
@cpu:   lda t_c                 ; (the level)
        bit t_i
        bpl :+
        cmp #2
        bcc :+
        sbc #1                  ; (carry set)
:       tay
        dey
@set:   sta t_f
        tya
        sta kp_dv,x
        ldy t_f
        lda #<1056
        sta kp_gl,x
        lda #>1056
        sta kp_gh,x
        lda #<272
        sta kp_sl,x
        lda #>272
        sta kp_sh,x
@lv:    lda kp_gl,x
        sec
        sbc #32
        sta kp_gl,x
        bcs :+
        dec kp_gh,x
:       lda kp_sl,x
        sec
        sbc #16
        sta kp_sl,x
        bcs :+
        dec kp_sh,x
:       dey
        bne @lv
        rts

; ---- what the title keeps in the program ------------------------------------

; the choices, kept from match to match (game.inc K_CH, resident.s)
t_sel       = K_CH              ; the length chosen: 3, 5, 7 minutes
t_two       = K_CH + 1          ; 1: two players
t_train     = K_CH + 2          ; the mode: MODE_*
t_team      = K_CH + 3          ; the teams chosen (2)
t_form      = K_CH + 5          ; each team's formation (form_names) (2)

        .bss
t_row:      .res 1              ; the line the stick is on: 0 length, 1 players,
                                ; 2 mode, 3 the home team, 4 the away team
t_k:        .res 1              ; (kits')


        .segment "TITLE"        ; (the title's only: gone with it)
frames_of:  .byte 100, 167, 233         ; frames to a minute: 3, 5, 7 minutes
t_alt:      .byte 0, 0, $71, $42, $26   ; (kits': the away team's own two,
                                        ; then white, red, dark blue)

; The teams: a name, its shirt and its second, as the TED's colours
; (luminance * 16 + hue, the hue 0-7: multicolour cells have no more),
; its level, 1-8 (1 the best) - as Sensible Soccer makes them, its teams
; ranked and cut into eight bands alike, but by FIFA's ranking of November
; 2026 (Luca: 1992's look odd today), five teams a band - and its stars
; there, of the eleven (a bit each, the keeper bit 0; c107d4) - the stars
; in bit 7 of the name's characters; teams it has not, the stars most
; often: the keeper, 8 and 10.
; Last its formation there (form_names; in the level's byte, 16 times
; it), where it is not 4-4-2 - for teams it has not, one as they have
; played of late (Luca: something different, not too exotic).
; Their flags: data/flags.txt, in this order (tools/mkflags.py reads it).
F_541       = 1
F_451       = 2
F_532       = 3
F_352       = 4
F_433       = 5
F_343       = 6
F_334       = 7
.macro  team name, home, away, level, stars, form
.ifblank form
        .byte home, away, level
.else
        .byte home, away, level | form << 4
.endif
        .word stars
        .byte .strlen(name)
.repeat .strlen(name), I
        .byte .strat(name, I)
.endrepeat
T_COUNT .set T_COUNT + 1
.endmacro
T_COUNT .set 0
WHITE       = $71
RED         = $42
DARK_RED    = $22
ORANGE      = $62               ; (a light red: there is no orange)
YELLOW      = $67
SKY         = $53               ; (cyan)
LIGHT_SKY   = $63
BLUE        = $46
DARK_BLUE   = $26
GREEN       = $15               ; (dark: the grass is green)
teams:
        team "ARGENTINA", SKY, DARK_BLUE, 1, %10001000001
        team "AUSTRALIA", YELLOW, GREEN, 6, %01010000001, F_433     ; (not in it: ours)
        team "AUSTRIA", RED, WHITE, 5, %01010000001     ; (the stars ours)
        team "BELGIUM", RED, YELLOW, 2, %01010000001
        team "BRAZIL", YELLOW, BLUE, 2, %11000000010
        team "CAMEROON", GREEN, YELLOW, 7, %11000000001
        team "CANADA", RED, WHITE, 5, %01010000001     ; (not in it: ours)
        team "CHILE", RED, WHITE, 8, %01010000001, F_334     ; (not in it: ours)
        team "CHINA", RED, WHITE, 8, %01010000001, F_451     ; (not in it: ours)
        team "COLOMBIA", YELLOW, DARK_BLUE, 2, %10010100000
        team "CROATIA", RED, DARK_BLUE, 3, %00011010000
        team "DENMARK", RED, WHITE, 5, %11000000001, F_532
        team "EGYPT", RED, WHITE, 5, %01010000001, F_433     ; (not in it: ours)
        team "ENGLAND", WHITE, RED, 1, %00110100000
        team "FRANCE", DARK_BLUE, WHITE, 1, %10000000100, F_532
        team "GERMANY", WHITE, RED, 3, %01010000010, F_352
        team "GHANA", WHITE, RED, 8, %01010000001     ; (not in it: ours)
        team "HUNGARY", RED, WHITE, 7, %10010100000, F_532
        team "IRAN", WHITE, RED, 5, %01010000001, F_451     ; (not in it: ours)
        team "ITALY", BLUE, WHITE, 3, %01000011000
        team "JAPAN", DARK_BLUE, WHITE, 4, %01010000001, F_343     ; (not in it: ours)
        team "MEXICO", GREEN, WHITE, 3, %01001000001
        team "MOROCCO", RED, GREEN, 1, %00110001000
        team "NETHERLANDS", ORANGE, WHITE, 2, %01000001100, F_352
        team "NEW ZEALAND", WHITE, DARK_BLUE, 8, %01010000001, F_532     ; (not in it: ours)
        team "NIGERIA", GREEN, WHITE, 6, %01000100010
        team "NORWAY", RED, WHITE, 4, %01010000001     ; (the stars ours)
        team "POLAND", WHITE, RED, 7, %11100000000, F_352
        team "PORTUGAL", DARK_RED, WHITE, 2, %01100000001
        team "SAUDI ARABIA", WHITE, GREEN, 8, %00010000110
        team "SCOTLAND", DARK_BLUE, YELLOW, 7, %01110000000
        team "SENEGAL", WHITE, GREEN, 4, %01010000001, F_433     ; (not in it: ours)
        team "SOUTH KOREA", RED, WHITE, 6, %01010000001
        team "SPAIN", RED, DARK_BLUE, 1, %01000000101, F_541
        team "SWEDEN", YELLOW, DARK_BLUE, 6, %11001000000
        team "SWITZERLAND", RED, WHITE, 3, %01010000001     ; (the stars ours)
        team "UKRAINE", YELLOW, BLUE, 6, %01010000001     ; (the stars ours)
        team "URUGUAY", LIGHT_SKY, WHITE, 4, %01010000001     ; (not in it: ours)
        team "USA", WHITE, DARK_BLUE, 4, %01100000001, F_532
        team "WALES", RED, WHITE, 7, %01010000001, F_532     ; (the stars ours)
TEAMS       = T_COUNT
TEAMS_N     = TEAMS             ; (cup.s: the league's)
.assert TEAMS <= 64, error, "teams: cup.s picks them from 64"
