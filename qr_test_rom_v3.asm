; QR Code Test ROM - Version 3
; =================
; Minimal ROM dedicated to testing QR code ECC implementation for V3 (29x29)
; This ROM boots directly into the test harness and displays results

; Enable QR debug breadcrumbs
DEF QR_DEBUG EQU 1

; Hardware constants inline (minimal set)
DEF rLCDC EQU $FF40
DEF rBGP EQU $FF47
DEF rLY EQU $FF44
DEF rSCX EQU $FF43
DEF rSCY EQU $FF42
DEF rDIV EQU $FF04
DEF rIE EQU $FFFF
DEF IEF_VBLANK EQU %00000001
DEF LCDCF_ON EQU %10000000
DEF LCDCF_BG8000 EQU %00010000
DEF LCDCF_BG9800 EQU %00000000  ; FIXED: Use tilemap at 9800-9BFF (bit 3=0)
DEF LCDCF_BGON EQU %00000001
DEF rROMB EQU $2000
DEF _VRAM EQU $8000
DEF _SCRN0 EQU $9800
DEF vBGMap0 EQU $9800
DEF vChars2 EQU $8800
DEF SCRN_VX_B EQU 32
DEF SCRN_VY_B EQU 32

; ============================================================================
; Header Section
; ============================================================================

SECTION "Header", ROM0[$0100]
	nop
	jp Start

	; Nintendo Logo and header - patched by rgbfix after assembly
	ds $0150 - @

; ============================================================================
; Interrupt Vectors (Minimal Implementation)
; ============================================================================

SECTION "VBlank Interrupt", ROM0[$0040]
	reti

SECTION "LCD Interrupt", ROM0[$0048]
	reti

SECTION "Timer Interrupt", ROM0[$0050]
	reti

SECTION "Serial Interrupt", ROM0[$0058]
	reti

SECTION "Joypad Interrupt", ROM0[$0060]
	reti

; ============================================================================
; Main Code Section
; ============================================================================

SECTION "Main", ROM0[$0150]

Start:
	; INSTRUMENTATION: Mark that ROM booted
	ld a, $AA
	ld [$c700], a

	; Disable interrupts during init
	di

	; Initialize stack pointer (top of WRAM, just before HRAM)
	ld sp, $dfff

	; Turn off LCD for VRAM access
	call WaitVBlank
	xor a
	ldh [rLCDC], a

	; Clear VRAM
	call ClearVRAM

	; Initialize scroll registers (prevent scrolling artifacts)
	xor a
	ldh [rSCX], a  ; Scroll X = 0
	ldh [rSCY], a  ; Scroll Y = 0

	; Set up palette (white on black for better visibility)
	ld a, %11100100  ; BGP: 3=black, 2=dark, 1=light, 0=white
	ldh [rBGP], a

	; Turn on LCD
	ld a, LCDCF_ON | LCDCF_BG8000 | LCDCF_BG9800 | LCDCF_BGON
	ldh [rLCDC], a

	; Enable VBlank interrupt
	ld a, IEF_VBLANK
	ldh [rIE], a
	ei

	; REMOVED: Mod3 test (function no longer exists after Task 2 optimization)

	; Run the visual QR display test (skip header/init for stability)
	ld a, BANK(DisplayStartupQRTest)
	; INSTRUMENTATION: Store the bank number we're switching to
	ld [$c100], a  ; Store bank number at a known address
	call BankswitchTo

	; INSTRUMENTATION: Mark before calling DisplayStartupQRTest
	ld a, $BB
	ld [$c701], a

	call DisplayStartupQRTest

	; INSTRUMENTATION: Mark after DisplayStartupQRTest returned
	ld a, $CC
	ld [$c702], a

	; QR code displayed - infinite loop for observation
	; Note: Adding nops to slow loop and allow emulator to process frames
.loop:
	nop
	nop
	nop
	nop
	jr .loop

; ============================================================================
; Helper Functions
; ============================================================================

WaitVBlank:
	ldh a, [rLY]
	cp 144
	jr c, WaitVBlank
	ret

ClearVRAM:
	ld hl, _VRAM
	ld bc, $2000
	xor a
.loop:
	ld [hli], a
	dec bc
	ld a, b
	or c
	jr nz, .loop
	ret

; REMOVED: TestMod3 function (Task 2 - Mod3 no longer needed after mask optimization)

InitDisplay:
	; Clear tilemap
	ld hl, _SCRN0
	ld bc, SCRN_VX_B * SCRN_VY_B
	ld a, " "
.loop:
	ld [hli], a
	dec bc
	ld a, b
	or c
	jr nz, .loop
	ret

DrawHeader:
	; Write "QR V3 TEST ROM" at top of screen
	ld hl, _SCRN0 + 32 * 2 + 2  ; Row 2, column 2
	ld de, HeaderText
.loop:
	ld a, [de]
	cp "@"
	ret z
	ld [hli], a
	inc de
	jr .loop

DisplayResults:
	; Display test results on screen
	; Row 5: "TESTS PASSED: X"
	ld hl, _SCRN0 + 32 * 5 + 2
	ld de, PassedText
	call WriteString

	; Display number of passed tests
	ld a, [wQRTestResults]
	add "0"
	ld [hl], a

	; Row 7: "TESTS FAILED: X"
	ld hl, _SCRN0 + 32 * 7 + 2
	ld de, FailedText
	call WriteString

	; Display number of failed tests
	ld a, [wQRTestResults + 1]
	add "0"
	ld [hl], a

	; Row 10: Status message
	ld hl, _SCRN0 + 32 * 10 + 2
	ld a, [wQRTestResults]
	cp 5
	jr z, .all_passed

	; Some tests failed
	ld de, FailStatusText
	call WriteString
	ret

