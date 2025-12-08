; QR Code generation buffers (shared layout for all builds)
; This include is shared by ram/wram.asm and the QR test ROMs to ensure
; every build uses the exact same addresses for QR scratch memory.

; NOTE: wCurrentQRVersionPtr and wCurrentQRVersionBank are now defined in ram/wram.asm
; OUTSIDE the UNION to prevent ClearQRMatrix from overwriting them.
; For test ROMs, they must be defined separately (see qr_test_rom_v3.asm).

; =============================================================================
; Buffer Size Configuration (supports V3 and V5)
; =============================================================================
; V3: 70 codewords (55 data + 15 ECC), 106-byte matrix (29x29)
; V5: 134 codewords (108 data + 26 ECC), 172-byte matrix (37x37)
;
; To fit within the 480-byte wTileMapBackup budget, wQRECCWorkspace and wQRMatrix
; share memory via UNION since they are used in sequential pipeline phases:
;   Phase 1-3: URL → Encode → ECC (uses wQRECCWorkspace)
;   Phase 4-5: Matrix → Display (uses wQRMatrix)

; Buffer size constants (may already be defined in qr_config.asm/qr_pokered_config.asm)
IF !DEF(QR_MAX_CODEWORDS)
DEF QR_MAX_CODEWORDS EQU 134   ; Max of V3(70), V5(134)
ENDC
IF !DEF(QR_MAX_MATRIX_BYTES)
DEF QR_MAX_MATRIX_BYTES EQU 172 ; Max of V3(106), V5(172)
ENDC
DEF QR_MAX_ECC_WORKSPACE EQU 134 ; Same as max codewords
IF !DEF(QR_MAX_ROW_BUFFER)
DEF QR_MAX_ROW_BUFFER EQU 40   ; Max row buffer: V5 needs 37+padding
ENDC

; =============================================================================
; Buffer Allocations
; =============================================================================
; Codewords buffer is OUTSIDE the UNION because it's read/written across all phases
wQRCodewords:: ds QR_MAX_CODEWORDS    ; Data + ECC (V3: 70, V5: 134)
wQRTotalCodewords:: ds 1       ; Total codewords for data placement - ISOLATED from scratch vars

; URL, ECC Workspace, and Matrix share memory via UNION (sequential phase usage)
; This saves ~125 bytes by overlapping buffers that are never used simultaneously:
;   Phase 1-2: URL built and encoded → writes to wQRCodewords (URL buffer active)
;   Phase 3:   ECC generation uses wQRECCWorkspace (URL is dead after encoding)
;   Phase 4-5: Matrix generation and display (wQRMatrix active)
; With this optimization: 172-byte URL buffer enables 67-byte hex payloads
UNION
wQRURLBuffer:: ds QR_MAX_MATRIX_BYTES    ; 172 bytes (phase 1-2: URL building + encoding)
NEXTU
wQRECCWorkspace:: ds QR_MAX_MATRIX_BYTES ; 172 bytes (phase 3: ECC polynomial division)
NEXTU
wQRMatrix:: ds QR_MAX_MATRIX_BYTES       ; 172 bytes (phase 4-5: QR code matrix)
ENDU

wQRRowBuffer:: ds QR_MAX_ROW_BUFFER      ; Row buffer for matrix penalty scoring (V5 needs 40)

IF DEF(QR_ENABLE_EXTENDED_VERSIONS)
; Extended builds (CGB/tooling) keep a full tile buffer alongside scratch.
wQRTileBuffer:: ds 400         ; legacy CGB staging buffer (unused on DMG V3)
ELSE
wQRTileBuffer:: ds 16          ; Streaming staging buffer (1 tile × 16 bytes)
ENDC

; Common scratch registers (used by all versions)
wQRBitPosition:: ds 1          ; Current bit position (0-7) for bit packing (encoding only)
wQRBitstreamPosition:: ds 1    ; Current bit mask ($80→$40→$20...) for data placement
wQRECCLoopCounter:: ds 1       ; ECC outer loop counter (GenerateECC only)
wQRCharCount:: ds 1            ; URL character count (temporary)
wQRPairCount:: ds 1            ; Number of character pairs (temporary, encoding only)

