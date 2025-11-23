; QR Code Test ROM - Version 3
; =================
; Minimal ROM dedicated to testing QR code ECC implementation for V3 (29x29)
; This ROM boots directly into the test harness and displays results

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
DEF vChars0 EQU $8000
DEF vChars1 EQU $8800
DEF vChars2 EQU $9000
DEF vBGMap0 EQU $9800
DEF vBGMap1 EQU $9C00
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
	; Disable interrupts during init
	di

	; Set boot marker for PyBoy harness
	ld a, $AA
	ld [$C700], a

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

	; Run the visual QR display test (skip header/init for stability)
	ld a, BANK(DisplayStartupQRTest)
	call BankswitchTo

	call DisplayStartupQRTest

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

; CopyData: Standard memory copy function (HL=source, DE=dest, BC=count)
; This is the standard parameter order used by home/copy.asm in the main ROM.
; qr_url.asm has QRCopyData with reversed params (DE=source, HL=dest).
CopyData::
	ld a, [hli]        ; Load from source (HL) and increment
	ld [de], a         ; Store to dest (DE)
	inc de             ; Increment dest
	dec bc             ; Decrement counter
	ld a, c
	or b
	jr nz, CopyData    ; Continue if BC != 0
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

; QR Configuration (must be included first)
INCLUDE "data/qr/qr_config.asm"

INCLUDE "data/qr/qr_constants.asm"
INCLUDE "data/qr/test_fixtures_v3.asm"
INCLUDE "data/qr/test_matrix_fixtures.asm"
INCLUDE "data/qr/qr_version_data.asm"
INCLUDE "data/qr/qr_format_info.asm"

; ============================================================================
; RAM Definitions
; ============================================================================
; IMPORTANT: Must come BEFORE QR includes so symbols are defined!
; These definitions MUST match ram/wram.asm (lines 185-227) to ensure
; QR functions access the correct memory addresses.

SECTION "QR Code WRAM", WRAM0

; buffer for tiles that are visible on screen (20×18 = 360 bytes)
wTileMap:: ds 360

; QR Code critical variables (defined outside UNION to prevent corruption)
; CRITICAL: These MUST match the order and position in ram/wram.asm lines 166-167
; The PlaceDataModules code uses these symbol addresses from ram/wram.asm!
wQRModuleCount:: ds 1          ; Module count (29 for V3) - persistent across matrix operations
wQRCachedModuleCount:: ds 1    ; Cached module count for data placement zigzag loop

; QR Code buffers overlaying a 480-byte buffer (UNION structure from ram/wram.asm)
; This layout MUST; buffer for tiles that are visible on screen
UNION
; Placeholder for wTileMapBackup compatibility (480 bytes)
wTileMapBackup:: ds 480

NEXTU
INCLUDE "ram/qr_wram.inc"
ENDU

; Additional QR variables that aren't in qr_wram.inc
; CRITICAL: These must also be outside UNION to prevent buffer clears from overwriting
wCurrentQRVersionPtr:: ds 2    ; Address of descriptor (16-bit)
wCurrentQRVersionBank:: ds 1   ; Bank containing descriptor

; Bankswitch helper variables (must match ram/wram.asm lines 1025-1028)
wBankswitchHomeSavedROMBank:: db
wBankswitchHomeTemp:: db

; QR Test results counters (2 bytes: passed count, failed count)
wQRTestResults:: ds 2

SECTION "QR Test HRAM", HRAM

hLoadedROMBank:: db

; ============================================================================
; QR Code Implementation and Tests
; ============================================================================
; Note: These files define their own SECTION directives internally

; QR Macros (must be included before any QR code that uses them)
INCLUDE "macros/qr.asm"

INCLUDE "engine/qr/qr_version.asm"
IF DEF(QR_ENABLE_DEBUG_BUFFER)
INCLUDE "engine/qr/qr_version_debug.asm"
ENDC

; QR Matrix Generation (split into subsystems)
INCLUDE "engine/qr/qr_matrix_helpers.asm"
IF DEF(QR_ENABLE_DEBUG_BUFFER)
INCLUDE "engine/qr/qr_matrix_helpers_debug.asm"
ENDC

INCLUDE "engine/qr/qr_matrix_data.asm"
; Note: qr_matrix_data_debug.asm is conditionally included within qr_matrix_data.asm

INCLUDE "engine/qr/qr_matrix_mask.asm"
INCLUDE "engine/qr/qr_matrix_format.asm"
INCLUDE "engine/qr/qr_matrix.asm"
IF DEF(QR_ENABLE_DEBUG_BUFFER)
INCLUDE "engine/qr/qr_matrix_debug.asm"
ENDC

INCLUDE "engine/qr/qr_encode.asm"
INCLUDE "engine/qr/qr_url.asm"
INCLUDE "engine/qr/qr_ecc.asm"
; INCLUDE "engine/qr/qr_ecc_test.asm"  ; File removed - wQRTestResults defined above
INCLUDE "engine/qr/qr_startup_test.asm"
