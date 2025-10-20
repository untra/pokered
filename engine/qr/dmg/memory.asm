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

ASSERT QR_DMG_TOTAL_BYTES <= QR_DMG_BUDGET_BYTES, "QR DMG buffers exceed wTileMapBackup union; reduce allocations."