; NOTE: wQRModuleCount and wQRCachedModuleCount are now defined in ram/wram.asm
; OUTSIDE the UNION to prevent them from being corrupted by clearing wSerialPatchLists
; or other UNION buffers during QR generation. This fixes the "bit 150 sync bug"
; where wQRModuleCount was getting zeroed mid-placement, causing zigzag desync.

wQRCurrentByte:: ds 1          ; Current byte being written (0-69 for codewords)
wQRByteIndex:: ds 1            ; Current byte being read (0-69) during data placement

wQRDataTempRow:: ds 1          ; Zigzag-specific temp row (isolated from finder usage)
wQRDataTempCol:: ds 1          ; Zigzag-specific temp column
wQRZigzagDirection:: ds 1      ; Zigzag direction flag (0=up, 1=down, isolated from wQRTempBank)
wQRECCDataBytes:: ds 1         ; ECC scratch: data byte count (GenerateECC only)
wQRECCTotalBytes:: ds 1        ; ECC scratch: total ECC byte count (GenerateECC only)

; Pattern placement temp storage (avoids stack corruption bugs)
wQRTempRow:: ds 1              ; Temp storage for row during pattern placement
wQRTempCol:: ds 1              ; Temp storage for col during pattern placement
wQRTempBank:: ds 1             ; Scratch storage for GetModuleAddress ROM bank

; Alignment pattern iteration (V5+ has multiple centers)
wQRAlignCount:: ds 1           ; Number of alignment centers (1 for V3, 2 for V5)
wQRAlignTableLo:: ds 1         ; Alignment table pointer (low byte)
wQRAlignTableHi:: ds 1         ; Alignment table pointer (high byte)
wQRAlignRowIdx:: ds 1          ; Outer loop index (row center)
wQRAlignColIdx:: ds 1          ; Inner loop index (col center)

; Runtime display configuration (Task 1.4)
; Set these before calling ConvertToTiles/DisplayQRCode to control where tiles are written.
; Different QR use cases (intro, trainer card, pokédex) can use different VRAM locations.
wQRVRAMTileBase:: ds 2         ; VRAM address for tile data (e.g., $86F0)
wQRTileIDOffset:: ds 1         ; Starting tile ID for tilemap (e.g., $6F)
wQRDisplayRow:: ds 1           ; Tilemap row (0-14)
wQRDisplayCol:: ds 1           ; Tilemap column (0-16)

; Tile dimension cache (avoids register corruption from GetTileWidth/GetTileHeight)
; GetVersionByte_Impl destroys b register, so we cache tile dimensions here
wQRTempTileWidth:: ds 1        ; Cached tile width (4 for V3, 5 for V5)
wQRTempTileHeight:: ds 1       ; Cached tile height (4 for V3, 5 for V5)

; Screen state save/restore (ShowQRCodeScreen)
; These are ISOLATED from wQRRowBuffer to prevent corruption during QR generation.
; wQRRowBuffer is used by encoder/penalty code and must not store saved state.
wQRSavedLCDC:: ds 1            ; Saved LCD control register before QR display
wQRSavedBGP:: ds 1             ; Saved BG palette register before QR display


