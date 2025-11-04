; QR Code Generator Macros
; ========================
;
; Bank-switching and memory access helpers for the QR pipeline.
; Phase 2: Stubs for future CGB WRAM banking (not yet implemented).

; ============================================================
; Debug Instrumentation
; ============================================================
; Conditional compilation support for debugging breadcrumbs.
; Define QR_DEBUG in build to enable instrumentation.

; Write a breadcrumb value to a debug address
; Usage: qr_breadcrumb $AA, $c500
; Destroys: nothing (saves/restores af)
MACRO qr_breadcrumb
IF DEF(QR_DEBUG)
	push af
	ld a, \1
	ld [\2], a
	pop af
ENDC
ENDM


; ============================================================
; ROM Bank Switching
; ============================================================
; Current QR code uses existing farcall/homecall macros from
; macros/farcall.asm. No QR-specific ROM helpers needed.


; ============================================================
; WRAM Bank Switching (CGB-only, Phase 4+)
; ============================================================
; These macros will be implemented when V5/V11 extended buffers
; are introduced. DMG V3 uses WRAM0 exclusively and does not
; require banking.

; Switch WRAM bank for CGB extended QR buffers
; Usage: switch_wram_bank 1
; Destroys: a
; Note: Only available when _CGB is defined
MACRO switch_wram_bank
IF DEF(_CGB)
	ld a, \1
	ldh [rSVBK], a  ; Set WRAM bank (CGB only)
ELSE
	; DMG builds: no-op (all WRAM is bank 0)
	FAIL "switch_wram_bank called in non-CGB build"
ENDC
ENDM


; Restore WRAM bank to bank 0 (default)
; Usage: restore_wram_bank
; Destroys: a
MACRO restore_wram_bank
IF DEF(_CGB)
	xor a           ; Bank 0
	ldh [rSVBK], a
ELSE
	; DMG builds: no-op
	FAIL "restore_wram_bank called in non-CGB build"
ENDC
ENDM


; ============================================================
; VRAM Bank Switching (CGB-only, Phase 4+)
; ============================================================
; CGB VRAM has two banks (8KB each). QR tile uploads may use
; bank 1 for double-buffering or extended tile storage.

; Switch VRAM bank for CGB tile uploads
; Usage: switch_vram_bank 1
; Destroys: a
MACRO switch_vram_bank
IF DEF(_CGB)
	ld a, \1
	ldh [rVBK], a   ; Set VRAM bank (0 or 1)
ELSE
	; DMG builds: VRAM is always bank 0
	FAIL "switch_vram_bank called in non-CGB build"
ENDC
ENDM


; Restore VRAM bank to bank 0 (default)
; Usage: restore_vram_bank
; Destroys: a
MACRO restore_vram_bank
IF DEF(_CGB)
	xor a           ; Bank 0
	ldh [rVBK], a
ELSE
	; DMG builds: no-op
	FAIL "restore_vram_bank called in non-CGB build"
ENDC
ENDM


; ============================================================
; Future Use Cases
; ============================================================
; When V5/V11 support is implemented (Phase 4+):
;
; 1. Extended buffer staging:
;    - Allocate wQRMatrix_V5 in WRAMX bank 1 (172 bytes)
;    - Allocate wQRMatrix_V11 in WRAMX bank 1 (466 bytes)
;    - Use switch_wram_bank before accessing extended buffers
;
; 2. CGB tile uploads:
;    - Stream tiles to VRAM bank 1 for double-buffering
;    - Swap visible bank after complete frame is ready
;    - Reduces flicker during multi-frame QR generation
;
; 3. Example usage:
;      IF DEF(QR_ENABLE_EXTENDED_VERSIONS)
;          switch_wram_bank 1
;          ld hl, wQRMatrix_V5
;          call ProcessExtendedMatrix
;          restore_wram_bank
;      ENDC
