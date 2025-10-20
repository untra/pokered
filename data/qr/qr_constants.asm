; QR Code Constants and Tables
; =============================
;
; This file contains constants and lookup tables needed for QR code generation.
; Version-specific data now lives in data/qr/qr_versions.asm so the runtime can
; select alternate descriptors in future phases.

INCLUDE "data/qr/qr_versions.asm"


; ============================================================
; QR CODE VERSION 3 SPECIFICATIONS
; ============================================================

; Matrix dimensions
QR_VERSION EQU QR_VERSION_DEFAULT_ID
QR_SIZE EQU QR_V3_MODULE_COUNT               ; 29×29 modules
QR_MATRIX_BYTES EQU QR_V3_MATRIX_BYTES       ; (29*29 + 7) / 8 = 106 bytes

; Data capacity
QR_DATA_CAPACITY EQU QR_V3_TOTAL_DATA      ; bytes of data
QR_ECC_CAPACITY EQU QR_V3_TOTAL_ECC        ; bytes of error correction
QR_TOTAL_CODEWORDS EQU QR_V3_TOTAL_CODEWORDS

; Error correction level
QR_ERROR_LEVEL_L EQU %01     ; ~7% error recovery

; Alignment pattern
QR_ALIGNMENT_POS EQU 20      ; Center position (20, 20) for V3

; Number of blocks
QR_NUM_BLOCKS EQU QR_V3_BLOCK_COUNT


; ============================================================
; ENCODING CONSTANTS
; ============================================================

; Mode indicators (4 bits each)
QR_MODE_NUMERIC EQU %0001        ; Numeric mode
QR_MODE_ALPHANUMERIC EQU %0010   ; Alphanumeric mode (we use this)
QR_MODE_BYTE EQU %0100           ; Byte mode
QR_MODE_KANJI EQU %1000          ; Kanji mode

; Character count indicator length (for Version 3)
QR_CHARCOUNT_BITS EQU 9      ; 9 bits for character count

; URL constraints
QR_URL_MAX_LENGTH EQU 47     ; Maximum URL length (V3 alphanumeric)

; Padding bytes
QR_PAD_BYTE_1 EQU $EC
QR_PAD_BYTE_2 EQU $11


; ============================================================
; ALPHANUMERIC CHARACTER TABLE
; ============================================================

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
CHAR_0 EQU 0
CHAR_9 EQU 9
CHAR_A EQU 10
CHAR_Z EQU 35
CHAR_SPACE EQU 36
CHAR_SLASH EQU 43
CHAR_COLON EQU 44


; ============================================================
; MASKING CONSTANTS
; ============================================================

; Number of mask patterns
QR_NUM_MASKS EQU 8

; Mask pattern IDs
QR_MASK_0 EQU 0  ; (row + col) % 2 == 0
QR_MASK_1 EQU 1  ; row % 2 == 0
QR_MASK_2 EQU 2  ; col % 3 == 0
QR_MASK_3 EQU 3  ; (row + col) % 3 == 0
QR_MASK_4 EQU 4  ; (row/2 + col/3) % 2 == 0
QR_MASK_5 EQU 5  ; (row*col) % 2 + (row*col) % 3 == 0
QR_MASK_6 EQU 6  ; ((row*col) % 2 + (row*col) % 3) % 2 == 0
QR_MASK_7 EQU 7  ; ((row+col) % 2 + (row*col) % 3) % 2 == 0


; ============================================================
; PENALTY SCORING CONSTANTS
; ============================================================

; Penalty for consecutive modules
QR_PENALTY_CONSECUTIVE_BASE EQU 3
QR_PENALTY_CONSECUTIVE_ADD EQU 1

; Penalty for 2×2 blocks
QR_PENALTY_BLOCK EQU 3

; Penalty for specific patterns
QR_PENALTY_PATTERN EQU 40

; Penalty for dark/light imbalance
QR_PENALTY_BALANCE_MULT EQU 10


; ============================================================
; DISPLAY CONSTANTS
; ============================================================

; Tile display configuration
QR_TILE_WIDTH EQU QR_V3_TILE_WIDTH        ; 4 tiles wide (4×8 = 32 pixels)
QR_TILE_HEIGHT EQU QR_V3_TILE_HEIGHT      ; 4 tiles high (4×8 = 32 pixels)
QR_NUM_TILES EQU QR_TILE_WIDTH * QR_TILE_HEIGHT

; Tile buffer size
QR_TILE_BUFFER_SIZE EQU QR_V3_TILE_BUFFER_BYTES  ; 16 tiles × 16 bytes

