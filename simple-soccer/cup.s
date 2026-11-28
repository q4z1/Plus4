; cup.s - the way back from a match, and the league: its page between
; its matches
;
; The match has the whole of the memory; after it, the title (title.s)
; and its flags come back from the disk. k_go (resident.s) loads the
; file "cup" to CUP ($E200) and starts it, the ROM out, no interrupt,
; "LOADING ..." on the screen - the ROM's characters, the colours at $0800
; and the codes at $0C00. That is the loading screen (below): it loads
; the flags, the rest of this (the file "pages") and the title, and then
; (K_REQ):
;
;   K_TITLE   starts the game again: its title, the choices as they were
;   K_NEW     a new league (title.s, LEAGUE): the players' teams (one or
;             two) and six or seven the computer plays, at random; saved,
;             the page
;   K_ON      the league going on (CONTINUE): the page
;   K_PLAYED  a league's match just played: its result in the league; once
;             the players have played all theirs of the matchday, the
;             computer's others worked out; saved, the page
;
; The page: the matchday's results, the table, the next match (or the
; league's winner) - and with the stick: the next match, or back to the
; title. A match is chosen in K_CH as the title's choices are, with
; K_REQ K_PLAYED: the title kicks off at once (title.s). K_QUIT (a match
; left from its pause, pause.s): the title, no winner's page. K_SAVE: so,
; the match saved first ("match": m_save); K_RESUME: it back (m_load), the
; title kicks off at once, the game takes it up.
;
; The league (L_BLOCK, game.inc): eight teams, each against each once,
; seven matchdays of four matches (sched_a, sched_b: Berger's circle,
; the players' first in each matchday, the two players' against each
; other the last). The players are teams 0 and 1 (the second only with
; two players). In a match with a player the lower team is the cyan one,
; the joystick's (title.s: side 0) - the player's, and with two the first
; player's. The computer's matches: six chances each side, each going in
; 6 in 32 times, 2 in 32 more for each level the other side is worse
; (Sensible Soccer's levels, title.s teams) - 1 to 15 in 32.
;
; The disk keeps the league in the file "league" (the boot loads it,
; boot.s): saved after each change - by the fast loader into the file as
; it is, read back and compared (as trainschedule saves its best scores);
; else the KERNAL's way, scratched and saved anew, by code at $0400 (the
; ROM in: CUPLOW). The fast loader's Plus/4 half has no saving (no room):
; its half of that is here.

        .include "game.inc"
        .include "flags.inc"    ; (FLAGS: tools/mkflags.py)
        .include "resident.inc" ; (RES_LOAD, RES_NM, RES_DST: build.sh)

        .import score, start, teams, TEAMS_N, joy_read, joy
        .import t_hook1, t_hook2, draw_menu, draw_lines, lines, look, l_lab, t_shown
        .importzp t_ptr, t_s, t_d
        .importzp T_LEN_ROW, T_MODE_ROW, T_FIRE_ROW, T_NAME_ROW, T_NAME_COL, T_FIELD_W
        .importzp T_LABEL_ROW, T_LABEL_COL, T_DROP, T_VS_ROW, T_MORE_ROW
        .importzp T_PORTS_ROW, T_CREDIT_ROW, T_SUB_ROW, T_LOGO_ROW, T_LOGO_COL
        .import __WIN_LOAD__, __WIN_RUN__, __WIN_SIZE__
        .import __CUPLOW_LOAD__, __CUPLOW_RUN__, __CUPLOW_SIZE__
        .import __LDLOW_LOAD__, __LDLOW_RUN__, __LDLOW_SIZE__
        .import __CUPBSS_RUN__, __CUPBSS_SIZE__, __LDRUN_RUN__, __CUP_RUN__, CUP_MAIN
        .import __LDHI_LOAD__, __LDHI_RUN__, __LDHI_SIZE__

        .repeat 256, I          ; (text as it is, ASCII: put makes screen
        .charmap I, I           ; codes of it)
        .endrepeat

TITLE_AT    = $B800             ; the title's file (build.sh: "title"; its
                                ; TITLELO over the save's place: m_save
                                ; before it is unpacked)
REC_LEVEL   = 2                 ; title.s: a team's record - its shirts, its
REC_NAME    = 5                 ; level (1 the best; 16 times its formation
                                ; added), its stars, its name's length, its
                                ; name
COLR        = $0800             ; the screen (as k_go has made it)
CODES       = $0C00
PFONT       = $E000             ; the page's characters: the title's font
                                ; (the flags' file's end) as it lies there -
                                ; "D" on at 0, the name's big letters at 28 -
                                ; and " " to "C" copied after it, at 64 (WIN
                                ; over 100 on, unused, when the page goes)
P_LOW       = 'D'               ; (title.s code - this = ours; below it: 64 on)
.assert (FLAGS_FONT & 7) = 0 && FLAGS_END = PFONT + $200, error, "cup.s: the flags' font is not at PFONT"
.assert (PFONT - (FLAGS_FONT - $100)) / 8 = P_LOW, error, "cup.s: the page's codes"
CHECK       = $0600             ; the file read back; KERNAL's saving from
                                ; here (the ROM in: not from L_BLOCK)
CHANCES     = 6                 ; the computer's matches

C_HEAD      = $77               ; yellow
C_TEXT      = $71               ; white
C_DIM       = $41               ; grey
C_P1        = $77               ; the first player's team: yellow
C_P2        = $53               ; the second's: cyan

