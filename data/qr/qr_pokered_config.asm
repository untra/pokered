; ==============================================================================
; QR Code Library Configuration - Pokemon Red
; ==============================================================================
; This file defines user-configurable constants for the Game Boy QR code library.
; Customize these values to integrate the QR system into your game.
;
; For detailed integration instructions, see: docs/QR_LIBRARY_INTEGRATION.md
; ==============================================================================

; ------------------------------------------------------------------------------
; VRAM Configuration
; ------------------------------------------------------------------------------
; Controls where QR code tiles and tilemap data are written.
;
; QR_VRAM_TILE_BASE: Base address where 16 QR tiles (256 bytes) are written
;   Valid values: vChars0 ($8000), vChars1 ($8800), vChars2 ($9000)
;   Default: vChars0
;
; QR_VRAM_TILEMAP_BASE: Tilemap base address for QR display
;   Valid values: vBGMap0 ($9800), vBGMap1 ($9C00)
;   Default: vBGMap0

DEF QR_VRAM_TILE_BASE     EQU $8000   ; vChars0 - Tile data base
DEF QR_VRAM_TILEMAP_BASE  EQU $9800   ; vBGMap0 - Tilemap base

; ------------------------------------------------------------------------------
; Screen Position Configuration
; ------------------------------------------------------------------------------
; Controls where the QR code appears on screen.
; QR code is 4x4 tiles (32x32 pixels on screen).
;
; QR_DISPLAY_ROW: Tilemap row (0-14 for 4x4 QR, leaves room at bottom)
;   Default: 6 (vertically centered: (18 - 4) / 2 = 7, using 6)
;
; QR_DISPLAY_COL: Tilemap column (0-16 for 4x4 QR, leaves room at right)
;   Default: 8 (horizontally centered: (20 - 4) / 2 = 8)

DEF QR_DISPLAY_ROW        EQU 6         ; Start row (0-14)
DEF QR_DISPLAY_COL        EQU 8         ; Start column (0-16)

; ------------------------------------------------------------------------------
; URL Configuration
; ------------------------------------------------------------------------------
; Defines the base URL for your game's QR codes.
; Format: {QR_BASE_URL}{op}/{XXYY}/{payload_hex}
; Example: HTTP://GBQR.US/GAME01/ABC4/001C4E
;
; Guidelines:
;   - Include game/version identifier in base URL (e.g., /GAME0)
;   - Keep base URL short to maximize payload capacity
;   - V3-L QR spec: 77 alphanumeric characters maximum (ISO/IEC 18004)
;   - WRAM constraint: 63 characters default (QR_URL_BUFFER_SIZE - 1 for null)
;   - Fixed overhead: 7 characters (op + separators + player ID hex)
;   - Character budget (default): 63 - base - 7 = payload chars (÷2 for bytes)
;   - Example (21-char base): (63 - 21 - 7) / 2 = 17 bytes payload
;   - To use full 77 chars: increase QR_URL_BUFFER_SIZE to 77+
;
; QR_BASE_URL: String literal (no quotes in DEF, used in data section)
; QR_BASE_URL_LENGTH: Length of base URL string

DEF QR_BASE_URL           EQUS "HTTP://GBQR.US/GAME0"  ; 20 characters
DEF QR_BASE_URL_LENGTH    EQU 20

; ------------------------------------------------------------------------------
; Display Settings
; ------------------------------------------------------------------------------
; QR_BG_PALETTE: DMG background palette register value
;   Format: %33221100 (2 bits per color: 11=black, 10=dark, 01=light, 00=white)
;   Default: %11100100 (3=black, 2=dark gray, 1=light gray, 0=white)
;   Used for: QR code foreground/background contrast

DEF QR_BG_PALETTE         EQU %11100100  ; Black/dark/light/white

; ------------------------------------------------------------------------------
; RAM Configuration
; ------------------------------------------------------------------------------
; Controls RAM buffer sizes and optional features.
;
; QR_URL_BUFFER_SIZE: Size of wQRURLBuffer in bytes
;   Minimum: 48 bytes (47 chars + null, minimal payload)
;   Default: 64 bytes (63 chars + null, 17-byte payload with 21-char base)
;   Maximum recommended: 77+ bytes (matches V3-L QR spec, 24-byte payload)
;   Trade-off: Smaller = less RAM but smaller payload
;               Larger = more payload but higher RAM cost
;
; QR_ENABLE_DEBUG_BUFFER: Enable 53-byte debug buffer (40-byte coords + 13-byte instrumentation)
;   0 = Disabled (saves 53 bytes RAM, use for production)
;   1 = Enabled (allocates wQRDebugCoords + wQRDebugInstrumentation for debugging)

