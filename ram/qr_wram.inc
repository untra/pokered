; QR Code generation buffers (shared layout for all builds)
; This include is shared by ram/wram.asm and the QR test ROMs to ensure
; every build uses the exact same addresses for QR scratch memory.

; Default DMG footprint: 300 bytes (64-byte URL buffer + fixed buffers)
; URL buffer size is configurable (default 64 bytes, minimum 48, maximum 77+ for V3-L)
wQRURLBuffer:: ds QR_URL_BUFFER_SIZE  ; Input URL string (configurable size)
wQRCodewords:: ds 70           ; Data (44 bytes) + ECC (26 bytes)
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
wQRPairCount:: ds 1            ; Number of character pairs (temporary, also used for module_count during matrix gen)
wQRCurrentByte:: ds 1          ; Current byte being written (0-69 for codewords)
wQRByteIndex:: ds 1            ; Current byte being read (0-69) during data placement
wQRECCDataBytes:: ds 1         ; ECC scratch: data byte count (GenerateECC only)
wQRECCTotalBytes:: ds 1        ; ECC scratch: total ECC byte count (GenerateECC only)

; Pattern placement temp storage (avoids stack corruption bugs)
wQRTempRow:: ds 1              ; Temp storage for row during pattern placement
wQRTempCol:: ds 1              ; Temp storage for col during pattern placement
wQRTempBank:: ds 1             ; Scratch storage for GetModuleAddress ROM bank
EXPORT wQRDataTempRow
EXPORT wQRDataTempCol
wQRDataTempRow:: ds 1          ; Zigzag-specific temp row (isolated from finder usage)
wQRDataTempCol:: ds 1          ; Zigzag-specific temp column

; Far pointer to current QR version descriptor (available in ALL builds)
wCurrentQRVersionPtr:: ds 2    ; Address of descriptor (16-bit)
wCurrentQRVersionBank:: ds 1   ; Bank containing descriptor (Phase 5)

; DEBUG: Optional debug buffers (67 bytes total)
; Enable by setting QR_ENABLE_DEBUG_BUFFER = 1 in data/qr/qr_config.asm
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
ENDC