; the zero page: the KERNAL's own leaves these alone
c_ptr       = $D0               ; put's place on the screen
c_col       = $D2               ; its colour
c_txt       = $D3               ; text's
c_tmp       = $D5
wl_p        = c_ptr             ; (win_*: the list's end so far)

; the page's rows (the name at the top, as on the title)
ROW_DAY     = 4                 ; "LEAGUE - MATCHDAY ..."
ROW_RES     = 5                 ; the matchday's four
ROW_TAB     = 10                ; the table's head, its eight below
ROW_NEXT    = 20
ROW_DISK    = 21
ROW_MENU    = 23                ; the choices, two rows (three: from 22)

        .segment "CUPHDR"
        .addr CUP               ; (the file's load address)

; ---- the loading screen, while the rest comes back -------------------------
;
; Two files. k_go (resident.s) loads the small one, "cup", to CUP and
; starts it: the loading screen - the boot's (boot.s): the name, a
; football turning, "LOADING" and its dots - which then loads the flags
; (the name's characters: the title's font, so the name comes with them),
; the rest of this, "pages" (the league's page, the winner's: CUP_MAIN
; on), and the title; then goes on there (cup_go). "LOADING" is the ROM's
; letters at k_go's place: the screen only gains the rest.
;
; "cup" lies where only the start and the loading are: CUPPRE (the
; start) where the loading screen's characters go (codes 64 to 81, the
; page's 64 on), LDRUN past WIN's place's end, up to CUP_MAIN (with half
; the ball's pictures) - the page's characters and the winner's page (WIN)
; go over both later - and above that the low parts' load images (CUPLOW,
; LDLOW), which "pages" loads over once
; they are copied. The ball and the dots turn on the raster interrupt:
; through $FFFE with the ROM out, through the KERNAL's $0314 while it
; loads (its page 3 then the KERNAL's: kstub's reset).

        .segment "CUPPRE"

cup:    ldx #$FF
        txs
        cld
        stx $FF0D               ; (the TED's cursor off the screen: the
        lda #3                  ; KERNAL's IOINIT puts it at the top)
        sta $FF0C
        lda TED_LINE            ; (the dice: from the beam and the timer)
        eor $FF02
        ora #1
        sta seed
        lda #0
        sta seed + 1
        lda #$10                ; multicolour (only the ball's cells, on
        ora TED_CTRL2           ; the loading screen: k_go's - or
        sta TED_CTRL2           ; IOINIT's - hires text so far)
        ldx #<__CUPLOW_SIZE__   ; the files' names and the KERNAL's way
:       lda __CUPLOW_LOAD__ - 1,x   ; low (CUPLOW)
        sta __CUPLOW_RUN__ - 1,x
        dex
        bne :-
        ldx #0                  ; and the loading screen's low part
:       lda __LDLOW_LOAD__,x
        sta __LDLOW_RUN__,x
        inx
        bne :-
        ldx #<__LDLOW_SIZE__
:       lda __LDLOW_LOAD__ + $FF,x
        sta __LDLOW_RUN__ + $FF,x
        dex
        bne :-
        jmp ld_go
        .include "spinpack.inc" ; (tools/mkspinner.py: the ball's first
                                ; picture - ld_go copies it up, just over
                                ; itself, before ld_rom writes here)
.assert spin_first <= LD_FONT + (LD_BALL - 64) * 8, error, "cup.s: spin_first above where ld_go copies it (downwards)"
.assert logo >= PFONT + 100 * 8, error, "cup.s: logo under the page's characters"
.assert cup = CUP, error, "cup.s: CUP (game.inc) is not CUP_AT (simple-soccer.cfg)"
.assert __LDRUN_RUN__ >= LD_END, error, "cup.s: LDRUN under the loading screen's characters"
.assert __WIN_RUN__ + __WIN_SIZE__ <= __CUP_RUN__, error, "cup.s: CUP_MAIN in WIN's place"
.assert __CUPLOW_SIZE__ < $100, error, "CUPLOW: copied as up to 255 bytes"
.assert __LDLOW_SIZE__ > $100 && __LDLOW_SIZE__ < $200, error, "LDLOW: copied as 257 to 511 bytes"
.assert __CUPBSS_SIZE__ > 0 && __CUPBSS_SIZE__ < $100, error, "CUPBSS: cleared as up to 255 bytes"

; the loading screen's characters: over the start, at the page's 64 on
LD_FONT     = PFONT + 64 * 8
LD_BLANK    = 64                ; (as the page's " ")
LD_DOT      = 65
LD_LETTERS  = 66                ; "LOADING", the ROM's
LD_BALL     = 73                ; the ball's nine
LD_END      = LD_FONT + (LD_BALL + 9 - 64) * 8
LOAD_AT     = 16 * 40 + 15      ; "LOADING..." (k_go's, the boot's)
DOTS        = COLR + LOAD_AT + 7
SPIN_ROW    = 11                ; the ball (the boot's)
SPIN_COL    = 18
LD_VBL      = 204               ; the interrupt: below the text
KIRQEND     = $FCBE             ; the KERNAL's interrupt's end: Y, X, A
KIRQ        = $0314             ; (its way on, while the ROM is in)

        .segment "LDLOW"        ; (run low: the ROM in; and room)

; ld_rom: "LOADING" from the ROM's characters to LD_LETTERS on - and
; the ROM's first 64 to PFONT: k_go's screen from the RAM as it is, its
; codes changed to the loading screen's then with nothing seen (Luca: a
; flash as the ball came - the screen was off while they changed)
ld_rom: sta $FF3E
        ldx #0
:       lda $D000,x
        sta PFONT,x
        lda $D100,x
        sta PFONT + $100,x
        inx
        bne :-
        ldx #7 * 8 - 1
:       txa
        lsr a
        lsr a
        lsr a
        tay
        txa
        and #7
        ora ld_off,y
        tay
        lda $D000,y
        sta LD_FONT + (LD_LETTERS - 64) * 8,x
        dex
        bpl :-
        sta $FF3F
        rts
ld_off: .byte 12 * 8, 15 * 8, 1 * 8, 4 * 8, 9 * 8, 14 * 8, 7 * 8
.assert CHECK + L_LEN <= ld_off, error, "cup.s: the league read back (CHECK) over the ball's interrupt"

; ld_irq_rom: the interrupt while the KERNAL loads (through its $0314):
; the RAM in for a moment
ld_irq_rom:
        sta $FF3F
        jsr ld_tick
        sta $FF3E
        jmp KIRQEND

; the interrupt: every 4 frames the dots a step and the ball a picture
ld_irq: pha
        txa
        pha
        tya
        pha
        jsr ld_tick
        pla
        tay
        pla
        tax
        pla
        rti
ld_tick:
        lda TED_IRQ
        sta TED_IRQ
        inc ld_f
        lda ld_f
        and #3
        bne @out
        jsr dots
        ldx ld_k
        inx
        cpx #SPIN_FRAMES
        bcc :+
        ldx #0
:       stx ld_k
        lda ld_vlo,x
        sta @from + 1
        lda ld_vhi,x
        sta @from + 2
        ldx #SPIN_VARY - 1
@from:  lda $FFFF,x
        ldy spin_at,x
        sta LD_FONT + (LD_BALL - 64) * 8,y
        dex
        bpl @from
@out:   rts

ld_glyph:   .byte 0, 0, 0, 0, 0, 0, 0, 0
            .byte 0, 0, 0, 0, 0, $18, $18, 0        ; (the ROM's ".")
        .include "spinvary.inc" ; (tools/mkspinner.py: the first
                                ; SPIN_LOW pictures)

        .segment "LDRUN"

; ld_go: the screen, the interrupt; the flags and the name, the rest of
; this, the title; then what K_REQ says
ld_go:  ldx #71                 ; the ball's first picture (from just
:       lda spin_first,x        ; below: downwards)
        sta LD_FONT + (LD_BALL - 64) * 8,x
        dex
        bpl :-
        ldx #0                  ; the loading and unpacking (LDHI: two
:       lda __LDHI_LOAD__,x     ; pages, whatever is past it too)
        sta __LDHI_RUN__,x
        lda __LDHI_LOAD__ + $100,x
        sta __LDHI_RUN__ + $100,x
        inx
        bne :-
        jsr ld_rom
        ldx #15                 ; the blank and the dot
:       lda ld_glyph,x
        sta LD_FONT,x
        dex
        bpl :-
:       lda TED_LINE            ; below the picture: the characters
        cmp #210                ; from the RAM, at PFONT - k_go's look
        bne :-                  ; the same there - and the ball's
        lda #0                  ; pentagons black (in the border: no
        sta TED_COL1            ; snow)
        lda TED_BMBASE
        and #$FB
        sta TED_BMBASE
        lda #>PFONT
        sta TED_CHBASE
        ldx #250                ; the codes the loading screen's, the
        lda #LD_BLANK           ; same to see
:       sta CODES - 1,x
        sta CODES + 249,x
        sta CODES + 499,x
        sta CODES + 749,x
        dex
        bne :-
        ldx #6                  ; "LOADING" (its colours: k_go's)
:       txa
        clc
        adc #LD_LETTERS
        sta CODES + LOAD_AT,x
        dex
        bpl :-
        lda #LD_DOT
        sta CODES + LOAD_AT + 7
        sta CODES + LOAD_AT + 8
        sta CODES + LOAD_AT + 9
        ldx #8                  ; the ball, white, multicolour (the
:       txa                     ; only cells so)
        clc
        adc #LD_BALL
        ldy ld_cell,x
        sta CODES + SPIN_ROW * 40 + SPIN_COL,y
        lda #$79
        sta COLR + SPIN_ROW * 40 + SPIN_COL,y
        dex
        bpl :-
        jsr dots
        lda $FFFE               ; the interrupt (its vector as it was
        sta ld_vec              ; kept)
        lda $FFFF
        sta ld_vec + 1
        lda #<ld_irq
        sta $FFFE
        lda #>ld_irq
        sta $FFFF
        lda K_FAST              ; (the KERNAL's way: through its $0314
        bne :+                  ; too - the fast loader's page 3 else)
        lda #<ld_irq_rom
        sta KIRQ
        lda #>ld_irq_rom
        sta KIRQ + 1
:       lda #LD_VBL
        sta TED_RCMP
        lda #$02                ; the raster's, line < 256
        sta TED_IRQEN
        lda TED_IRQ
        sta TED_IRQ
        cli
        lda #<FLAGS             ; the flags, the name; the rest, the title
        ldx #>FLAGS             ; - all three packed (unpack.inc)
        ldy #<n_flags
        jsr dunpack
        jsr logo
        lda #<CUP_MAIN
        ldx #>CUP_MAIN
        ldy #<n_pages
        jsr dunpack
        lda K_REQ               ; a match saved: while the ball still
        cmp #K_SAVE             ; turns (Luca: it stood still the while) -
        bne :+                  ; before the title, which goes over the
        jsr m_save              ; save's place (TITLELO); its pictures in
:       lda #<UNP_AT            ; LDLOW, under CUPBSS, which cup_go clears
        ldx #>UNP_AT            ; - the title over itself: moved up to end
                                ; at FLAGS first
        ldy #<n_title
        jsr dload
        jsr mv_up
        lda #<TITLE_AT
        sta z:unp_dst
        lda #>TITLE_AT
        sta z:unp_dst + 1
        lda z:mv_to
        ldx z:mv_to + 1
        jsr unpack
        lda K_REQ               ; a match taken up: over the title's
        cmp #K_RESUME           ; TITLELO, not wanted for it (K_RESUME,
        bcc :+                  ; K_LRESUME)
        jsr m_load
:       sei                     ; the interrupt off again, its vector back
        lda #0
        sta TED_IRQEN
        lda TED_IRQ
        sta TED_IRQ
        lda ld_vec
        sta $FFFE
        lda ld_vec + 1
        sta $FFFF
        jmp cup_go

; (Loading and unpacking: LDHI, at $F800 - the match's variables, cleared
; when the game starts again; but not the score, which the league takes -
; ld_go copies it there, cup_go clears it again)
        .segment "LDHI"

        .include "unpack.inc"   ; (unpack, at UNP_ZP: mv_from, mv_to
mv_from     = UNP_ZP            ; are done with before it starts)
mv_to       = UNP_ZP + 2
.assert __LDHI_SIZE__ <= $200, error, "cup.s: LDHI over two pages"
.assert __LDHI_RUN__ + $200 <= score, error, "cup.s: LDHI over the score"

; dunpack: the file named at Y, packed, to A/X: loaded to UNP_AT, unpacked
dunpack:
        sta unp_dst
        stx unp_dst + 1
        lda #<UNP_AT
        ldx #>UNP_AT
        jsr dload
        lda #<UNP_AT
        ldx #>UNP_AT
        jmp unpack