; =============================================================================
; DEBUG BUFFERS: Optional debug instrumentation (enabled by QR_ENABLE_DEBUG_BUFFER)
; =============================================================================
; Total debug footprint: ~200 bytes (consolidated into contiguous WRAM range)
;
; Memory Map (Debug Mode Only):
; - Placement coordinates tracking: 40 bytes (wQRDebugCoords)
; - Instrumentation counters/flags: 27 bytes (descriptor ptr, module count, etc.)
; - Matrix snapshots: 64 bytes (4 snapshots × 16 bytes)
; - GetModuleAddress call trace: 60 bytes (first 10 calls × 6 bytes each)
; - Set counters: 2 bytes (dark/light module counters)
; - Matrix base address: 2 bytes (corruption detection)
; - Phase markers: 5 bytes (clear, finders, separators, timing, alignment)
; - Row snapshots: 6 bytes (first 3 bytes at key phases)
;
; IMPORTANT: All debug markers outside wQRDebug* symbols (e.g., $C600-$C7FF, $D000+)
; are TEMPORARY and used only in qr_startup_test.asm. They do NOT persist across
; production builds and are NOT tracked in this memory map.
;
; Enable by setting QR_ENABLE_DEBUG_BUFFER = 1 in data/qr/qr_config.asm
; =============================================================================
IF QR_ENABLE_DEBUG_BUFFER
wQRDebugCoords:: ds 40         ; Stores (row, col) pairs for first 20 data placements
EXPORT wQRDebugCoordsExtended
wQRDebugCoordsExtended:: ds 30 ; Extended: captures coords for indices 145-159 (15 pairs = 30 bytes)
EXPORT wQRDebugDescriptorPtr
wQRDebugDescriptorPtr:: ds 2   ; Captured wCurrentQRVersionPtr value
EXPORT wQRDebugModuleCount
wQRDebugModuleCount:: ds 1     ; Module count (early capture before loop)
EXPORT wQRDebugPairCountAfterSet
wQRDebugPairCountAfterSet:: ds 1 ; wQRPairCount after GetModuleCount
EXPORT wQRDebugPairCountBeforeCall
wQRDebugPairCountBeforeCall:: ds 1 ; wQRPairCount before PlaceDataModules
EXPORT wQRDebugPairCountAtEntry
wQRDebugPairCountAtEntry:: ds 1  ; wQRPairCount at PlaceDataModules entry
EXPORT wQRDebugPairCountAtIsModuleReserved
wQRDebugPairCountAtIsModuleReserved:: ds 1 ; wQRPairCount at IsModuleReserved entry (first call)
EXPORT wQRDebugInitialColumn
wQRDebugInitialColumn:: ds 1     ; Initial column (early capture before loop)
EXPORT wQRDebugInstrumentationMarker
wQRDebugInstrumentationMarker:: ds 1 ; Marker byte ($BE) to confirm execution
EXPORT wQRDebugSequenceStart
wQRDebugSequenceStart:: ds 1     ; Flow marker: instrumentation setup
EXPORT wQRDebugSequenceStartStrip
wQRDebugSequenceStartStrip:: ds 1 ; Flow marker: entered first .start_strip
EXPORT wQRDebugSequenceModuleCache
wQRDebugSequenceModuleCache:: ds 1 ; Flow marker: cached module count
EXPORT wQRDebugSequenceRowInit
wQRDebugSequenceRowInit:: ds 1   ; Flow marker: first row/column calculated
EXPORT wQRDebugSequenceRightAttempt
wQRDebugSequenceRightAttempt:: ds 1 ; Flow marker: first right-column try_place_bit
EXPORT wQRDebugSequenceLeftAttempt
wQRDebugSequenceLeftAttempt:: ds 1  ; Flow marker: first left-column try_place_bit
EXPORT wQRDebugSequenceStripComplete
wQRDebugSequenceStripComplete:: ds 1 ; Flow marker: completed first column pair
EXPORT wQRDebugFirstCaptureMarker
wQRDebugFirstCaptureMarker:: ds 1 ; Non-zero once first register capture stored
EXPORT wQRDebugFirstRow
wQRDebugFirstRow:: ds 1          ; Captured b (row) before first try_place_bit
EXPORT wQRDebugFirstCol
wQRDebugFirstCol:: ds 1          ; Captured c (column) before first try_place_bit
EXPORT wQRDebugFirstIter
wQRDebugFirstIter:: ds 1         ; Captured d (iteration index) before first try_place_bit
EXPORT wQRDebugFirstModuleCache
wQRDebugFirstModuleCache:: ds 1  ; Captured e (cached module count)
EXPORT wQRDebugFirstRowBuffer
wQRDebugFirstRowBuffer:: ds 1    ; Captured wQRRowBuffer prior to first write
; Zigzag coordinate corruption debugging (DEBUGGING_ZIGZAG.md)
EXPORT wQRDebugRowAfterCalc
wQRDebugRowAfterCalc:: ds 1      ; Row (b register) immediately after .row_calculated
EXPORT wQRDebugColAfterCalc
wQRDebugColAfterCalc:: ds 1      ; Column (c register) immediately after .row_calculated
EXPORT wQRDebugTempRow
wQRDebugTempRow:: ds 1           ; Temporary capture of row before validation
EXPORT wQRDebugTempCol
wQRDebugTempCol:: ds 1           ; Temporary capture of col before validation
EXPORT wQRDebugPreCallRow
wQRDebugPreCallRow:: ds 1        ; B register value directly before .try_place_bit call
EXPORT wQRDebugPreCallCol
wQRDebugPreCallCol:: ds 1        ; C register value directly before .try_place_bit call
EXPORT wQRDebugTryPlaceBitCounter
wQRDebugTryPlaceBitCounter:: ds 1 ; Counter: 0 = not captured, 1 = first call captured
EXPORT wQRDebugFirstTryPlaceBitRow
wQRDebugFirstTryPlaceBitRow:: ds 1 ; Row (b register) at first try_place_bit entry
EXPORT wQRDebugFirstTryPlaceBitCol
wQRDebugFirstTryPlaceBitCol:: ds 1 ; Column (c register) at first try_place_bit entry
EXPORT wQRDebugInitialDirection
wQRDebugInitialDirection:: ds 1  ; Direction flag (wQRTempBank) at PlaceDataModules init
EXPORT wQRDebugTempColValue
wQRDebugTempColValue:: ds 1      ; Value of wQRTempCol when first loaded (line 146)
EXPORT wQRDebugPlacementCounter
wQRDebugPlacementCounter:: ds 1  ; Counter for successful data module placements (0-255)
; Strip progression tracking (for Phase 6 debugging)
EXPORT wQRDebugStripCounter
wQRDebugStripCounter:: ds 1      ; Total number of strips completed (should be ~15)
EXPORT wQRDebugLastStripColumn
wQRDebugLastStripColumn:: ds 1   ; Column value at last strip completion
EXPORT wQRDebugColumnAfterSub
wQRDebugColumnAfterSub:: ds 1    ; Column value after 'sub 2' (before underflow check)
EXPORT wQRDebugUnderflowDetected
wQRDebugUnderflowDetected:: ds 1 ; $FF if bit 7 underflow detected, $00 otherwise
EXPORT wQRDebugRowIterationCount
wQRDebugRowIterationCount:: ds 1 ; Number of row iterations in current/last strip (should be 29)
; Matrix corruption debugging - snapshots at key phases
EXPORT wQRMatrixSnapshot1
wQRMatrixSnapshot1:: ds 16  ; After ECC, before clear (should show garbage)
EXPORT wQRMatrixSnapshot2
wQRMatrixSnapshot2:: ds 16  ; After clear loop (should be all zeros)
EXPORT wQRMatrixSnapshot3
wQRMatrixSnapshot3:: ds 16  ; After finders placed (should show finder bits)
EXPORT wQRMatrixSnapshot4
wQRMatrixSnapshot4:: ds 16  ; After data placement (before mask)

