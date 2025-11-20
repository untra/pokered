; ==============================================================================
; QR Code Library Configuration - Pokemon Red/Blue Example
; ==============================================================================
; This is the configuration used by Pokemon Red and Blue for QR code generation.
; Copy this file to data/qr/qr_config.asm and customize for your game.
; ==============================================================================

; ------------------------------------------------------------------------------
; VRAM Configuration
; ------------------------------------------------------------------------------
; Pokemon uses standard VRAM regions for QR display

DEF QR_VRAM_TILE_BASE     EQU vChars0   ; $8000 - Standard tile region
DEF QR_VRAM_TILEMAP_BASE  EQU vBGMap0   ; $9800 - Primary tilemap

; ------------------------------------------------------------------------------
; Screen Position Configuration
; ------------------------------------------------------------------------------
; QR code centered on screen (4x4 tiles = 32x32 pixels)
; Screen is 20x18 tiles (160x144 pixels)
; Centered position: (20-4)/2 = 8 cols, (18-4)/2 = 7 rows (using 6 for slight offset)

DEF QR_DISPLAY_ROW        EQU 6         ; Start row (vertically centered)
DEF QR_DISPLAY_COL        EQU 8         ; Start column (horizontally centered)

; ------------------------------------------------------------------------------
; URL Configuration
; ------------------------------------------------------------------------------
; Pokemon uses GAME0 as the game identifier in the base URL
; URL format: HTTP://GBQR.US/GAME01/ABC4/001C4E
;   - Base URL includes game ID: "HTTP://GBQR.US/GAME0"
;   - Operation '1' = Share Pokemon
;   - Player ID ABC4 = Trainer ID $ABC4
;   - Payload 001C4E = Pokedex #1 (Bulbasaur), Level 28, Nature 78

DEF QR_BASE_URL           EQUS "\"HTTP://GBQR.US/GAME0\""  ; 21 characters (escaped quotes for db directive)
DEF QR_BASE_URL_LENGTH    EQU 21

; ------------------------------------------------------------------------------
; Display Settings
; ------------------------------------------------------------------------------
; Standard DMG palette: white, light gray, dark gray, black

DEF QR_BG_PALETTE         EQU %11100100  ; BGP: 3=black, 2=dark, 1=light, 0=white

; ------------------------------------------------------------------------------
; RAM Configuration
; ------------------------------------------------------------------------------
; Pokemon uses generous headroom for URL buffer during development
; Production builds could reduce to 48 bytes

DEF QR_URL_BUFFER_SIZE    EQU 64        ; URL buffer (generous headroom)
DEF QR_ENABLE_DEBUG_BUFFER EQU 0        ; Debug disabled for production

; ==============================================================================
; RAM Footprint (Pokemon Configuration)
; ==============================================================================
; wQRURLBuffer:     64 bytes
; wQRCodewords:     70 bytes
; wQRMatrix:       106 bytes
; wQRRowBuffer:     32 bytes
; wQRTileBuffer:    16 bytes
; Scratch vars:      9 bytes
; Version pointer:   3 bytes
; Debug buffer:      0 bytes (disabled)
; ----------------------------------------
; TOTAL:           300 bytes
; ==============================================================================

; ==============================================================================
; Usage Example (Pokemon)
; ==============================================================================
; Build a QR code URL for sharing a Pokemon:
;
;   ; Operation '1' = Share Pokemon
;   ld b, '1'                  ; ASCII '1' (0x31)
;
;   ; Player ID = Trainer ID
;   ld a, [wPlayerID]          ; Low byte
;   ld e, a
;   ld a, [wPlayerID + 1]      ; High byte
;   ld d, a
;
;   ; Payload = Pokedex number + Pokemon data
;   ld hl, wPayloadBuffer
;   ld a, [wPokedexNum]        ; Pokedex number (1 byte)
;   ld [hli], a
;   ld a, [wCurEnemyLVL]       ; Pokemon level (1 byte)
;   ld [hli], a
;   ld a, [wIsInBattle]        ; Additional data (1 byte)
;   ld [hl], a
;
;   ; Build URL
;   ld hl, wPayloadBuffer
;   ld c, 3                    ; 3 bytes of payload
;   call BuildQRURL
;
;   ; Result: "HTTP://GBQR.US/GAME01/ABC4/011C4E"
;   ;   - Operation: 1 (Share Pokemon)
;   ;   - Trainer ID: ABC4
;   ;   - Payload: 011C4E (Pokedex #1, Level 28, Battle flag 78)
; ==============================================================================
