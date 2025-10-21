; DMG-specific QR buffer assertions
; =================================
;
; This module documents the DMG-only buffer footprint for the QR pipeline.
; The DMG build must keep all transient QR data within the 480-byte
; wTileMapBackup union so the overworld tilemap can be restored cleanly.

DEF QR_DMG_URL_BYTES      EQU 47
DEF QR_DMG_CODEWORD_BYTES EQU 70
DEF QR_DMG_MATRIX_BYTES   EQU 106
DEF QR_DMG_TILE_BYTES     EQU 16
DEF QR_DMG_SCRATCH_BYTES  EQU 4

DEF QR_DMG_TOTAL_BYTES EQU QR_DMG_URL_BYTES + QR_DMG_CODEWORD_BYTES + QR_DMG_MATRIX_BYTES + QR_DMG_TILE_BYTES + QR_DMG_SCRATCH_BYTES
DEF QR_DMG_BUDGET_BYTES EQU 480
DEF QR_DMG_HEADROOM     EQU QR_DMG_BUDGET_BYTES - QR_DMG_TOTAL_BYTES

; Buffer size assertion (enforces 480B union limit)
ASSERT QR_DMG_TOTAL_BYTES <= QR_DMG_BUDGET_BYTES, "QR DMG buffers exceed wTileMapBackup union; reduce allocations."

; Bank alignment notes:
; - QR engine code is spread across HOME and ROMX sections
; - No explicit bank boundaries required (all code < 16KB total)
; - When CGB V5/V11 support arrives, WRAM banking will require:
;   * WRAMX sections for extended buffers (V5: 791B, V11: 5132B)
;   * rSVBK register switches for banked WRAM access
;   * IF DEF(_CGB) guards around all banked WRAM operations