; GetModuleAddress call tracing (first 10 calls: 6 bytes each = 60 bytes)
EXPORT wQRDebugGetModuleAddressCalls
wQRDebugGetModuleAddressCalls:: ds 60  ; 10 calls × 6 bytes (b, c, hl_hi, hl_lo, a_mask, valid_flag)

EXPORT wQRDebugGetModuleAddressCounter
wQRDebugGetModuleAddressCounter:: ds 1  ; Count of GetModuleAddress calls

; SetModuleDark/SetModuleLight counters
EXPORT wQRDebugSetModuleDarkCounter
wQRDebugSetModuleDarkCounter:: ds 1    ; Total SetModuleDark calls

EXPORT wQRDebugSetModuleLightCounter
wQRDebugSetModuleLightCounter:: ds 1   ; Total SetModuleLight calls

; Matrix address verification
EXPORT wQRDebugMatrixBaseAddress
wQRDebugMatrixBaseAddress:: ds 2       ; wQRMatrix base address (for corruption check)

; Phase markers (checkpoint between pattern placement steps)
EXPORT wQRDebugPhaseAfterClear
wQRDebugPhaseAfterClear:: ds 1         ; $01 after ClearMatrix

EXPORT wQRDebugPhaseAfterFinders
wQRDebugPhaseAfterFinders:: ds 1       ; $02 after PlaceFinderPatterns

