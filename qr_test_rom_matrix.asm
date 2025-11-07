; QR Code Matrix Generation Test ROM
; ===================================
; Minimal ROM dedicated to testing QR matrix generation implementation
; This ROM boots → loads test codewords → generates matrix → halts
; PyBoy test will inspect wQRMatrix to verify correctness

; Hardware constants are included via includes.asm (see Makefile -P flag)
; No need to redefine them here

; ============================================================================
; Header Section
; ============================================================================

SECTION "Header", ROM0[$0100]
	nop
	jp Start

	; Nintendo Logo (required for valid ROM)
	ds $150 - $104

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

	; Initialize stack pointer
	ld sp, $fffe

	; Turn off LCD for VRAM access
	call WaitVBlank
	xor a
	ldh [rLCDC], a

	; Clear test complete flag
	xor a
	ld [wTestComplete], a

	; Load current version descriptor (required for matrix generation)
	call LoadCurrentVersion

	; Load test codewords from fixture into wQRCodewords
	; Using Bulbasaur test case by default
	ld hl, TestCodewordsBulbasaur
	ld de, wQRCodewords
	ld bc, 70  ; 44 data + 26 ECC
	call Memcpy

	; Generate QR matrix (THE TEST!)
	call GenerateQRMatrix

	; Set completion flag for PyBoy to detect
	ld a, $42  ; Magic value
	ld [wTestComplete], a

	; Infinite halt loop - PyBoy will inspect memory now
.halt:
	halt
	nop
	jr .halt

; ============================================================================
; Helper Functions
; ============================================================================

WaitVBlank:
	ldh a, [rLY]
	cp 144
	jr c, WaitVBlank
	ret

; Memory copy function
; hl = source, de = destination, bc = length
Memcpy:
	ld a, b
	or c
	ret z
.loop:
	ld a, [hli]
	ld [de], a
	inc de
	dec bc
	ld a, b
	or c
	jr nz, .loop
	ret

; ============================================================================
; QR Version Data (SECTION + data - include exactly ONCE)
; ============================================================================

; Include version data first (defines SECTION "QR Version Descriptors")
; This must be included before engine files to avoid section conflicts
INCLUDE "data/qr/qr_version_data.asm"

; ============================================================================
; QR Engine Implementation
; ============================================================================

; Engine files internally include data/qr/qr_constants.asm which includes
; data/qr/qr_version_constants.asm (EQU only). This is safe because:
; - qr_version_constants.asm contains ONLY EQU definitions (no SECTION, no data)
; - EQU definitions can be safely included multiple times
; - qr_version_data.asm (SECTION + data) is included only once above

INCLUDE "engine/qr/qr_version.asm"
INCLUDE "engine/qr/qr_matrix.asm"

; ============================================================================
; Test Data
; ============================================================================

; Include test fixtures (codewords for each test case)
INCLUDE "data/qr/test_fixtures_v3.asm"

; ============================================================================
; RAM Section
; ============================================================================

SECTION "QR Test RAM", WRAM0

; QR working buffers (must match main codebase layout)
wQRCodewords:: ds 70          ; Data (44) + ECC (26) codewords
wQRMatrix:: ds 106            ; 29×29 modules packed into bytes
wQRPairCount:: ds 1           ; Temp storage for pair count
wQRCharCount:: ds 1           ; Temp storage for character count
wQRBitPosition:: ds 1         ; Bit position tracker
wQRCurrentByte:: ds 1         ; Current byte being processed
wQRRowBuffer:: ds 32          ; Row buffer for matrix operations
wCurrentQRVersionPtr:: ds 2   ; Pointer to current version descriptor
wCurrentQRVersionBank:: ds 1  ; Bank containing descriptor (Phase 5)

; Performance measurement breadcrumbs (debug only)
wQRDebugFrameStart:: ds 1     ; rDIV value at start of CalculatePenalty
wQRDebugFrameEnd:: ds 1       ; rDIV value at end of CalculatePenalty
wQRDebugRule1Start:: ds 1     ; rDIV at start of Rule 1
wQRDebugRule1End:: ds 1       ; rDIV at end of Rule 1
wQRDebugRule2Start:: ds 1     ; rDIV at start of Rule 2
wQRDebugRule2End:: ds 1       ; rDIV at end of Rule 2
wQRDebugRule3Start:: ds 1     ; rDIV at start of Rule 3
wQRDebugRule3End:: ds 1       ; rDIV at end of Rule 3
wQRDebugRule4Start:: ds 1     ; rDIV at start of Rule 4
wQRDebugRule4End:: ds 1       ; rDIV at end of Rule 4

wTestComplete:: ds 1          ; Test completion flag

; ============================================================================
; End of ROM
; ============================================================================