; dload: to A/X the file named at Y (in CUPLOW, low for the KERNAL: its
; name 0-terminated); till it works, the border red. Its end in A/X.
; (m_load's too, after the loading: LDHI still there then)
dload:  sta dl_lo
        stx dl_hi
        sty dl_name
        lda #>__CUPLOW_RUN__
        sta dl_name + 1
@again: lda K_FAST
        beq @kernal
        lda dl_name
        sta RES_NM
        lda dl_name + 1
        sta RES_NM + 1
        lda dl_lo
        sta RES_DST
        lda dl_hi
        sta RES_DST + 1
        jsr RES_LOAD
        bcs @red
        sta mv_from
        stx mv_from + 1
        bcc @ok
@kernal:
        jsr k_load
        bcs @red
        stx mv_from
        sty mv_from + 1
        bcc @ok
@red:   lda #$32
        sta TED_BORDER
        jmp @again
@ok:    lda #PAGE_BORDER
        sta TED_BORDER
        lda mv_from
        ldx mv_from + 1
        rts

; mv_up: what dload loaded, up to its end (A/X) moved up to end at FLAGS
; (from the end down: the two overlap); mv_to its start then
mv_up:  sta mv_from
        stx mv_from + 1
        lda #<FLAGS
        sta mv_to
        lda #>FLAGS
        sta mv_to + 1
@byte:  lda mv_from
        bne :+
        dec mv_from + 1
:       dec mv_from
        lda z:mv_to
        bne :+
        dec mv_to + 1
:       dec mv_to
        ldy #0
        lda (mv_from),y
        sta (mv_to),y
        lda mv_from
        cmp #<UNP_AT
        bne @byte
        lda mv_from + 1
        cmp #>UNP_AT
        bne @byte
        rts

        .segment "LDRUN"


DOT_C       = ld_dc             ; (dots.inc's variables)
DOT_P       = ld_dp
DOT_H       = ld_dh
        .include "dots.inc"     ; (the boot's too)

ld_cell:    .byte 0, 1, 2, 40, 41, 42, 80, 81, 82   ; the ball's, a row at a time
        .include "spinat.inc"   ; (tools/mkspinner.py: where the
                                ; pictures' bytes go)
        .include "spinvar2.inc" ; (tools/mkspinner.py: the pictures from
                                ; SPIN_LOW on - LDLOW has room for the
                                ; others; here read with the RAM in)
ld_vlo:
        .repeat SPIN_FRAMES, I
        .byte <.ident(.sprintf("spin_v%d", I))
        .endrepeat
ld_vhi:
        .repeat SPIN_FRAMES, I
        .byte >.ident(.sprintf("spin_v%d", I))
        .endrepeat

; (logo: the page's too - over WIN's place, which is only copied there
; after the last page; past the page's characters)
; logo: the name as the title has it, twice the size, a colour each letter
; (lighter above) - its characters at PFONT (the flags' file)
logo:   ldx #P_NAME_N - 1
        ldy #(P_NAME_N - 1) * 2
@logo:  lda p_name,x
        sta CODES + T_LOGO_ROW * 40 + T_LOGO_COL,y
        clc
        adc #1
        sta CODES + T_LOGO_ROW * 40 + T_LOGO_COL + 1,y
        adc #1
        sta CODES + (T_LOGO_ROW + 1) * 40 + T_LOGO_COL,y
        adc #1
        sta CODES + (T_LOGO_ROW + 1) * 40 + T_LOGO_COL + 1,y
        lda p_hue,x
        ora #$70
        sta COLR + T_LOGO_ROW * 40 + T_LOGO_COL,y
        sta COLR + T_LOGO_ROW * 40 + T_LOGO_COL + 1,y
        and #$57
        sta COLR + (T_LOGO_ROW + 1) * 40 + T_LOGO_COL,y
        sta COLR + (T_LOGO_ROW + 1) * 40 + T_LOGO_COL + 1,y
        dey
        dey
        dex
        bpl @logo
        rts

; the name's characters (title.s name, as the title draws it): the top
; left of each - the big letters SIMPLECOR from title.s code 96, the cup's
; at "["
P_BIG       = 96 - P_LOW
p_name:     .byte P_BIG, P_BIG + 4, P_BIG + 8, P_BIG + 12, P_BIG + 16, P_BIG + 20
            .byte '[' - P_LOW
            .byte P_BIG, P_BIG + 28, P_BIG + 24, P_BIG + 24, P_BIG + 20, P_BIG + 32
P_NAME_N    = * - p_name
p_hue:      .byte LOGO_HUES     ; (title.s hue_of: the title not loaded yet
                                ; while the loading screen shows the name)
.assert * - p_hue = P_NAME_N, error, "p_hue: a hue each letter"

; the loading's variables (not cleared: set before they are read; low,
; out of the way of LDLOW, CUPBSS)
        .segment "LDBSS"
seed:   .res 2                  ; (rnd's: on from the start)
dl_name: .res 2
dl_lo:  .res 1
dl_hi:  .res 1
ld_vec: .res 2
ld_f:   .res 1
ld_k:   .res 1
ld_dc:  .res 1
ld_dp:  .res 1
ld_dh:  .res 1
fbits:  .res 1                  ; (fsave's, fput's, fget's: m_save while
fpairs: .res 1                  ; the ball turns)
fcount: .res 1

        .segment "CUPPGHDR"
        .addr CUP_MAIN          ; ("pages"' load address)

        .segment "CUP"

; cup_go: (the loading done) the variables cleared, then what K_REQ says
cup_go: lda #0
        ldx #<__CUPBSS_SIZE__
:       sta __CUPBSS_RUN__ - 1,x
        dex
        bne :-
        lda K_REQ               ; LDHI's two pages cleared, as the game's
        cmp #K_RESUME           ; start clears them: the match's variables
        beq :+                  ; there, the joystick's among them, which
        lda #0                  ; the pages read (but m_load loads through
        tax                     ; LDHI: the game's start clears them after
@clr:   sta __LDHI_RUN__,x      ; it)
        sta __LDHI_RUN__ + $100,x
        inx
        bne @clr
:       lda K_REQ
        cmp #K_NEW
        beq @new
        cmp #K_ON
        beq @page
        cmp #K_PLAYED
        beq @played
        cmp #K_RESUME           ; (a saved match taken up - ld_go's m_load:
        bne :+                  ; the title kicks off at once, pause.s
        jmp restart             ; resume)
:       cmp #K_SAVE             ; (left from its pause, saved first by
        bne :+                  ; ld_go's m_save: the title)
        jmp :++
:       cmp #K_QUIT             ; (left from its pause: the title only)
        beq :+
        jsr win_match           ; (K_TITLE: after a match - its winner)
:       lda #K_TITLE
        sta K_REQ
        jmp restart
@new:   jsr new_league          ; (one going on: the title's NEW said it
        jmp @save               ; goes - no question here any more)
@played:
        jsr record
@save:  jsr page
        jsr save
        jmp @menu
@page:  jsr page
@menu:  jsr menu                ; C set: the next match
        bcs :+
        lda m_sel               ; (the third: another league drawn, the
        cmp #2                  ; players' teams kept)
        bne @title
        jsr new_draw
        jmp @save
@title: jsr to_title
        lda L_ON                ; (the league over: its winner)
        bne restart
        jsr win_league
        jmp restart
:       lda m_off               ; (RESUME THE MATCH: the league's match
        beq :+                  ; saved - "lmatch" back as the loading
        lda #K_LRESUME          ; screen's ball turns, k_go, cup.s anew:
        sta K_REQ               ; ld_go's m_load; RES first, as for the
        lda #<K_GO              ; game - $0314 still the loading screen's,
        ldx #>K_GO              ; gone: the KERNAL's LOAD hung, 1551)
        bne rs_go
:       jsr to_match
        ; fall through

; restart: the game from its start (simple-soccer.s), the fast loader and
; kstub back at RES (the KERNAL's reset has cleared them); rs_go: so, then
; on at A/X
restart:
        lda #<start
        ldx #>start
rs_go:  sta @to + 1
        stx @to + 2
        ldx #0
:       lda res_copy,x
        sta RES,x
        lda res_copy + $100,x
        sta RES + $100,x
        inx
        bne :-
@to:    jmp start

; ---- the winner's page ---------------------------------------------------------
;
; The title (title.s) as it is, its four lines at the top made what
; the match came to - FULL TIME and who won it, the score where "VS"
; was; or the league's winner, first and second in the flags' places -
; "PRESS FIRE TO GO ON"; fire, and it is the title. WIN's code does that
; from $E340 (free while the title runs), its hooks turned to it; what
; it writes is a list made here (w_lst): each entry the place (from
; TCODE), its colour, how many characters, them.

TCODE       = MAT2 + $400       ; (title.s: the title's codes, colours)

; win_match: the match's page - its teams as the title has them
win_match:
        jsr win_start
        lda #<t_ft
        ldx #>t_ft
        jsr wl_head
        lda score               ; who won: home, away, or neither
        cmp score + 1
        beq @draw
        ldx #0
        bcs :+
        inx
:       lda t_team,x
        jsr wl_name
        lda #<t_wins
        ldx #>t_wins
        jsr wl_cat
        jmp @line
@draw:  lda #<t_draw
        ldx #>t_draw
        jsr wl_cat
@line:  jsr wl_second
        lda #0                  ; the score where "VS" was: "2 - 1"
        sta w_n
        lda score
        jsr wl_num
        lda #<t_vs
        ldx #>t_vs
        jsr wl_cat
        lda score + 1
        jsr wl_num
        jsr wl_vs
        jmp win_end

; win_league: the league's - its first and second in the title's two
; places (the choices the title has after it)
win_league:
        jsr table
        lda order
        jsr slot_team
        sta t_team
        lda order + 1
        jsr slot_team
        sta t_team + 1
        lda #0                  ; (a match: both teams shown - title.s look)
        sta t_train
        jsr win_start
        lda #<t_wonby
        ldx #>t_wonby
        jsr wl_head
        lda t_team
        jsr wl_name
        jsr wl_second
        inc w_lg - __WIN_RUN__ + __WIN_LOAD__
        lda #0                  ; no "VS": first and second
        sta w_n
        jsr wl_vs
        ldx #1                  ; "1ST" and "2ND" for "HOME" and "AWAY"
:       stx w_x
        lda w_lab_r,x
        ldy #<T_LABEL_COL
        jsr wl_at
        lda #C_TEXT
        jsr wl_colour
        ldx w_x
        lda w_lab_lo,x
        ldy w_lab_hi,x
        tax
        tya
        stx c_txt
        sta c_txt + 1
        jsr wl_text
        ldx w_x
        dex
        bpl :-
        jmp win_end

; slot_team: league team A's in the title's teams
slot_team:
        tax
        lda L_TEAM,x
        rts

; win_start: the list empty, its first entries: the arrows round the
; names gone, "PRESS FIRE TO GO ON"
win_start:
        lda #<w_lst_load
        sta wl_p
        lda #>w_lst_load
        sta wl_p + 1
        ldx #3
:       stx w_x
        lda w_arr_r,x
        ldy w_arr_c,x
        jsr wl_at
        lda #C_TEXT
        jsr wl_colour
        lda #<t_blank1
        sta c_txt
        lda #>t_blank1
        sta c_txt + 1
        jsr wl_text
        ldx w_x
        dex
        bpl :-
        lda #<T_FIRE_ROW
        ldy #9
        jsr wl_at
        lda #$75                ; (title.s C_FIRE0: it flashes the row)
        jsr wl_colour
        lda #<t_goon
        sta c_txt
        lda #>t_goon
        sta c_txt + 1
        jmp wl_text

; wl_head: text A/X, yellow, in the middle of the first line
wl_head:
        sta c_txt
        stx c_txt + 1
        lda #<T_LEN_ROW
        jsr wl_mid
        lda #$77                ; (title.s C_VALUE)
        jsr wl_colour
        jmp wl_text

; wl_name: team A's name (title.s teams) into w_buf; wl_cat: text A/X
; after it
wl_name:
        jsr rec_name
        sta w_n
        tay
:       dey
        lda (c_txt),y
        sta w_buf,y
        tya
        bne :-
        rts
wl_cat: sta c_txt
        stx c_txt + 1
        ldy #0
        ldx w_n
:       lda (c_txt),y
        sta w_buf,x
        beq :+
        inx
        iny
        bne :-
:       stx w_n
        rts

; wl_num: goals A after w_buf's w_n
wl_num: ldx w_n
        jsr tens                ; (0-99: Luca's 10 - 1)
        beq :+
        ora #'0'
        sta w_buf,x
        inx
:       lda c_tmp2
        ora #'0'
        sta w_buf,x
        inx
        stx w_n
        rts

; wl_second: w_buf (w_n long), white, in the middle of the third line
wl_second:
        lda #<T_MODE_ROW
        ldx w_n
        jsr wl_mid_n
        lda #$71                ; (title.s C_TEXT)
        bne wl_buf
; wl_vs: w_buf (w_n long, 0: none) in the middle of seven where "VS"
; is (blanks round it: "VS" gone) - as the names, "VS", HOME and AWAY:
; the middle of the line, half a cell to the left if odd (Luca: the
; score was a cell right of them)
wl_vs:  lda #<T_VS_ROW
        ldy #16
        jsr wl_at
        lda #$71                ; (title.s C_TEXT)
        jsr wl_colour
        lda #7
        jsr wl_byte
        lda #8                  ; (the blanks before it)
        sec
        sbc w_n
        lsr a
        sta w_y
        ldx #0
@char:  txa
        sec
        sbc w_y
        bcc @blank
        cmp w_n
        bcs @blank
        tay
        lda w_buf,y
        .byte $2C               ; (bit: past the next)
@blank: lda #' '
        jsr wl_byte
        inx
        cpx #7
        bne @char
        rts
; wl_buf: an entry of w_buf, w_n long, in colour A (its place: wl_at)
wl_buf: jsr wl_colour
        ldx w_n
        txa
        jsr wl_byte
        ldx #0
:       cpx w_n
        beq :+
        lda w_buf,x
        jsr wl_byte
        inx
        bne :-
:       rts

; wl_mid: the text at c_txt (0-terminated) in the middle of line A;
; wl_mid_n: X long
wl_mid: pha
        ldy #$FF
:       iny
        lda (c_txt),y
        bne :-
        tya
        tax
        pla
wl_mid_n:
        pha
        txa
        eor #$FF
        sec
        adc #40
        lsr a                   ; ((40 - length) / 2: as the title's names -
        tay                     ; Luca: FULL TIME half a cell right of them)
        pla
        ; fall through
; wl_at: a new entry at line A, column Y: its place
wl_at:  tax
        tya
        clc
        adc t40_lo,x
        pha
        lda t40_hi,x
        adc #0
        tax
        pla
        jsr wl_byte
        txa
        jmp wl_byte
; wl_colour: its colour A
wl_colour = wl_byte
; wl_text: the text at c_txt (0-terminated): how long, then it
wl_text:
        ldy #$FF
:       iny
        lda (c_txt),y
        bne :-
        tya
        jsr wl_byte
        ldy #0
:       lda (c_txt),y
        beq :+
        jsr wl_byte
        iny
        bne :-
:       rts
; wl_byte: A onto the list. Keeps X and Y.
wl_byte:
        sty w_y2
        ldy #0
        sta (wl_p),y
        inc wl_p
        bne :+
        inc wl_p + 1
:       ldy w_y2
        rts

; win_end: the list ended, WIN where it runs, the title's hooks to it
win_end:
        lda #$FF
        jsr wl_byte
        jsr wl_byte
        ldx #0                  ; (its first page, then the rest: no more
:       lda __WIN_LOAD__,x      ; - CUP starts after it)
        sta __WIN_RUN__,x
        inx
        bne :-
        ldx #<(__WIN_SIZE__ - $100)
:       lda __WIN_LOAD__ + $100 - 1,x
        sta __WIN_RUN__ + $100 - 1,x
        dex
        bne :-
        lda #$4C                ; (jmp)
        sta t_hook1
        sta t_hook2
        lda #<win_draw
        sta t_hook1 + 1
        lda #>win_draw
        sta t_hook1 + 2
        lda #<win_key
        sta t_hook2 + 1
        lda #>win_key
        sta t_hook2 + 2
        rts

t_ft:       .byte "FULL TIME", 0
t_wins:     .byte " WINS", 0
t_draw:     .byte "A DRAW", 0
t_wonby:    .byte "THE LEAGUE IS WON BY", 0
t_goon:     .byte " PRESS FIRE TO GO ON  ", 0   ; (over "... TO KICK OFF":
                                                ; in the middle, as near as can be)
t_blank1:   .byte " ", 0
t_1st:      .byte "1ST ", 0
t_2nd:      .byte "2ND ", 0
w_lab_r:    .byte <T_LABEL_ROW, <(T_LABEL_ROW + T_DROP)
w_lab_lo:   .byte <t_1st, <t_2nd
w_lab_hi:   .byte >t_1st, >t_2nd
w_arr_r:    .byte <T_NAME_ROW, <T_NAME_ROW, <(T_NAME_ROW + T_DROP), <(T_NAME_ROW + T_DROP)
w_arr_c:    .byte <(T_NAME_COL - 1), <(T_NAME_COL + T_FIELD_W), <(T_NAME_COL - 1), <(T_NAME_COL + T_FIELD_W)
t40_lo:
        .repeat 25, I
        .byte <(I * 40)
        .endrepeat
t40_hi:
        .repeat 25, I
        .byte >(I * 40)
        .endrepeat

; ---- WIN: the winner's page in the title, at $E340 ------------------------------

        .segment "WIN"

; win_draw (t_hook1): the title drawn - its five lines blank, the line
; under the name, and the joysticks' and the credit's at the foot; what
; the list says over it
win_draw:
        ldx #39
        lda #' '
:       sta a:TCODE + 40 * T_LEN_ROW,x
        sta a:TCODE + 40 * (T_LEN_ROW + 1),x
        sta a:TCODE + 40 * (T_LEN_ROW + 2),x
        sta a:TCODE + 40 * (T_LEN_ROW + 3),x    ; (title.s GAME_ROW)
        sta a:TCODE + 40 * T_MORE_ROW,x
        sta a:TCODE + 40 * T_PORTS_ROW,x
        sta a:TCODE + 40 * T_CREDIT_ROW,x
        sta a:TCODE + 40 * T_SUB_ROW,x
        dex
        bpl :-
        lda #1
        sta w_on
        lda #0
        beq w_walk

; win_key (t_hook2): C clear while the page is gone (the title's own);
; else C set - fire's letting go makes it the title: what the list
; wrote blank again, the four lines and the title's texts as they are
win_key:
        lda w_on
        bne :+
        clc
        rts
:       lda joy
        and #J_FIRE
        beq :+
        sta w_held
        sec
        rts
:       lda w_held
        bne :+
        sec
        rts
:       lda #0
        sta w_on
        lda #$80
        jsr w_walk
        lda w_lg                ; (a league's: the players' teams again)
        beq :+
        jsr t_league
        sec
        rts
:       lda #<lines             ; (the texts first: the menu's values then
        sta t_ptr               ; fill the joysticks' line)
        lda #>lines
        sta t_ptr + 1
        jsr draw_lines
        jsr draw_menu
        sec
        rts

; t_league: (cup.s's win_key) a league's winner's page left - the players'
; teams again, LEAGUE (Luca: the league's first and second stayed the
; title's teams): the texts but the teams' (lines up to l_lab), then look
; as from none - the home team's flag, frame, name, the away team's as
; the league has them, only what stays drawn. Here, in WIN: no room in the
; title nor in MAIN.
t_league:
        ldx #1
:       lda L_TEAM,x
        sta t_team,x
        dex
        bpl :-
        lda #2                  ; (title.s MODE_LEAGUE)
        sta t_train
        lda l_lab
        pha
        lda #$FF
        sta t_shown
        sta l_lab
        lda #<lines
        sta t_ptr
        lda #>lines
        sta t_ptr + 1
        jsr draw_lines
        pla
        sta l_lab
        jmp look

; w_walk: the list's texts (A 0), or blanks where they are (A $80)
w_walk: sta w_mode
        lda #<w_lst
        sta t_s
        lda #>w_lst
        sta t_s + 1
@entry: ldy #1
        lda (t_s),y             ; (its place, from TCODE; $FFFF the end)
        cmp #$FF
        beq @done
        clc
        adc #>TCODE
        sta t_d + 1
        dey
        lda (t_s),y
        sta t_d                 ; (TCODE: at a page's start)
        ldy #2
        lda (t_s),y
        sta w_col
        iny
        lda (t_s),y
        sta w_len
        lda t_s                 ; on to its characters
        clc
        adc #4
        sta t_s
        bcc :+
        inc t_s + 1
:       ldy #0
@char:  cpy w_len
        beq @next
        lda (t_s),y
        bit w_mode
        bpl :+
        lda #' '
:       sta (t_d),y
        lda t_d + 1             ; (its colour: $400 below)
        pha
        sec
        sbc #4
        sta t_d + 1
        lda w_col
        sta (t_d),y
        pla
        sta t_d + 1
        iny
        bne @char
@next:  tya
        clc
        adc t_s
        sta t_s
        bcc @entry
        inc t_s + 1
        bne @entry
@done:  rts

w_on:   .byte 0
w_lg:   .byte 0                 ; (a league's: win_league)
w_held: .byte 0
w_mode: .byte 0
w_col:  .byte 0
w_len:  .byte 0
w_lst:                          ; (made by cup.s: w_lst_load)
w_lst_load = w_lst - __WIN_RUN__ + __WIN_LOAD__
        .res 160

        .segment "CUP"
.assert <TCODE = 0, error, "w_walk: TCODE at a page's start"
.assert __WIN_SIZE__ > $100 && __WIN_SIZE__ <= $200, error, "WIN: win_end copies a page and the rest"

; new_league: the players' teams (title.s's choices: K_CH) - one, or two
; - and the computer's at random, none twice; nothing played
new_league:
        lda t_sel
        sta L_SEL
        lda t_two
        sta L_TWO
        lda t_team
        sta L_TEAM
        lda t_team + 1
        sta L_TEAM + 1
        lda t_form
        sta L_FORM
        lda t_form + 1
        sta L_FORM + 1
new_draw:                       ; (the players' as they are: the page's
        ldx L_TWO               ; third choice) the computer's from 1 or 2 on
        inx
@team:  stx c_tmp
@any:   jsr rnd
        and #63
        cmp #<TEAMS_N
        bcs @any
        ldy #0                  ; not one already in it (those before X)
:       cmp L_TEAM,y
        beq @any
        iny
        cpy c_tmp
        bcc :-
        sta L_TEAM,x
        inx
        cpx #L_TEAMS
        bne @team
        ldx #L_MATCHES - 1
        lda #$FF
:       sta L_RES,x
        dex
        bpl :-
        lda #1
        sta L_ON
        and L_SAVED             ; a league's match saved (4) gone with its
        sta L_SAVED             ; league, a match's (1) kept - else the new
        rts                     ; one got its result (record)

; record: the match just played (next_match's, as it was chosen) - its
; result as the score says, the cyan team the lower one (to_match); then,
; the players done with its matchday, the computer's matches of it
record:
        jsr next_match
        bcs @rts                ; (none: never)
        stx c_tmp               ; (its matchday)
        lda sched_a,y
        cmp sched_b,y
        lda score               ; (the cyan team's goals: the lower one's)
        ldx score + 1
        bcc :+
        lda score + 1           ; (the lower one is the away team)
        ldx score
:       jsr clamp
        asl a
        asl a
        asl a
        asl a
        sta c_col
        txa
        jsr clamp
        ora c_col
        sta L_RES,y
        sty last_m
        jsr next_match          ; the players' next: still this matchday?
        bcs :+
        cpx c_tmp
        beq @rts
:       ldx c_tmp               ; no: the computer's of it
        jsr day_first
@sim:   lda L_RES,y
        cmp #$FF
        bne :+
        jsr simulate
:       iny
        dex
        bne @sim
@rts:   rts

; clamp: goals A, 14 at most ($FF is "not played")
clamp:  cmp #15
        bcc :+
        lda #14
:       rts

; simulate: match Y the computer's way (both teams the computer's). Keeps
; X and Y.
simulate:
        stx sim_x
        sty sim_y
        ldx sched_a,y
        lda sched_b,y
        tay
        jsr goals               ; the home team's against the away team's
        asl a
        asl a
        asl a
        asl a
        sta sim_g
        txa                     ; and the other way round
        sty sim_t
        tay
        ldx sim_t
        jsr goals
        ora sim_g
        ldy sim_y
        sta L_RES,y
        ldx sim_x
        rts

; goals: team X's against team Y (in the league): CHANCES chances, each
; going in 6 in 32 times and 2 more for each level the other is worse.
; Keeps X and Y.
goals:  stx sim_a
        sty sim_b
        lda L_TEAM,y
        jsr level
        sta sim_l
        lda L_TEAM,x
        jsr level
        sta c_tmp
        lda sim_l               ; (theirs - ours: how much worse they are)
        sec
        sbc c_tmp
        asl a
        clc
        adc #6
        bmi :+                  ; 1 - 15 in 32
        bne :++
:       lda #1
:       cmp #16
        bcc :+
        lda #15
:       sta sim_p
        lda #0
        sta sim_n
        ldx #CHANCES
:       jsr rnd
        and #31
        cmp sim_p
        bcs :+
        inc sim_n
:       dex
        bne :--
        lda sim_n
        ldx sim_a
        ldy sim_b
        rts

; level: team A's level (title.s teams: 1 the best, 8 the worst). Keeps
; X and Y.
level:  jsr lv_byte
        and #$0F
        rts

; own_form: team A's formation, the one it has in Sensible Soccer (title.s
; teams: 16 times it in the level's byte). Keeps X and Y.
own_form:
        jsr lv_byte
        lsr a
        lsr a
        lsr a
        lsr a
        rts

lv_byte:
        sty lv_y
        jsr rec
        ldy #REC_LEVEL
        lda (c_txt),y
        ldy lv_y
        rts

; rec_name: c_txt = team A's name, A its length. Keeps X.
rec_name:
        jsr rec
        ldy #REC_NAME
        lda (c_txt),y
        pha
        lda c_txt
        clc
        adc #REC_NAME + 1
        sta c_txt
        bcc :+
        inc c_txt + 1
:       pla
        rts

; rec: c_txt = team A's record (title.s teams: each as long as its name).
; Keeps A, X, Y.
rec:    pha
        txa
        pha
        tya
        pha
        tsx
        lda $0103,x             ; (A)
        tax
        lda #<teams
        sta c_txt
        lda #>teams
        sta c_txt + 1
@next:  dex
        bmi @done
        ldy #REC_NAME
        lda (c_txt),y
        clc
        adc #REC_NAME + 1
        adc c_txt
        sta c_txt
        bcc @next
        inc c_txt + 1
        bcs @next
@done:  pla
        tay
        pla
        tax
        pla
        rts

; next_match: the players' next match not played: C clear and its number
; in Y, its matchday in X - C set if there is none (the league is over)
next_match:
        ldy #0
@m:     lda L_RES,y
        cmp #$FF
        bne @next
        jsr player_in
        bcc @found
@next:  iny
        cpy #L_MATCHES
        bne @m
        sec
        rts
@found: tya
        lsr a
        lsr a
        tax
        clc
        rts

; player_in: C clear if a player's team plays in match Y. Keeps X and Y.
player_in:
        lda sched_a,y
        cmp sched_b,y
        bcc :+
        lda sched_b,y           ; (the lower one: a player's if any)
:       cmp L_TWO               ; (0 a player's; with two players 1 too)
        beq :+
        bcs @no
:       clc
        rts
@no:    sec
        rts

; day_first: matchday X's first match in Y, X its four. Keeps nothing else.
day_first:
        txa
        asl a
        asl a
        tay
        ldx #4
        rts

; cksum: L_SUM for the league as it is now (all its bytes add up to 0)
cksum:  lda #0
        ldx #L_LEN - 1
:       clc
        adc L_BLOCK,x           ; (all but L_SUM)
        dex
        bne :-
        eor #$FF
        clc
        adc #1
        sta L_SUM
        rts

; to_match: the players' next match chosen as the title's choices, the
; lower team cyan (side 0: the joystick's); K_PLAYED - the title kicks it
; off at once
to_match:
        jsr next_match
        lda L_SEL
        sta t_sel
        lda #0                  ; (a match)
        sta t_train
        lda sched_a,y
        ldx sched_b,y
        cmp sched_b,y
        bcc :+
        lda sched_b,y           ; (the lower one first)
        ldx sched_a,y
:       tay
        lda #0                  ; two players: both teams theirs
        cpx L_TWO
        bne :+
        lda #1
:       sta t_two
        jsr side                ; the cyan team (Y),
        sta t_form
        lda L_TEAM,y
        sta t_team
        txa                     ; the yellow one (X)
        tay
        jsr side
        sta t_form + 1
        lda L_TEAM,y
        sta t_team + 1
        lda #K_PLAYED
        sta K_REQ
        rts

; side: team Y's formation - a player's his own (L_FORM), the computer's
; its own in Sensible Soccer (own_form)
side:   cpy L_TWO
        beq :+
        bcs @cpu
:       lda L_FORM,y
        rts
@cpu:   lda L_TEAM,y
        jmp own_form

; to_title: the title's choices as the league's (LEAGUE, or CONTINUE while
; it goes on)
to_title:
        lda L_SEL
        sta t_sel
        lda L_TWO
        sta t_two
        lda L_TEAM
        sta t_team
        lda L_TEAM + 1
        sta t_team + 1
        lda L_FORM
        sta t_form
        lda L_FORM + 1
        sta t_form + 1
        lda #2                  ; (title.s MODE_LEAGUE, MODE_ON)
        clc
        adc L_ON
        sta t_train
        lda #K_TITLE
        sta K_REQ
        rts

; ---- the page ----------------------------------------------------------------

; page: the league on the screen - the matchday's results, the table, the
; next match or the winner
page:   lda #$0B                ; blank while it is made
        sta TED_SCROLLY
        ldx #0                  ; the title's " " to "?" after its font, the
:       lda FLAGS_FONT,x        ; screen blank
        sta PFONT + 64 * 8,x
        lda #64
        sta CODES,x
        sta CODES + $100,x
        sta CODES + $200,x
        sta CODES + $300,x
        inx
        bne :-
        ldx #(P_LOW - '@') * 8 - 1      ; (and "@" to "C")
:       lda FLAGS_FONT + $100,x
        sta PFONT + 96 * 8,x
        dex
        bpl :-
        jsr logo
        lda #$00                ; the characters from the RAM, at PFONT; on
        sta TED_BMBASE          ; again (no lsr: bits 6 and 7 read 1, so a
        lda #>PFONT             ; page made anew 4 times got the ROM's)
        sta TED_CHBASE
        lda #$1B
        sta TED_SCROLLY
        ; the matchday: the last one played, else the next
        lda K_REQ
        cmp #K_PLAYED
        bne :+
        lda last_m
        lsr a
        lsr a
        bpl @day                ; (always)
:       jsr next_match
        txa
        bcc @day
        lda #6                  ; (over: the last)
@day:   sta day
        ldy #ROW_DAY
        lda #C_HEAD
        jsr row
        lda #8
        jsr col
        lda #<t_day
        ldx #>t_day
        jsr text
        lda day
        clc
        adc #'1'
        jsr put
        lda #<t_of
        ldx #>t_of
        jsr text
        ; its four matches
        ldx day
        jsr day_first
        stx c_tmp
        lda #ROW_RES
        sta r_row
@res:   sty r_m
        ldy r_row
        lda #C_TEXT
        jsr row
        ldy r_m
        lda #1
        jsr col
        lda sched_a,y
        jsr team_name
        ldy r_m
        lda #16
        jsr col
        lda L_RES,y
        cmp #$FF
        beq @notyet
        pha
        lsr a
        lsr a
        lsr a
        lsr a
        jsr num2
        lda #':'
        jsr put
        pla
        and #15
        jsr num2l
        jmp @away
@notyet:
        lda #<t_vs
        ldx #>t_vs
        jsr text
@away:  ldy r_m
        lda #23
        jsr col
        lda sched_b,y
        jsr team_name
        ldy r_m
        iny
        inc r_row
        dec c_tmp
        bne @res
        jsr table               ; the table
        ldy #ROW_TAB
        lda #C_DIM
        jsr row
        lda #<t_tab
        ldx #>t_tab
        jsr text
        lda #0
        sta r_i
@tab:   lda r_i
        clc
        adc #ROW_TAB + 1
        tay
        lda #C_TEXT
        jsr row
        ldx r_i
        lda r_i
        clc
        adc #'1'
        jsr put
        lda #'.'
        jsr put
        lda #3
        jsr col
        ldx r_i
        lda order,x
        sta r_t
        jsr team_name
        lda #17
        jsr col
        ldx r_t
        lda tb_p,x
        jsr num2
        lda #20
        jsr col
        lda tb_w,x
        jsr num2
        lda #23
        jsr col
        lda tb_d,x
        jsr num2
        lda #26
        jsr col
        lda tb_l,x
        jsr num2
        lda #29
        jsr col
        lda tb_f,x
        jsr num2
        lda #':'
        jsr put
        lda tb_a,x
        jsr num2l
        lda #36
        jsr col
        lda tb_pts,x
        jsr num2
        inc r_i
        lda r_i
        cmp #L_TEAMS
        beq :+
        jmp @tab
:       ; the next match, or the winner
        ldy #ROW_NEXT
        lda #C_TEXT
        jsr row
        jsr next_match
        bcs @over
        sty r_m
        lda #<t_next
        ldx #>t_next
        jsr text
        ldy r_m
        lda sched_a,y
        jsr team_name
        lda #<t_dash
        ldx #>t_dash
        jsr text
        ldy r_m
        lda sched_b,y
        jmp team_name
@over:  lda #0                  ; (no more: saved as over)
        sta L_ON
        lda #<t_won
        ldx #>t_won
        jsr text
        lda order
        jmp team_name

; table: tb_* for each team of the league from the results so far, and
; order: the teams from the top - points, goal difference, goals, and
; the lower team first
table:  ldx #L_TEAMS * 7 - 1    ; (tb_*: 7 rows of 8)
        lda #0
:       sta tb_p,x
        dex
        bpl :-
        ldy #L_MATCHES - 1
@m:     lda L_RES,y
        cmp #$FF
        beq @next
        pha
        lsr a
        lsr a
        lsr a
        lsr a
        sta r_hg
        pla
        and #15
        sta r_ag
        lda sched_a,y
        tax
        lda r_hg
        sta r_g1
        lda r_ag
        sta r_g2
        jsr tally
        lda sched_b,y
        tax
        lda r_ag
        sta r_g1
        lda r_hg
        sta r_g2
        jsr tally
@next:  dey
        bpl @m
        ldx #L_TEAMS - 1        ; the keys: points, then the difference
:       txa                     ; (+128), then the goals
        sta order,x
        lda tb_f,x
        sec
        sbc tb_a,x
        eor #$80
        sta tb_gd,x
        dex
        bpl :-
        ldx #0                  ; sorted: the best of those left to the
@pick:  stx r_i                 ; front, each place in turn (r_t: the
        stx r_t                 ; best's place so far)
        txa
        tay
@try:   iny
        cpy #L_TEAMS
        beq @put
        lda order,y
        sta r_k
        ldx r_t
        lda order,x
        tax
        jsr better
        bcc @try
        sty r_t
        jmp @try
@put:   ldx r_t                 ; the best to the front
        ldy r_i
        lda order,x
        pha
        lda order,y
        sta order,x
        pla
        sta order,y
        ldx r_i
        inx
        cpx #L_TEAMS
        bne @pick
        rts

; better: C set if team r_k is ahead of team X - more points, a better
; difference, more goals; all the same, the lower number. Keeps Y.
better: stx r_t2
        lda tb_pts,x
        ldx r_k
        cmp tb_pts,x            ; (C clear: X's fewer)
        bne @ne
        ldx r_t2
        lda tb_gd,x
        ldx r_k
        cmp tb_gd,x
        bne @ne
        ldx r_t2
        lda tb_f,x
        ldx r_k
        cmp tb_f,x
        bne @ne
        lda r_k                 ; (C clear: r_k the lower)
        cmp r_t2
@ne:    bcc :+
        clc
        rts
:       sec
        rts

; tally: team X's match: r_g1 its goals, r_g2 the other's. Keeps Y.
tally:  inc tb_p,x
        lda tb_f,x
        clc
        adc r_g1
        sta tb_f,x
        lda tb_a,x
        clc
        adc r_g2
        sta tb_a,x
        lda r_g1
        cmp r_g2
        beq @draw
        bcc @lost
        inc tb_w,x
        lda tb_pts,x
        adc #3 - 1              ; (carry set)
        sta tb_pts,x
        rts
@draw:  inc tb_d,x
        inc tb_pts,x
        rts
@lost:  inc tb_l,x
        rts

; ---- writing on the page -------------------------------------------------------

; row: row Y, in colour A, from its first column
row:    sta c_col
        lda row_lo,y
        sta c_ptr
        lda row_hi,y
        sta c_ptr + 1
        lda #0
        sta c_x
        rts

; col: on to column A of the row
col:    sta c_x
        rts

; put: character A (ASCII) there, in colour c_col; on to the next column.
; Keeps X and Y.
put:    sty c_y
        ldy c_x
        and #$7F                ; (the page's codes: PFONT)
        cmp #P_LOW
        bcc :+
        sbc #P_LOW
        bcs @to                 ; (always)
:       adc #64 - ' '
@to:    sta (c_ptr),y
        lda c_ptr + 1
        pha
        sec
        sbc #>(CODES - COLR)
        sta c_ptr + 1
        lda c_col
        sta (c_ptr),y
        pla
        sta c_ptr + 1
        inc c_x
        ldy c_y
        rts

; text: the 0-terminated text at A/X. Keeps Y.
text:   sta c_txt
        stx c_txt + 1
        sty c_y2
        ldy #0
:       lda (c_txt),y
        beq :+
        jsr put
        iny
        bne :-
:       ldy c_y2
        rts

; team_name: league team A's name, the players' in their colours (the
; colour back after it). Keeps Y.
team_name:
        sty c_y2
        tax
        lda c_col
        pha
        cpx #0
        bne :+
        lda #C_P1
:       cpx #1
        bne :+
        ldy L_TWO
        beq :+
        lda #C_P2
:       sta c_col
        lda L_TEAM,x
        jsr rec_name
        sta c_tmp3
        ldy #0
:       lda (c_txt),y
        jsr put
        iny
        cpy c_tmp3
        bne :-
        pla
        sta c_col
        ldy c_y2
        rts

; num2: A (0-99) in two columns, right-aligned; num2l: left-aligned.
; Keep X and Y.
num2:   jsr tens
        bne :+
        lda #' '
        bne :++
:       ora #'0'
:       jsr put
        lda c_tmp2
        ora #'0'
        jmp put
num2l:  jsr tens
        beq :+
        ora #'0'
        jsr put
:       lda c_tmp2
        ora #'0'
        jsr put
        lda c_tmp3              ; (a blank after one digit)
        bne :+
        lda #' '
        jmp put
:       rts
; tens: A's tens in A (Z set if none), its ones in c_tmp2
tens:   stx c_x2
        ldx #0
:       cmp #10
        bcc :+
        sbc #10
        inx
        bne :-
:       sta c_tmp2
        stx c_tmp3
        ldx c_x2
        lda c_tmp3              ; (Z: no tens)
        rts

; ---- the choice -----------------------------------------------------------------

; menu: the next match or back to the title, by the stick (up, down),
; fire on its letting go; C set: the next match. With the league over
; only the title.
menu:   lda L_SAVED             ; (a match of it saved: RESUME THE MATCH
        and #4                  ; for the next one, nor another league
        beq :+                  ; drawn)
        lda #3
:       sta m_off
        ldx L_ON                ; the choices: the title only (the league
        beq @n                  ; over); the next match or the title (ask:
        lda m_off               ; its two); while nothing is played yet
        bne @n                  ; a new league drawn instead, third (Luca:
        ldy #L_MATCHES - 1      ; "START A NEW LEAGUE" there, before its
        lda #$FF                ; menu had its own texts again)
:       and L_RES,y
        dey
        bpl :-
        cmp #$FF
        bne @n
        inx
@n:     stx m_n                 ; (one less than the choices)
        lda #ROW_MENU           ; (three: from the row above)
        cpx #2
        bne :+
        lda #ROW_MENU - 1
:       sta m_row
        lda #0
        sta m_sel
        sta m_was
:       jsr joy_read            ; (fire still held: let go of first)
        lda joy
        and #J_FIRE
        bne :-
@draw:  ldx #0                  ; the choices, the one chosen white
@line:  txa
        clc
        adc m_row
        tay
        lda #C_DIM
        cpx m_sel
        bne :+
        lda #C_TEXT
:       jsr row
        lda #10
        jsr col
        lda #'>'
        cpx m_sel
        beq :+
        lda #' '
:       jsr put
        lda #' '
        jsr put
        stx m_x
        txa
        ldy m_n
        bne :+
        lda #1                  ; (over: the title only)
:       clc
        adc m_off
        tay
        lda m_lo,y
        ldx m_hi,y
        jsr text
        ldx m_x
        cpx m_n
        inx
        bcc @line
@wait:  jsr frame
        jsr joy_read
        lda joy
        tax
        eor #$FF
        and m_was               ; (let go of: held before, not now)
        stx m_was
        and #J_FIRE
        bne @go
        txa                     ; (up, down: the one above, below, if
        and #J_UP | J_DOWN      ; there is)
        beq @wait
        and #J_UP
        beq @down
        lda m_sel
        beq @wait
        dec m_sel
        bpl :+                  ; (always)
@down:  lda m_sel
        cmp m_n
        bcs @wait
        inc m_sel
:       jsr frame               ; (till let go)
        jsr joy_read
        lda joy
        and #J_UP | J_DOWN
        bne :-
        jmp @draw
@go:    lda m_n                 ; C set: the next match (the first)
        beq :+
        lda #0
        cmp m_sel
        rts
:       clc
        rts

; frame: till the beam is below the picture, once
frame:  lda TED_LINE
        cmp #210
        bne frame
:       lda TED_LINE
        cmp #210
        beq :-
        rts

; ---- the disk -----------------------------------------------------------------------

; save: the league to the disk ("SAVING ...", then what came of it)
save:   lda L_ON                ; (the league over: saved so, CONTINUE no
        beq store               ; more - but no word of it, Luca: it is
        ldy #ROW_DISK           ; over, and it saves it)
        lda #C_DIM
        jsr row
        lda #13
        jsr col
        lda #<t_saving
        ldx #>t_saving
        jsr text
        jsr store
        bcs @failed
        lda #<t_saved
        ldx #>t_saved
        bne :+
@failed:
        lda #<t_failed
        ldx #>t_failed
:       pha
        ldy #ROW_DISK
        lda #C_DIM
        jsr row
        lda #5
        jsr col
        pla
        jmp text

; store: the league saved, C set if it failed (no word of it on the
; screen: save, m_save, m_load)
store:  jsr cksum
        lda K_FAST
        beq @kernal
        lda #<L_BLOCK
        ldx #>L_BLOCK
        jsr fsave
        bcs @failed
        lda #<n_league          ; read back
        sta RES_NM
        lda #>n_league
        sta RES_NM + 1
        lda #<CHECK
        sta RES_DST
        lda #>CHECK
        sta RES_DST + 1
        jsr RES_LOAD
        bcs @failed
        ldx #L_LEN - 1
:       lda CHECK,x
        cmp L_BLOCK,x
        bne @failed
        dex
        bpl :-
        bmi @saved
@kernal:
        ldx #L_LEN - 1          ; (a copy low: the KERNAL saves with the
:       lda L_BLOCK,x           ; ROM in)
        sta CHECK,x
        dex
        bpl :-
        jmp k_save              ; (C: as it went)
@saved: clc
        rts
@failed:
        sec
        rts

; m_save: (K_SAVE) the match pause.s left at SAVE_AT saved - a match's as
; "match", the league's as "lmatch", each a place of its own (Luca: the one
; took the other's) - by the fast loader into the file as it is, or the
; KERNAL's way - and, that done, its bit in L_SAVED set in the league saved
; (the title's CONTINUE, the league page's RESUME THE MATCH): 1 a match's,
; 4 the league's. Training saves none (pause.s)
m_save: ldx #1                  ; ("match": a match's - its K_REQ
        lda SAVE_AT             ; K_TITLE; "lmatch": the league's,
        beq :+                  ; K_PLAYED)
        inx
:       jsr names
        lda K_FAST
        beq @k
        lda #<SAVE_AT
        ldx #>SAVE_AT
        jsr fsave
        jmp :+
@k:     jsr k_save
:       php
        ldx #0                  ; ("league" again)
        jsr names
        plp
        bcs @out
        ldx SAVE_AT             ; (its K_REQ: K_TITLE a match's, bit 0;
        inx                     ; K_PLAYED the league's, bit 2)
        txa
        ora L_SAVED
        sta L_SAVED
        jsr store
@out:   rts

; m_load: (K_RESUME, K_LRESUME) "match" or "lmatch" back to SAVE_AT, its
; choices to K_CH, for the game's start to take it up (pause.s resume) as
; K_RESUME - its bit in L_SAVED cleared, the league saved; else (not a
; match's save) K_QUIT: the title
; (m_save, m_load: from ld_go, the ball turning - nothing of CUPBSS, where
; its pictures are)
m_load: lda K_REQ               ; ("match" for K_RESUME, "lmatch" for
        sec                     ; K_LRESUME)
        sbc #K_RESUME - 1
        tax
        lda L_SAVED             ; (it gone: taken up)
        and sv_drop - 1,x
        sta L_SAVED
        jsr names
        lda #<SAVE_AT
        ldx #>SAVE_AT
        ldy #<n_league
        jsr dload
        ldx #0
        jsr names
        jsr store
        lda #K_QUIT             ; (not a save: the title, no winner's page)
        ldx SAVE_AT + 1         ; (a save: K_CHOK's two bytes there, pause.s
        cpx #K_MAGIC_0          ; sv_tab)
        bne @set
        ldx SAVE_AT + 2
        cpx #K_MAGIC_1
        bne @set
        ldx #K_CH_N - 1
:       lda SAVE_AT + 3,x
        sta K_CH,x
        dex
        bpl :-
        lda #K_RESUME
@set:   sta K_REQ
        rts

; names: X 0 the league's file, 1 the match's, 2 the league's match's -
; its name for the fast
; loader (fs_name) and the KERNAL (n_league, the scratch's), what the
; KERNAL saves (k_save)
names:  ldy fs_end,x
        txa
        pha
        ldx #16
:       lda fs_leag,y
        sta fs_name,x
        dey
        dex
        bpl :-
        pla
        tax
        ldy nk_end,x
        txa
        pha
        ldx #6
:       lda nk_leag,y
        sta n_league,x
        dey
        dex
        bpl :-
        pla
        tax
        lda nk_len,x
        sta ks_nlen
        clc
        adc #3
        sta ks_slen
        lda ks_lo,x
        sta ks_from
        lda ks_hi,x
        sta ks_fromh
        lda ke_lo,x
        sta ks_to
        lda ke_hi,x
        sta ks_toh
        rts

fs_leag:    .byte $4C, $45, $41, $47, $55, $45, $A0, $A0
            .byte $A0, $A0, $A0, $A0, $A0, $A0, $A0, $A0, 1
            .byte $4D, $41, $54, $43, $48, $A0, $A0, $A0       ; ("match")
            .byte $A0, $A0, $A0, $A0, $A0, $A0, $A0, $A0, 1
            .byte $4C, $4D, $41, $54, $43, $48, $A0, $A0       ; ("lmatch")
            .byte $A0, $A0, $A0, $A0, $A0, $A0, $A0, $A0, 1
fs_end:     .byte 16, 33, 50    ; (names: each name's last byte there)
nk_leag:    .byte "LEAGUE", 0
            .byte "MATCH", 0, 0
            .byte "LMATCH", 0
nk_end:     .byte 6, 13, 20
nk_len:     .byte 6, 5, 6
ks_lo:      .byte <CHECK, <SAVE_AT, <SAVE_AT
ks_hi:      .byte >CHECK, >SAVE_AT, >SAVE_AT
ke_lo:      .byte <(CHECK + L_LEN), <SAVE_END, <SAVE_END
ke_hi:      .byte >(CHECK + L_LEN), >SAVE_END, >SAVE_END
sv_drop:    .byte <~1, <~4      ; (m_load: L_SAVED without the one taken up)

; The fast loader's saving, the Plus/4's half (trainschedule's scores.s):
; the request - the name as in the directory, then 1, save - then for each
; sector the drive's count, and that many bytes; 0 when all is written.
; The waits counted for the CPU's fastest; slower they are only longer,
; which the drive waits for.
PORT    = $01
FREE    = $08                   ; both lines left high, tape motor off
CLKLO   = $0A                   ; CLK pulled
DATLO   = $09                   ; DATA pulled

fsave:  sta @src+1               ; (from A/X, as fs_name has it)
        stx @src+2
        lda #DATLO              ; asking
        sta PORT
:       bit PORT                ; till the drive lets go of CLK
        bvc :-
        ldy #0
:       lda fs_name,y
        jsr fput
        iny
        cpy #17
        bne :-
        lda #FREE
        sta PORT
@block: jsr fbusy               ; how many the drive wants for a sector,
:       bit PORT                ; once it is ready
        bvc :-
        jsr fget
        beq @done               ; 0: all written
        cmp #$FF
        beq @fail
        sta fcount
:       bit PORT                ; till the drive lets go of DATA
        bpl :-
@src:   lda $FFFF
        jsr fput
        inc @src+1
        bne :+
        inc @src+2
:       dec fcount
        bne @src
        lda #FREE               ; DATA free for the drive's next count
        sta PORT
        jmp @block
@done:  jsr fbusy
        clc
        rts
@fail:  jsr fbusy
        sec
        rts

; a byte to the drive, lowest bit first (fastload.s's put). Keeps Y.
fput:   sta fbits
        lda #4
        sta fpairs
@bit:   lsr fbits
        lda #FREE >> 1
        rol
        sta PORT                ; the bit, CLK still high
        ora #CLKLO
        sta PORT                ; CLK low: the drive reads it
        jsr fwait
        lsr fbits
        lda #CLKLO >> 1
        rol
        sta PORT                ; the bit, CLK still low
        and #<~$02
        sta PORT                ; CLK high: the drive reads it
        jsr fwait
        dec fpairs
        bne @bit
        rts

fbusy:  bit PORT
        bvs fbusy
        rts

fwait:  ldx #10                 ; with jsr and rts: 61 cycles, 34 us
:       dex
        bne :-
        rts

; a byte from the drive, lowest bit first (fastload.s's get). Z set if 0.
fget:   ldy #9
:       dey
        bne :-
        ldx #4
@bit:   lda PORT
        ldy #CLKLO
        sty PORT
        asl
        ror fbits
        ldy #8
:       dey
        bne :-
        lda PORT
        ldy #FREE
        sty PORT
        asl
        ror fbits
        ldy #8
:       dey
        bne :-
        dex
        bne @bit
        lda fbits
        rts

; rnd: a byte at random (a 16-bit Galois LFSR)
rnd:    lsr seed + 1
        ror seed
        bcc :+
        lda seed + 1
        eor #$B4
        sta seed + 1
:       lda seed
        rts

; ---- what it says, the league's order ------------------------------------------

t_day:      .byte "LEAGUE - MATCHDAY ", 0
t_of:       .byte " OF 7", 0
t_vs:       .byte " - ", 0
t_tab:      .byte "   TEAM           P  W  D  L GOALS PTS", 0
t_next:     .byte "NEXT: ", 0
t_dash:     .byte " - ", 0
t_won:      .byte "THE LEAGUE IS WON BY ", 0
t_play:     .byte "PLAY THE NEXT MATCH", 0
t_back:     .byte "BACK TO THE TITLE", 0
t_saving:   .byte "SAVING ...", 0
t_saved:    .byte "THE LEAGUE IS SAVED ON THE DISK", 0
t_failed:   .byte "COULD NOT SAVE THE LEAGUE ON THE DISK", 0
m_lo:       .byte <t_play, <t_back, <t_anew, <t_resume, <t_back ; (the league
m_hi:       .byte >t_play, >t_back, >t_anew, >t_resume, >t_back ; over: the
                                ; title only; nothing played: the three;
                                ; m_off 3: a match of it saved - menu)
t_anew:     .byte "START A NEW LEAGUE", 0
t_resume:   .byte "RESUME THE MATCH", 0

row_lo:
        .repeat 25, I
        .byte <(CODES + I * 40)
        .endrepeat
row_hi:
        .repeat 25, I
        .byte >(CODES + I * 40)
        .endrepeat

; the matches, matchday by matchday: home team, away team (Berger's
; circle, the players' teams 0 and 1 meeting on the last day)
sched_a:    .byte 7, 1, 2, 4,  3, 5, 2, 6,  0, 1, 4, 7,  6, 2, 5, 4
            .byte 0, 1, 3, 7,  4, 1, 2, 6,  0, 5, 3, 7
sched_b:    .byte 0, 3, 6, 5,  0, 1, 7, 4,  5, 6, 2, 3,  0, 1, 3, 7
            .byte 2, 4, 6, 5,  0, 7, 3, 5,  1, 2, 4, 6
.assert * - sched_b = L_MATCHES, error, "sched_b: not L_MATCHES"

; the fast loader's request to save "league" (the name as the directory
; has it: PETSCII, padded), then 1: save
fs_name:    .byte $4C, $45, $41, $47, $55, $45, $A0, $A0
            .byte $A0, $A0, $A0, $A0, $A0, $A0, $A0, $A0, 1     ; (names)

; resident.s's RES as the boot left it: put back before the game starts
res_copy:   .incbin "build/resident.bin", 0, $200

; its variables: low, not in the file (cleared by cup_go: over LDLOW)
        .segment "CUPBSS"
last_m: .res 1                  ; the match just played (record)
day:    .res 1                  ; the page's matchday
r_row:  .res 1
r_m:    .res 1
r_i:    .res 1
r_t:    .res 1
r_t2:   .res 1
r_k:    .res 1
r_hg:   .res 1
r_ag:   .res 1
r_g1:   .res 1
r_g2:   .res 1
c_x:    .res 1
c_y:    .res 1
c_y2:   .res 1
c_x2:   .res 1
c_tmp2: .res 1
c_tmp3: .res 1
m_n:    .res 1
m_sel:  .res 1
m_was:  .res 1
m_off:  .res 1                  ; menu's texts: 0 the page's, 3 a match of it saved
m_row:  .res 1                  ; menu's first row
m_x:    .res 1
sim_x:  .res 1
sim_y:  .res 1
sim_a:  .res 1
sim_b:  .res 1
sim_g:  .res 1
sim_t:  .res 1
sim_l:  .res 1
sim_p:  .res 1
sim_n:  .res 1
lv_y:   .res 1
tb_p:   .res L_TEAMS            ; (table: 7 rows, in this order)
tb_w:   .res L_TEAMS
tb_d:   .res L_TEAMS
tb_l:   .res L_TEAMS
tb_f:   .res L_TEAMS
tb_a:   .res L_TEAMS
tb_pts: .res L_TEAMS
tb_gd:  .res L_TEAMS
order:  .res L_TEAMS
w_buf:  .res 32                 ; (win_*)
w_n:    .res 1
w_x:    .res 1
w_y:    .res 1
w_y2:   .res 1
        .segment "CUP"

; the choices as title.s has them (K_CH)
t_sel       = K_CH
t_two       = K_CH + 1
t_train     = K_CH + 2
t_team      = K_CH + 3
t_form      = K_CH + 5

; ---- the KERNAL's way: run at $0400, the ROM in -------------------------------

        .segment "CUPLOW"

SETLFS  = $FFBA
SETNAM  = $FFBD
OPEN    = $FFC0
CLOSE   = $FFC3
CHKIN   = $FFC6
CLRCHN  = $FFCC
CHRIN   = $FFCF
LOAD    = $FFD5
SAVE    = $FFD8

; k_load: file dl_name (here, below $8000) to dl_lo/dl_hi; C set if it
; failed
k_load: ldy #$FF                ; (its length)
        lda dl_name
        sta @len + 1
        lda dl_name + 1
        sta @len + 2
:       iny
@len:   lda $FFFF,y
        bne :-
        lda K_DEV               ; (under the ROM: read before it comes in)
        sta @dev + 1
        lda dl_lo
        sta @lo + 1
        lda dl_hi
        sta @hi + 1
        tya
        ldx dl_name
        ldy dl_name + 1
        sta $FF3E               ; the ROM in
        jsr SETNAM
        lda #1
@dev:   ldx #8
        ldy #0
        jsr SETLFS
        lda #0
@lo:    ldx #0
@hi:    ldy #0
        jsr LOAD
        sta $FF3F               ; (C kept)
        rts

; k_save: CHECK saved as "league", the old one scratched first (the
; 1541's save with replace is not to be trusted); then the drive's status
; read - that also waits till it has really written the file. C set if it
; failed.
k_save: lda K_DEV
        sta kd1 + 1
        sta kd2 + 1
        sta kd3 + 1
        sta $FF3E               ; the ROM in
        lda #15
kd1:    ldx #8
        ldy #15
        jsr SETLFS
ks_slen = * + 1                 ; (names: the scratch's length,
        lda #n_scratch_end - n_scratch
        ldx #<n_scratch
        ldy #>n_scratch
        jsr SETNAM
        jsr OPEN
        lda #15
        jsr CLOSE
        lda #0
kd2:    ldx #8
        ldy #0
        jsr SETLFS
ks_nlen = * + 1                 ; the name's, what is saved)
        lda #6
        ldx #<n_league
        ldy #>n_league
        jsr SETNAM
ks_from = * + 1
        lda #<CHECK
        sta c_tmp
ks_fromh = * + 1
        lda #>CHECK
        sta c_tmp + 1
        lda #<c_tmp
ks_to = * + 1
        ldx #<(CHECK + L_LEN)
ks_toh = * + 1
        ldy #>(CHECK + L_LEN)
        jsr SAVE
        bcs kfail
        lda #15
kd3:    ldx #8
        ldy #15
        jsr SETLFS
        lda #0
        jsr SETNAM
        jsr OPEN
        bcs kfail
        ldx #15
        jsr CHKIN
        jsr CHRIN
        sta kst
        jsr CHRIN
        sta kst + 1
        jsr CLRCHN
        lda #15
        jsr CLOSE
        lda kst
        cmp #'0'
        bne kfail
        lda kst + 1
        cmp #'0'
        bne kfail
        clc
        bcc kout
kfail:  sec
kout:   sta $FF3F               ; the ROM out (C kept)
        rts
kst:    .res 2

; the files' names (PETSCII capitals: as ASCII's)
n_flags:    .byte "FLAGS", 0
n_title:    .byte "TITLE", 0
n_pages:    .byte "PAGES", 0
n_scratch:  .byte "S0:"
n_league:   .byte "LEAGUE", 0
n_scratch_end = * - 1
.assert L_LEN = 43, error, "L_LEN: build.sh makes the file league that long"
.assert L_END <= $FFF6, error, "the league: into what the KERNAL's RAMTAS writes"