; Display position (centered on Game Boy screen)
; Screen is 20×18 tiles (160×144 pixels)
QR_DISPLAY_ROW EQU 6       ; Start at row 6 (centered vertically)
QR_DISPLAY_COL EQU 8       ; Start at column 8 (centered horizontally)

; Border configuration
QR_BORDER_SIZE EQU 3       ; 3-pixel white border (quiet zone)


; ============================================================
; MEMORY LAYOUT CONSTANTS
; ============================================================

; RAM buffer sizes (defined in ram/wram.asm)
WQRURLBUFFER_SIZE EQU QR_V3_MAX_CHARS      ; URL string buffer (characters)
WQRCODEWORDS_SIZE EQU QR_V3_TOTAL_CODEWORDS
WQRMATRIX_SIZE EQU QR_V3_MATRIX_BYTES
WQRTILEBUFFER_SIZE EQU QR_V3_TILE_BUFFER_BYTES
WQRECCWORKSPACE_SIZE EQU 100  ; Temporary ECC workspace

; Total RAM usage: 47 + 70 + 106 + 256 + 100 = 579 bytes
; But we use UNION overlay, so actual usage ≈ 479 bytes


; ============================================================
; ERROR CODES
; ============================================================

QR_ERROR_NONE EQU $00
QR_ERROR_INVALID_SPECIES EQU $01
QR_ERROR_BUFFER_OVERFLOW EQU $02
QR_ERROR_ENCODING_FAILED EQU $03
QR_ERROR_ECC_FAILED EQU $04
QR_ERROR_MATRIX_FAILED EQU $05
QR_ERROR_DISPLAY_FAILED EQU $06
QR_ERROR_INVALID_CHARACTER EQU $07


; ============================================================
; BIT MANIPULATION HELPERS
; ============================================================

; Bit masks for individual bits (0-7)
BIT_0 EQU %00000001
BIT_1 EQU %00000010
BIT_2 EQU %00000100
BIT_3 EQU %00001000
BIT_4 EQU %00010000
BIT_5 EQU %00100000
BIT_6 EQU %01000000
BIT_7 EQU %10000000

; Bit masks table (for indexing)
BitMasks:
	db BIT_0, BIT_1, BIT_2, BIT_3
	db BIT_4, BIT_5, BIT_6, BIT_7


; ============================================================
; MODULE TYPES (for matrix generation)
; ============================================================

MODULE_LIGHT EQU 0      ; Light module (white)
MODULE_DARK EQU 1       ; Dark module (black)
MODULE_RESERVED EQU -1  ; Reserved (not data)


; ============================================================
; FINDER PATTERN CONSTANTS
; ============================================================

; Finder pattern is 7×7
FINDER_SIZE EQU 7

; Finder locations (top-left corners)
FINDER_TOP_LEFT_ROW EQU 0
FINDER_TOP_LEFT_COL EQU 0

FINDER_TOP_RIGHT_ROW EQU 0
FINDER_TOP_RIGHT_COL EQU 22  ; 29 - 7

FINDER_BOTTOM_LEFT_ROW EQU 22  ; 29 - 7
FINDER_BOTTOM_LEFT_COL EQU 0


; ============================================================
; TIMING PATTERN CONSTANTS
; ============================================================

; Timing patterns are at row/column 6
TIMING_ROW EQU 6
TIMING_COL EQU 6

; Timing pattern range (between finders + separators)
TIMING_START EQU 8   ; Start after separator
TIMING_END EQU 20    ; End before separator


; ============================================================
; ALIGNMENT PATTERN CONSTANTS
; ============================================================

; Alignment pattern is 5×5
ALIGNMENT_SIZE EQU 5
ALIGNMENT_CENTER_ROW EQU 20
ALIGNMENT_CENTER_COL EQU 20


; ============================================================
; FORMAT INFORMATION CONSTANTS
; ============================================================

; Format information is 15 bits
FORMAT_INFO_BITS EQU 15

; Format for Error Level L + mask pattern
; Format = (ErrorLevel << 3) | MaskPattern
; For Level L (01): format_data = (1 << 3) | mask = 8 | mask

; BCH error correction for format info
FORMAT_BCH_POLY EQU $537  ; BCH generator polynomial for format


; ============================================================
; GALOIS FIELD CONSTANTS
; ============================================================

; GF(256) primitive polynomial: 0x11D
; Binary: 100011101 = x^8 + x^4 + x^3 + x^2 + 1
GF_PRIMITIVE_POLY EQU $11D

; Generator element (α)
GF_GENERATOR EQU 2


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