.all_passed:
	ld de, PassStatusText
	call WriteString
	ret

WriteString:
	; Write string at DE to screen at HL
	; String is null-terminated with "@"
.loop:
	ld a, [de]
	cp "@"
	ret z
	ld [hli], a
	inc de
	jr .loop

BankswitchTo:
	; Switch to ROM bank in A
	; For MBC1: write to $2000-$3FFF
	ldh [hLoadedROMBank], a
	ld [rROMB], a
	ret

CopyData::
; Copy bc bytes from hl to de.
	ld a, [hli]
	ld [de], a
	inc de
	dec bc
	ld a, c
	or b
	jr nz, CopyData
	ret

; ============================================================================
; Text Data
; ============================================================================

HeaderText:
	db "QR V3 TEST ROM@"

PassedText:
	db "TESTS PASSED: @"

FailedText:
	db "TESTS FAILED: @"

PassStatusText:
	db "ALL TESTS PASS!@"

FailStatusText:
	db "SOME TESTS FAIL@"

; ============================================================================
; Test Fixtures for Version 3
; ============================================================================

INCLUDE "data/qr/test_fixtures_v3.asm"
INCLUDE "data/qr/test_matrix_fixtures.asm"
INCLUDE "data/qr/qr_version_data.asm"
INCLUDE "data/qr/qr_format_info.asm"

; ============================================================================
; RAM Definitions
; ============================================================================
; IMPORTANT: Must come BEFORE QR includes so symbols are defined!

SECTION "QR Code WRAM", WRAM0

; QR Code buffers for V3
wQRURLBuffer:: ds 47           ; Input URL string (max 47 chars for QR V3)
wQRCodewords:: ds 70           ; Data (44 bytes) + ECC (26 bytes)
wQRMatrix:: ds 106             ; QR code matrix (29x29 modules = 106 bytes packed)
wQRRowBuffer:: ds 32           ; Row buffer for mask scoring
wQRTileBuffer:: ds 16          ; Streaming staging buffer (1 tile x 16 bytes)
wQRTempRow:: ds 1              ; Temp storage for row during pattern placement
wQRTempCol:: ds 1              ; Temp storage for col during pattern placement
wQRTempBank:: ds 1             ; Scratch storage for ROM bank during matrix lookups
wQRBitPosition:: ds 1          ; Current bit position (0-7) for bit packing
wQRECCLoopCounter:: ds 1       ; ECC outer loop counter (GenerateECC only)
wQRCharCount:: ds 1            ; URL character count (temporary)
wQRPairCount:: ds 1            ; Number of character pairs (temporary)
wQRCurrentByte:: ds 1          ; Current byte being written (0-69 for codewords)
wCurrentQRVersionPtr:: ds 2    ; Pointer to current QR version descriptor
wCurrentQRVersionBank:: ds 1   ; Bank containing descriptor (Phase 5)
wBankswitchHomeTemp:: ds 1     ; Temporary storage for target bank number
wBankswitchHomeSavedROMBank:: ds 1   ; Saved ROM bank for BankswitchBack

; Performance measurement breadcrumbs (debug only)
wQRDebugFrameStart:: ds 1      ; rDIV value at start of CalculatePenalty
wQRDebugFrameEnd:: ds 1        ; rDIV value at end of CalculatePenalty
wQRDebugRule1Start:: ds 1      ; rDIV at start of Rule 1
wQRDebugRule1End:: ds 1        ; rDIV at end of Rule 1
wQRDebugRule2Start:: ds 1      ; rDIV at start of Rule 2
wQRDebugRule2End:: ds 1        ; rDIV at end of Rule 2
wQRDebugRule3Start:: ds 1      ; rDIV at start of Rule 3
wQRDebugRule3End:: ds 1        ; rDIV at end of Rule 3
wQRDebugRule4Start:: ds 1      ; rDIV at start of Rule 4
wQRDebugRule4End:: ds 1        ; rDIV at end of Rule 4

; Note: wQRTestResults is defined in engine/qr/qr_ecc_test.asm

SECTION "QR Test HRAM", HRAM

hLoadedROMBank:: db

; ============================================================================
; QR Code Implementation and Tests
; ============================================================================
; Note: These files define their own SECTION directives internally

; QR Macros (must be included before any QR code that uses them)
INCLUDE "macros/qr.asm"

INCLUDE "engine/qr/qr_version.asm"

; QR Matrix Generation (split into subsystems)
INCLUDE "engine/qr/qr_math.asm"
INCLUDE "engine/qr/qr_matrix_helpers.asm"
INCLUDE "engine/qr/qr_matrix_data.asm"
; REMOVED: qr_matrix_penalty.asm - Using fixed mask strategy (10x faster)
INCLUDE "engine/qr/qr_matrix_mask.asm"
INCLUDE "engine/qr/qr_matrix_format.asm"
INCLUDE "engine/qr/qr_matrix.asm"

INCLUDE "engine/qr/qr_ecc.asm"
INCLUDE "engine/qr/qr_ecc_test.asm"
INCLUDE "engine/qr/qr_startup_test.asm"