DEF QR_URL_BUFFER_SIZE    EQU 64        ; URL buffer (48-64 bytes)
DEF QR_ENABLE_DEBUG_BUFFER EQU 0        ; Debug buffer (0=off, 1=on) - Production: disabled

; QR_DEBUG_STOP_AFTER_PHASE: Stop matrix generation at specific phase for visual inspection
;   0 = Run to completion (normal operation - production default)
;   1 = Stop after ClearMatrix (should show blank screen)
;   2 = Stop after PlaceFinderPatterns (should show 3 finder patterns)
;   3 = Stop after PlaceSeparators (should show finders + white separators)
;   4 = Stop after PlaceTimingPatterns (should show + timing lines)
;   5 = Stop after PlaceAlignmentPattern (should show + alignment pattern)
;   6 = Stop after PlaceDataModules (should show + data bits)
;   7 = Stop after ApplyFixedMask (should show + mask applied)
;   8 = Stop after WriteFormatInfo (should show complete QR code)
DEF QR_DEBUG_STOP_AFTER_PHASE EQU 0     ; Production: run full pipeline

; ==============================================================================
; RAM Footprint Summary (V3-L DMG)
; ==============================================================================
; Standard configuration (debug off, 64-byte URL buffer):
;   wQRURLBuffer:     64 bytes  (input URL, 63 chars + null)
;   wQRCodewords:     70 bytes  (55 data + 15 ECC)
;   wQRMatrix:       106 bytes  (29x29 packed bits)
;   wQRRowBuffer:     32 bytes  (penalty scoring, V3 only)
;   wQRTileBuffer:    16 bytes  (streaming tile converter)
;   Scratch vars:      9 bytes  (9 single-byte counters/temps)
;   Version pointer:   3 bytes  (far pointer to descriptor)
;   Debug buffer:      0 bytes  (disabled)
;   ----------------------------------------
;   TOTAL:           300 bytes
;
; Minimal configuration (debug off, 48-byte URL buffer):
;   wQRURLBuffer:     48 bytes  (47 chars + null, minimal payload)
;   (other buffers same as above)
;   ----------------------------------------
;   TOTAL:           284 bytes
;
; Maximum configuration (debug off, 77-byte URL buffer):
;   wQRURLBuffer:     77 bytes  (76 chars + null, matches V3-L spec)
;   (other buffers same as above)
;   ----------------------------------------
;   TOTAL:           313 bytes
;
; Memory overlay: QR buffers use wTileMapBackup (480-byte budget)
; ==============================================================================

; ==============================================================================
; URL Format Specification
; ==============================================================================
; The BuildQRURL function constructs URLs in this format:
;   {QR_BASE_URL}{operation}/{player_hex}/{payload_hex}
;
; Components:
;   base_url:    Game-specific URL with game identifier (configurable above)
;   operation:   1 ASCII character (0-9, A-F) - game-defined operation code
;                Examples: 1=share Pokemon, H=high score, P=player profile
;   player_hex:  4 hex characters (2 bytes) - unique player identifier
;                Example: ABC4 = player ID 0xABC4 (44996 decimal)
;   payload_hex: Variable-length hex string - game-contextual data
;                Default: (63 - base_len - 7) / 2 bytes
;                Example: 001C4E = 3 bytes of game data
;
; Character Budget (Default: 63 chars, V3-L spec: 77 chars):
;   Base URL:     QR_BASE_URL_LENGTH (21 chars default)
;   Operation:    1 char
;   Separator:    1 char (/)
;   Player ID:    4 chars (2 bytes hex)
;   Separator:    1 char (/)
;   Payload:      (default) 63 - 21 - 7 = 35 chars (17 bytes hex data)
;   ----------------------------------------
;   TOTAL:        ≤ 63 chars (default), ≤ 77 chars (V3-L QR spec limit)
;
; Examples:
;   Pokemon sharing:    HTTP://GBQR.US/GAME01/ABC4/001C4E
;   High score:         HTTP://GBQR.US/TETRIS H/1234/09C4
; ==============================================================================
