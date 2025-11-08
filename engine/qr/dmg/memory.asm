; DMG-specific QR buffer assertions
; =================================
;
; This module documents the DMG-only buffer footprint for the QR pipeline.
; The DMG build must keep all transient QR data within the 480-byte
; wTileMapBackup union so the overworld tilemap can be restored cleanly.

DEF QR_DMG_URL_BYTES      EQU 64   ; Expanded headroom for compressed URLs
DEF QR_DMG_CODEWORD_BYTES EQU 70  ; 44 data + 26 ECC bytes
DEF QR_DMG_MATRIX_BYTES   EQU 106 ; 29×29 = 841 bits = 106 bytes
DEF QR_DMG_TILE_BYTES     EQU 16  ; Staging buffer for tile conversion
DEF QR_DMG_SCRATCH_BYTES  EQU 4   ; Encoder state variables

DEF QR_DMG_TOTAL_BYTES EQU QR_DMG_URL_BYTES + QR_DMG_CODEWORD_BYTES + QR_DMG_MATRIX_BYTES + QR_DMG_TILE_BYTES + QR_DMG_SCRATCH_BYTES
DEF QR_DMG_BUDGET_BYTES EQU 480
DEF QR_DMG_HEADROOM     EQU QR_DMG_BUDGET_BYTES - QR_DMG_TOTAL_BYTES

; Buffer size assertion (enforces 480B union limit)
; New total: 78 + 70 + 106 + 16 + 4 = 274 bytes (57% of budget, 206 bytes headroom)
ASSERT QR_DMG_TOTAL_BYTES <= QR_DMG_BUDGET_BYTES, "QR DMG buffers exceed wTileMapBackup union; reduce allocations."

; Bank alignment notes:
; - QR engine code is spread across HOME and ROMX sections
; - No explicit bank boundaries required (all code < 16KB total)
; - V3 only – higher versions are intentionally out of scope
