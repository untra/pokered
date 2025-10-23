; QR Code Constants and Tables
; =============================
;
; This file contains constants and lookup tables needed for QR code generation.
; Version-specific constants are in data/qr/qr_version_constants.asm (EQU only).
; Version-specific data/sections are in data/qr/qr_version_data.asm (SECTION + data).

INCLUDE "data/qr/qr_version_constants.asm"


; ============================================================
; QR CODE VERSION 3 SPECIFICATIONS
; ============================================================

; Matrix dimensions
DEF QR_VERSION EQU QR_VERSION_ID_V3
DEF QR_SIZE EQU QR_V3_MODULE_COUNT               ; 29×29 modules
DEF QR_MATRIX_BYTES EQU QR_V3_MATRIX_BYTES       ; (29*29 + 7) / 8 = 106 bytes

; Data capacity
DEF QR_DATA_CAPACITY EQU QR_V3_TOTAL_DATA      ; bytes of data
DEF QR_ECC_CAPACITY EQU QR_V3_TOTAL_ECC        ; bytes of error correction
DEF QR_TOTAL_CODEWORDS EQU QR_V3_TOTAL_CODEWORDS

; Error correction level
DEF QR_ERROR_LEVEL_L EQU %01     ; ~7% error recovery

; Alignment pattern
DEF QR_ALIGNMENT_POS EQU 20      ; Center position (20, 20) for V3

; Number of blocks
DEF QR_NUM_BLOCKS EQU QR_V3_BLOCK_COUNT


; ============================================================
; ENCODING CONSTANTS
; ============================================================

; Mode indicators (4 bits each)
DEF QR_MODE_NUMERIC EQU %0001        ; Numeric mode
DEF QR_MODE_ALPHANUMERIC EQU %0010   ; Alphanumeric mode (we use this)
DEF QR_MODE_BYTE EQU %0100           ; Byte mode
DEF QR_MODE_KANJI EQU %1000          ; Kanji mode

; Character count indicator length (for Version 3)
DEF QR_CHARCOUNT_BITS EQU 9      ; 9 bits for character count

; URL constraints
DEF QR_URL_MAX_LENGTH EQU 47     ; Maximum URL length (V3 alphanumeric)

; Padding bytes
DEF QR_PAD_BYTE_1 EQU $EC
DEF QR_PAD_BYTE_2 EQU $11


; ============================================================
; ALPHANUMERIC CHARACTER TABLE
; ============================================================

