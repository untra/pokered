; QR Code generation buffers (shared layout for all builds)
; This include is shared by ram/wram.asm and the QR test ROMs to ensure
; every build uses the exact same addresses for QR scratch memory.

; NOTE: wCurrentQRVersionPtr and wCurrentQRVersionBank are now defined in ram/wram.asm
; OUTSIDE the UNION to prevent ClearQRMatrix from overwriting them.
; For test ROMs, they must be defined separately (see qr_test_rom_v3.asm).

; Default DMG footprint: 298 bytes (64-byte URL buffer + fixed buffers + 1 byte wQRTotalCodewords, excludes 3-byte version ptr)
; URL buffer size is configurable (default 64 bytes, minimum 48, maximum 77+ for V3-L)
wQRURLBuffer:: ds QR_URL_BUFFER_SIZE  ; Input URL string (configurable size)
wQRCodewords:: ds 70           ; Data (55 bytes) + ECC (15 bytes)
wQRTotalCodewords:: ds 1       ; Total codewords for data placement (70 for V3-L) - ISOLATED from scratch vars
wQRECCWorkspace:: ds 70        ; Temporary workspace for ECC polynomial division (ISOLATED from wQRMatrix)
wQRMatrix:: ds 106             ; QR code matrix (29×29 modules = 106 bytes packed)
wQRRowBuffer:: ds 32           ; Row buffer for matrix penalty scoring operations

IF DEF(QR_ENABLE_EXTENDED_VERSIONS)
; Extended builds (CGB/tooling) keep a full tile buffer alongside scratch.
wQRTileBuffer:: ds 400         ; legacy CGB staging buffer (unused on DMG V3)
ELSE
wQRTileBuffer:: ds 16          ; Streaming staging buffer (1 tile × 16 bytes)
ENDC

; Common scratch registers (used by all versions)
wQRBitPosition:: ds 1          ; Current bit position (0-7) for bit packing
wQRECCLoopCounter:: ds 1       ; ECC outer loop counter (GenerateECC only)
wQRCharCount:: ds 1            ; URL character count (temporary)
wQRPairCount:: ds 1            ; Number of character pairs (temporary, encoding only)
wQRCachedModuleCount:: ds 1    ; Cached module count for data placement zigzag (isolated from wQRPairCount)
wQRModuleCount:: ds 1          ; Module count (29 for V3) - persistent across matrix operations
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
IF DEF(QR_ENABLE_DEBUG_BUFFER)
wQRDebugCoords:: ds 40         ; Stores (row, col) pairs for first 20 data placements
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
wQRDebugSuccessfulWrites:: ds 1        ; Count: successful module writes

; First 20 skip reasons with coordinates (60 bytes: row, col, reason per entry)
; Reason codes: 1=IsModuleReserved, 2=SetModule guard (bug!)
EXPORT wQRDebugSkipLog
wQRDebugSkipLog:: ds 60                ; 20 entries × 3 bytes (row, col, reason)
EXPORT wQRDebugSkipLogCount
wQRDebugSkipLogCount:: ds 1            ; Number of entries logged (0-20)
ENDC