EXPORT wQRDebugPhaseAfterSeparators
wQRDebugPhaseAfterSeparators:: ds 1    ; $03 after PlaceSeparators

EXPORT wQRDebugPhaseAfterTiming
wQRDebugPhaseAfterTiming:: ds 1        ; $04 after PlaceTimingPatterns

EXPORT wQRDebugPhaseAfterAlignment
wQRDebugPhaseAfterAlignment:: ds 1     ; $05 after PlaceAlignmentPattern

EXPORT wQRDebugPhaseAfterDataPlacement
wQRDebugPhaseAfterDataPlacement:: ds 1 ; $06 after PlaceDataModules

; Row 0-7 specific snapshots (capture first 3 bytes covering rows 0-7)
EXPORT wQRDebugRow0To7AfterFinders
wQRDebugRow0To7AfterFinders:: ds 3     ; Bytes 0-2 of matrix (rows 0-7, bits 0-23)

EXPORT wQRDebugRow0To7AfterAll
wQRDebugRow0To7AfterAll:: ds 3         ; Bytes 0-2 after all patterns

; Guard layer skip tracking (which protection layer blocked each module)
EXPORT wQRDebugSkipByReserved
wQRDebugSkipByReserved:: ds 1          ; Count: skipped by IsModuleReserved
EXPORT wQRDebugSkipBySetGuard
wQRDebugSkipBySetGuard:: ds 1          ; Count: skipped by SetModule guard (BUG indicator!)
EXPORT wQRDebugSuccessfulWrites
wQRDebugSuccessfulWrites:: ds 2        ; Count: successful module writes (16-bit)

; First 20 skip reasons with coordinates (60 bytes: row, col, reason per entry)
; Reason codes: 1=IsModuleReserved, 2=SetModule guard (bug!)
EXPORT wQRDebugSkipLog
wQRDebugSkipLog:: ds 60                ; 20 entries × 3 bytes (row, col, reason)
EXPORT wQRDebugSkipLogCount
wQRDebugSkipLogCount:: ds 1            ; Number of entries logged (0-20)

; Extended debugging for index 150 bug investigation
EXPORT wQRDebugRegisterE_Strip22_21
wQRDebugRegisterE_Strip22_21:: ds 1    ; Register E value during strip 22-21
EXPORT wQRDebugRegisterE_Strip20_19
wQRDebugRegisterE_Strip20_19:: ds 1    ; Register E value at start of strip 20-19
EXPORT wQRDebugRegisterD_AtIndex150
wQRDebugRegisterD_AtIndex150:: ds 1    ; Register D at placement index ~150
EXPORT wQRDebugCurrentColumn_AtIndex150
wQRDebugCurrentColumn_AtIndex150:: ds 1 ; Current column at placement ~150
EXPORT wQRDebugDirection_AtIndex150
wQRDebugDirection_AtIndex150:: ds 1    ; Direction flag at placement ~150
EXPORT wQRDebugExtendedCaptureCount
wQRDebugExtendedCaptureCount:: ds 1    ; How many extended coords captured (0-15)