; Include guard for data sections (can't be included multiple times)
IF !DEF(QR_CONSTANTS_DATA_INCLUDED)
DEF QR_CONSTANTS_DATA_INCLUDED EQU 1

; 45-character alphanumeric table for QR codes
; Characters are indexed 0-44
AlphanumericTable:
	; 0-9: values 0-9
	db "0123456789"

	; A-Z: values 10-35
	db "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

	; Special characters: values 36-44
	db " "        ; 36: space
	db "$"        ; 37
	db "%"        ; 38
	db "*"        ; 39
	db "+"        ; 40
	db "-"        ; 41
	db "."        ; 42
	db "/"        ; 43
	db ":"        ; 44

AlphanumericTableEnd:
AlphanumericTableLength EQU AlphanumericTableEnd - AlphanumericTable

; Quick lookup for common characters
DEF CHAR_0 EQU 0
DEF CHAR_9 EQU 9
DEF CHAR_A EQU 10
DEF CHAR_Z EQU 35
DEF CHAR_SPACE EQU 36
DEF CHAR_SLASH EQU 43
DEF CHAR_COLON EQU 44


; ============================================================
; MASKING CONSTANTS
; ============================================================

; Number of mask patterns
DEF QR_NUM_MASKS EQU 8

; Mask pattern IDs
DEF QR_MASK_0 EQU 0  ; (row + col) % 2 == 0
DEF QR_MASK_1 EQU 1  ; row % 2 == 0
DEF QR_MASK_2 EQU 2  ; col % 3 == 0
DEF QR_MASK_3 EQU 3  ; (row + col) % 3 == 0
DEF QR_MASK_4 EQU 4  ; (row/2 + col/3) % 2 == 0
DEF QR_MASK_5 EQU 5  ; (row*col) % 2 + (row*col) % 3 == 0
DEF QR_MASK_6 EQU 6  ; ((row*col) % 2 + (row*col) % 3) % 2 == 0
DEF QR_MASK_7 EQU 7  ; ((row+col) % 2 + (row*col) % 3) % 2 == 0


; ============================================================
; PENALTY SCORING CONSTANTS
; ============================================================

; Penalty for consecutive modules
DEF QR_PENALTY_CONSECUTIVE_BASE EQU 3
DEF QR_PENALTY_CONSECUTIVE_ADD EQU 1

; Penalty for 2×2 blocks
DEF QR_PENALTY_BLOCK EQU 3

; Penalty for specific patterns
DEF QR_PENALTY_PATTERN EQU 40

; Penalty for dark/light imbalance
DEF QR_PENALTY_BALANCE_MULT EQU 10


; ============================================================
; DISPLAY CONSTANTS
; ============================================================

; Tile display configuration
DEF QR_TILE_WIDTH EQU QR_V3_TILE_WIDTH        ; 4 tiles wide (4×8 = 32 pixels)
DEF QR_TILE_HEIGHT EQU QR_V3_TILE_HEIGHT      ; 4 tiles high (4×8 = 32 pixels)
DEF QR_NUM_TILES EQU QR_TILE_WIDTH * QR_TILE_HEIGHT

; Tile buffer size
DEF QR_TILE_BUFFER_SIZE EQU QR_V3_TILE_BUFFER_BYTES  ; 16 tiles × 16 bytes

; Display position (centered on Game Boy screen)
; Screen is 20×18 tiles (160×144 pixels)
DEF QR_DISPLAY_ROW EQU 6       ; Start at row 6 (centered vertically)
DEF QR_DISPLAY_COL EQU 8       ; Start at column 8 (centered horizontally)

; Border configuration
DEF QR_BORDER_SIZE EQU 3       ; 3-pixel white border (quiet zone)


; ============================================================
; MEMORY LAYOUT CONSTANTS
; ============================================================

; RAM buffer sizes (defined in ram/wram.asm)
DEF WQRURLBUFFER_SIZE EQU QR_V3_MAX_CHARS      ; URL string buffer (characters)
DEF WQRCODEWORDS_SIZE EQU QR_V3_TOTAL_CODEWORDS
DEF WQRMATRIX_SIZE EQU QR_V3_MATRIX_BYTES
DEF WQRTILEBUFFER_SIZE EQU QR_V3_TILE_BUFFER_BYTES
DEF WQRECCWORKSPACE_SIZE EQU 100  ; Temporary ECC workspace

; Total RAM usage: 47 + 70 + 106 + 256 + 100 = 579 bytes
; But we use UNION overlay, so actual usage ≈ 479 bytes


; ============================================================
; ERROR CODES
; ============================================================

DEF QR_ERROR_NONE EQU $00
DEF QR_ERROR_INVALID_SPECIES EQU $01
DEF QR_ERROR_BUFFER_OVERFLOW EQU $02
DEF QR_ERROR_ENCODING_FAILED EQU $03
DEF QR_ERROR_ECC_FAILED EQU $04
DEF QR_ERROR_MATRIX_FAILED EQU $05
DEF QR_ERROR_DISPLAY_FAILED EQU $06
DEF QR_ERROR_INVALID_CHARACTER EQU $07


; ============================================================
; BIT MANIPULATION HELPERS
; ============================================================

; Bit masks for individual bits (0-7)
DEF BIT_0 EQU %00000001
DEF BIT_1 EQU %00000010
DEF BIT_2 EQU %00000100
DEF BIT_3 EQU %00001000
DEF BIT_4 EQU %00010000
DEF BIT_5 EQU %00100000
DEF BIT_6 EQU %01000000
DEF BIT_7 EQU %10000000

; Bit masks table (for indexing)
BitMasks:
	db BIT_0, BIT_1, BIT_2, BIT_3
	db BIT_4, BIT_5, BIT_6, BIT_7


; ============================================================
; MODULE TYPES (for matrix generation)
; ============================================================

DEF MODULE_LIGHT EQU 0      ; Light module (white)
DEF MODULE_DARK EQU 1       ; Dark module (black)
DEF MODULE_RESERVED EQU -1  ; Reserved (not data)


; ============================================================
; FINDER PATTERN CONSTANTS
; ============================================================

; Finder pattern is 7×7
DEF FINDER_SIZE EQU 7

; Finder locations (top-left corners)
DEF FINDER_TOP_LEFT_ROW EQU 0
DEF FINDER_TOP_LEFT_COL EQU 0

DEF FINDER_TOP_RIGHT_ROW EQU 0
DEF FINDER_TOP_RIGHT_COL EQU 22  ; 29 - 7

DEF FINDER_BOTTOM_LEFT_ROW EQU 22  ; 29 - 7
DEF FINDER_BOTTOM_LEFT_COL EQU 0


; ============================================================
; TIMING PATTERN CONSTANTS
; ============================================================

; Timing patterns are at row/column 6
DEF TIMING_ROW EQU 6
DEF TIMING_COL EQU 6

; Timing pattern range (between finders + separators)
DEF TIMING_START EQU 8   ; Start after separator
DEF TIMING_END EQU 20    ; End before separator


; ============================================================
; ALIGNMENT PATTERN CONSTANTS
; ============================================================

; Alignment pattern is 5×5
DEF ALIGNMENT_SIZE EQU 5
DEF ALIGNMENT_CENTER_ROW EQU 20
DEF ALIGNMENT_CENTER_COL EQU 20


; ============================================================
; FORMAT INFORMATION CONSTANTS
; ============================================================

; Format information is 15 bits
DEF FORMAT_INFO_BITS EQU 15

; Format for Error Level L + mask pattern
; Format = (ErrorLevel << 3) | MaskPattern
; For Level L (01): format_data = (1 << 3) | mask = 8 | mask

; BCH error correction for format info
DEF FORMAT_BCH_POLY EQU $537  ; BCH generator polynomial for format


; ============================================================
; GALOIS FIELD CONSTANTS
; ============================================================

; GF(256) primitive polynomial: 0x11D
; Binary: 100011101 = x^8 + x^4 + x^3 + x^2 + 1
DEF GF_PRIMITIVE_POLY EQU $11D

; Generator element (α)
DEF GF_GENERATOR EQU 2


; ============================================================
; FORMAT INFORMATION TABLE
; ============================================================

; QR Code Format Information Lookup Table
; AUTO-GENERATED by tools/qr_gen_format_table.py
; Format strings for Error Level L (01) with mask patterns 0-7
; Each entry is a 15-bit value stored as 2 bytes (little-endian)

QRFormatStrings:
	db $C4, $77  ; Mask 0: format = 0x77C4
	db $F3, $72  ; Mask 1: format = 0x72F3
	db $AA, $7D  ; Mask 2: format = 0x7DAA
	db $9D, $78  ; Mask 3: format = 0x789D
	db $2F, $66  ; Mask 4: format = 0x662F
	db $18, $63  ; Mask 5: format = 0x6318
	db $41, $6C  ; Mask 6: format = 0x6C41
	db $76, $69  ; Mask 7: format = 0x6976


ENDC ; QR_CONSTANTS_DATA_INCLUDED

; ============================================================
; USAGE NOTES
; ============================================================
;
; Include this file in your QR code modules:
;   INCLUDE "data/qr/qr_constants.asm"
;
; Example usage:
;   ld a, QR_MODE_ALPHANUMERIC  ; Load mode indicator
;   ld hl, AlphanumericTable    ; Load table address
;   ld b, QR_SIZE               ; Load matrix size
;
; ============================================================