; Bitstream tracing (Option A instrumentation)
EXPORT wQRDebugBitstreamAdvanceCount
wQRDebugBitstreamAdvanceCount:: ds 2   ; Total srl operations (16-bit counter for 560+ advances)
EXPORT wQRDebugModuleAttemptCount
wQRDebugModuleAttemptCount:: ds 2      ; Total .try_place_bit calls (16-bit counter)
EXPORT wQRDebugFetchNextByteCount
wQRDebugFetchNextByteCount:: ds 1      ; Total .fetch_next_byte calls (should be ~70)
EXPORT wQRDebugBitPosBeforeSRL
wQRDebugBitPosBeforeSRL:: ds 1         ; wQRBitPosition value before FIRST srl (debug snapshot)
EXPORT wQRDebugBitPosAfterSRL
wQRDebugBitPosAfterSRL:: ds 1          ; wQRBitPosition value after FIRST srl (debug snapshot)
EXPORT wQRDebugByteIndexBeforeFetch
wQRDebugByteIndexBeforeFetch:: ds 1    ; wQRByteIndex before FIRST fetch (debug snapshot)
EXPORT wQRDebugByteIndexAfterFetch
wQRDebugByteIndexAfterFetch:: ds 1     ; wQRByteIndex after FIRST fetch (debug snapshot)
EXPORT wQRDebugBitPosCorruptionDetected
wQRDebugBitPosCorruptionDetected:: ds 1 ; $FF if non-power-of-2 detected, $00 otherwise
EXPORT wQRDebugCorruptedBitPosValue
wQRDebugCorruptedBitPosValue:: ds 1    ; The corrupted value when detected
EXPORT wQRDebugCorruptionAtByteIndex
wQRDebugCorruptionAtByteIndex:: ds 1   ; Byte index when corruption detected
EXPORT wQRDebugRegisterDSnapshot
wQRDebugRegisterDSnapshot:: ds 10      ; Register D values at 10 key points
EXPORT wQRDebugRegisterESnapshot
wQRDebugRegisterESnapshot:: ds 10      ; Register E values at 10 key points
EXPORT wQRDebugColumnAtTransition
wQRDebugColumnAtTransition:: ds 5      ; Column values at first 5 strip transitions

; IsModuleReserved branch tracking (Option A enhancement)
EXPORT wQRDebugReservedBranchCounts
wQRDebugReservedBranchCounts:: ds 12   ; Count of hits for each branch (0-11)
EXPORT wQRDebugFirstReservedCoords
wQRDebugFirstReservedCoords:: ds 40    ; First 20 reserved coords (row, col pairs)
EXPORT wQRDebugFirstReservedBranches
wQRDebugFirstReservedBranches:: ds 20  ; Branch codes for first 20 reserved
EXPORT wQRDebugReservedCaptureCount
wQRDebugReservedCaptureCount:: ds 1    ; How many reserved coords captured

; Segmented capture: Attempts 101-200 (all coordinate attempts, not just placements)
EXPORT wQRDebugAttemptCounter
wQRDebugAttemptCounter:: ds 2          ; Total .try_place_bit calls (16-bit for 278+)
EXPORT wQRDebugAttempts101_200_Coords
wQRDebugAttempts101_200_Coords:: ds 200 ; 100 coord pairs (row, col)
EXPORT wQRDebugAttempts101_200_Reserved
wQRDebugAttempts101_200_Reserved:: ds 100 ; Reserved status (1=reserved, 0=placed)
EXPORT wQRDebugAttempts101_200_PlacementCounter
wQRDebugAttempts101_200_PlacementCounter:: ds 100 ; Placement counter value at each attempt
EXPORT wQRDebugAttempts101_200_RegisterD
wQRDebugAttempts101_200_RegisterD:: ds 100 ; Row counter (D) at each attempt
EXPORT wQRDebugAttemptsCaptured
wQRDebugAttemptsCaptured:: ds 1        ; How many attempts captured (0-100)

; Legacy debug markers (to be replaced with proper symbols)
; These are currently hard-coded in qr_matrix_data.asm and need proper allocation
EXPORT wQRDebugModuleCountAtEntry
wQRDebugModuleCountAtEntry:: ds 1      ; Module count captured at PlaceDataModules entry ($C7F1)
EXPORT wQRDebugStackValue
wQRDebugStackValue:: ds 1              ; Value popped from stack during initialization ($C7F2)
EXPORT wQRDebugStartingColumn
wQRDebugStartingColumn:: ds 1          ; Starting column for zigzag (should be 28 for V3) ($C7F3)
EXPORT wQRDebugCoordCaptureCounter
wQRDebugCoordCaptureCounter:: ds 1     ; Counter for coordinate captures in try_place_bit ($C7F4)
EXPORT wQRDebugFinalByteIndex
wQRDebugFinalByteIndex:: ds 1          ; Final wQRByteIndex when data exhausted ($D103)
EXPORT wQRDebugCachedModuleCountEntry
wQRDebugCachedModuleCountEntry:: ds 1  ; wQRCachedModuleCount at function entry ($D122)
ENDC
