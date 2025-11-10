; ---------------------------------------------------------------------------
; qr_matrix_data_debug.asm
; ---------------------------------------------------------------------------
; Debug instrumentation for PlaceDataModules
; This file is auto-included when QR_ENABLE_DEBUG_BUFFER is defined
; Contains all debug markers, coordinate tracking, and sequence monitoring
;
; All functions preserve registers unless otherwise noted
; ---------------------------------------------------------------------------

; ---------------------------------------------------------------------------
; Debug_PlaceDataModules_Entry
; Captures wQRPairCount value at function entry
; Input: a = wQRPairCount value
; ---------------------------------------------------------------------------
Debug_PlaceDataModules_Entry::
	; Set entry marker
	push af
	push bc
	ld b, a  ; Save wQRPairCount value
	ld a, $AA
	ld [$C7AA], a  ; Marker: reached PlaceDataModules entry
	ld a, b

	; Capture wQRPairCount at entry
	ld [wQRDebugPairCountAtEntry], a

	; Set instrumentation executed marker
	ld a, $BB
	ld [$C7AB], a  ; Marker: instrumentation executed

	pop bc
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_InitCountersAndFlags
; Initializes all debug counters and capture flags
; ---------------------------------------------------------------------------
Debug_InitCountersAndFlags::
	push af

	; Initialize placement counter (counts successful data writes)
	xor a
	ld [wQRDebugPlacementCounter], a

	; Initialize strip progression counters (Phase 6 debugging)
	ld [wQRDebugStripCounter], a
	ld [wQRDebugLastStripColumn], a
	ld [wQRDebugColumnAfterSub], a
	ld [wQRDebugUnderflowDetected], a
	ld [wQRDebugRowIterationCount], a  ; Row iteration counter

	; Initialize instrumentation flags to 0
	ld [$C7EC], a  ; Flag for capture point 1
	ld [$C7E5], a  ; Flag for capture point 2
	ld [$C7E8], a  ; Flag for capture point 3

	; Sequence marker - Entry to PlaceDataModules
	ld a, $01
	ld [wQRDebugSequenceStart], a

	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureInitialDirection
; Captures initial direction flag for zigzag traversal
; ---------------------------------------------------------------------------
Debug_CaptureInitialDirection::
	push af
	ld a, [wQRTempBank]
	ld [wQRDebugInitialDirection], a
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_StoreInitialModuleCount
; Stores initial wQRPairCount value
; Input: a = wQRPairCount value
; ---------------------------------------------------------------------------
Debug_StoreInitialModuleCount::
	push af
	ld [wQRDebugModuleCount], a
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_StoreInitialColumn
; Stores initial column value
; Input: a = initial column value
; ---------------------------------------------------------------------------
Debug_StoreInitialColumn::
	push af
	ld [wQRDebugInitialColumn], a
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_MarkFirstStripStart
; Sequence marker for first strip execution
; ---------------------------------------------------------------------------
Debug_MarkFirstStripStart::
	push af
	ld a, [wQRDebugSequenceStartStrip]
	or a
	jr nz, .skip_mark
	ld a, $02
	ld [wQRDebugSequenceStartStrip], a
.skip_mark:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureCachedCount
; Records first module_count cache event and wQRPairCount state
; Input: e = cached module_count
; ---------------------------------------------------------------------------
Debug_CaptureCachedCount::
	push af
	ld a, [wQRDebugFirstModuleCache]
	or a
	jr nz, .skip_capture

	ld a, e
	ld [wQRDebugFirstModuleCache], a
	ld a, $03
	ld [wQRDebugSequenceModuleCache], a

	; Also capture wQRPairCount value AFTER we read it
	ld a, [wQRPairCount]
	ld [$C7D0], a
.skip_capture:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureTempColValue
; Records first wQRDataTempCol read
; Input: c = column value from wQRDataTempCol
; ---------------------------------------------------------------------------
Debug_CaptureTempColValue::
	push af
	push bc
	ld a, [wQRDebugTempColValue]
	or a
	jr nz, .skip_capture
	ld a, [wQRDataTempCol]
	ld [wQRDebugTempColValue], a
.skip_capture:
	pop bc
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_RecordRowInit
; Marks first row/column calculation and captures first state
; Input: b = row, c = col, d = iteration index, e = cached module_count
; ---------------------------------------------------------------------------
Debug_RecordRowInit::
	push af

	; Mark first row init
	ld a, [wQRDebugSequenceRowInit]
	or a
	jr nz, .skip_sequence_mark
	ld a, $04
	ld [wQRDebugSequenceRowInit], a
.skip_sequence_mark:

	; Capture first state if not already done
	ld a, [wQRDebugFirstCaptureMarker]
	or a
	jr nz, .skip_first_capture

	ld a, b
	ld [wQRDebugFirstRow], a
	ld a, c
	ld [wQRDebugFirstCol], a
	ld a, d
	ld [wQRDebugFirstIter], a
	ld a, e
	ld [wQRDebugFirstModuleCache], a
	ld a, [wQRRowBuffer]
	ld [wQRDebugFirstRowBuffer], a
	ld a, $A5
	ld [wQRDebugFirstCaptureMarker], a
.skip_first_capture:

	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureRowColAfterCalc
; Captures b and c after calculation but before try_place_bit
; Input: b = row, c = col
; ---------------------------------------------------------------------------
Debug_CaptureRowColAfterCalc::
	push af
	ld a, [wQRDebugFirstCaptureMarker]
	cp $A5
	jr nz, .skip_capture

	; Check if already captured
	ld a, [wQRDebugRowAfterCalc]
	or a
	jr nz, .skip_capture

	ld a, b
	ld [wQRDebugRowAfterCalc], a
	ld a, c
	ld [wQRDebugColAfterCalc], a
.skip_capture:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_MarkRightColumnAttempt
; Records first right-column placement attempt and BC state
; Input: b = row, c = column
; ---------------------------------------------------------------------------
Debug_MarkRightColumnAttempt::
	push af
	ld a, [wQRDebugSequenceRightAttempt]
	or a
	jr nz, .skip_mark

	ld a, $05
	ld [wQRDebugSequenceRightAttempt], a

	; Capture BC before first right attempt
	ld a, b
	ld [$C7F5], a
	ld a, c
	ld [$C7F6], a
.skip_mark:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureBCAfterRight
; Records BC state after right-column placement
; Input: b = row, c = column
; ---------------------------------------------------------------------------
Debug_CaptureBCAfterRight::
	push af
	ld a, [$C7F5]
	or a
	jr z, .skip_capture
	cp $FF
	jr z, .skip_capture

	ld a, b
	ld [$C7F7], a
	ld a, c
	ld [$C7F8], a
	ld a, $FF
	ld [$C7F5], a
.skip_capture:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_MarkLeftColumnAttempt
; Records first left-column placement attempt
; ---------------------------------------------------------------------------
Debug_MarkLeftColumnAttempt::
	push af
	ld a, [wQRDebugSequenceLeftAttempt]
	or a
	jr nz, .skip_mark
	ld a, $06
	ld [wQRDebugSequenceLeftAttempt], a
.skip_mark:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_MarkStripComplete
; Records strip completion event and increments strip counter
; MODIFIED: Now counts ALL strips, not just the first
; ---------------------------------------------------------------------------
Debug_MarkStripComplete::
	push af
	push bc

	; Mark first strip (for sequence tracking)
	ld a, [wQRDebugSequenceStripComplete]
	or a
	jr nz, .increment_counter
	ld a, $07
	ld [wQRDebugSequenceStripComplete], a

.increment_counter:
	; Increment strip counter (tracks all strips)
	ld a, [wQRDebugStripCounter]
	inc a
	ld [wQRDebugStripCounter], a

	; Log column value at strip completion (in register c)
	ld a, c
	ld [wQRDebugLastStripColumn], a

	pop bc
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_LogTimingColumnCheck
; Logs column value after subtraction and checks underflow
; MODIFIED: Now logs column after sub 2, and checks bit 7
; Input: c = column value (after sub 2)
; ---------------------------------------------------------------------------
Debug_LogTimingColumnCheck::
	push af

	; Always log the column value after subtraction
	ld a, c
	ld [wQRDebugColumnAfterSub], a

	; Check if it's column 6 (will be skipped on next iteration)
	cp 6
	jr nz, .check_underflow
	ld a, $01
	ld [$C740], a  ; Flag that timing skip will occur
	jr .done

.check_underflow:
	; Check bit 7 (indicates negative value / underflow)
	bit 7, c
	jr z, .done
	; Underflow detected - log it
	ld a, $FF
	ld [wQRDebugUnderflowDetected], a

.done:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_IncrementRowIteration
; Increments row iteration counter (tracks how many rows attempted per strip)
; ---------------------------------------------------------------------------
Debug_IncrementRowIteration::
	push af
	ld a, [wQRDebugRowIterationCount]
	inc a
	ld [wQRDebugRowIterationCount], a
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureBCAfterPop
; Records BC state immediately after restoration from stack in .try_place_bit
; Input: b = row, c = column
; ---------------------------------------------------------------------------
Debug_CaptureBCAfterPop::
	push af
	ld a, [$C7F0]
	or a
	jr nz, .skip_capture

	ld a, b
	ld [$C7F1], a
	ld a, c
	ld [$C7F2], a
	ld a, $AA
	ld [$C7F0], a
.skip_capture:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_MarkSetModuleDark
; Records first dark module placement
; ---------------------------------------------------------------------------
Debug_MarkSetModuleDark::
	push af
	ld a, [$C7F6]
	or a
	jr nz, .skip_mark
	ld a, $DD
	ld [$C7F6], a
.skip_mark:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_MarkSetModuleLight
; Records first light module placement
; ---------------------------------------------------------------------------
Debug_MarkSetModuleLight::
	push af
	ld a, [$C7F6]
	or a
	jr nz, .skip_mark
	ld a, $EE
	ld [$C7F6], a
.skip_mark:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureBCAtAdvance
; Records BC state when advancing bitstream after placement
; Input: b = row, c = column
; ---------------------------------------------------------------------------
Debug_CaptureBCAtAdvance::
	push af
	ld a, [$C7F3]
	or a
	jr nz, .skip_capture

	ld a, b
	ld [$C7F4], a
	ld a, c
	ld [$C7F5], a
	ld a, $BB
	ld [$C7F3], a
.skip_capture:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_IncrementPlacementCounter
; Increments the placement counter after successful placement
; ---------------------------------------------------------------------------
Debug_IncrementPlacementCounter::
	push af
	ld a, [wQRDebugPlacementCounter]
	inc a
	ld [wQRDebugPlacementCounter], a
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_LogPlacementCoordinates
; Stores row/column coordinates of first 20 data placements
; Input: b = row, c = column
; ---------------------------------------------------------------------------
Debug_LogPlacementCoordinates::
	push af
	ld a, [wQRDebugPlacementCounter]
	cp 21
	jr nc, .skip_log

	push bc
	push de
	push hl

	; Calculate offset: (counter - 1) * 2
	dec a
	add a, a
	ld e, a
	ld d, 0
	ld hl, wQRDebugCoords
	add hl, de

	; Detect if we're about to overwrite offset 0 (first placement)
	push af
	ld a, l
	cp LOW(wQRDebugCoords)
	jr nz, .not_overwriting_first
	ld a, h
	cp HIGH(wQRDebugCoords)
	jr nz, .not_overwriting_first

	; We're writing to offset 0! Capture the placement number
	ld a, [wQRDebugPlacementCounter]
	ld [$C7E8], a
	ld a, b
	ld [$C7E9], a
	ld a, c
	ld [$C7EA], a
.not_overwriting_first:
	pop af

	; Store row, col
	ld [hl], b
	inc hl
	ld [hl], c

	; Capture FIRST placement coordinates immediately after store
	push af
	ld a, [$C7E3]
	or a
	jr nz, .skip_first_coord_capture

	ld a, b
	ld [$C7E4], a
	ld a, c
	ld [$C7E5], a
	ld a, [wQRDebugCoords]
	ld [$C7E6], a
	ld a, [wQRDebugCoords + 1]
	ld [$C7E7], a
	ld a, $CC
	ld [$C7E3], a
.skip_first_coord_capture:
	pop af

	pop hl
	pop de
	pop bc
.skip_log:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureFinalColumnValue
; Records the column value that triggers the .done exit
; Input: c = column value (should be negative/underflow)
; ---------------------------------------------------------------------------
Debug_CaptureFinalColumnValue::
	push af
	ld a, c
	ld [$C7FD], a  ; Store final column value

	; Also capture wQRByteIndex and wQRBitPosition at exit
	ld a, [wQRByteIndex]
	ld [$C7FC], a
	ld a, [wQRBitPosition]
	ld [$C7FB], a
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug Memory Markers Reference
; ---------------------------------------------------------------------------
; $C7AA - Marker: reached PlaceDataModules entry
; $C7AB - Marker: instrumentation executed
; $C7D0 - Captured wQRPairCount after caching
; $C740 - Flag: timing column 6 skip will occur
; $C7EC - Flag for capture point 1
; $C7E5 - Flag for capture point 2 (also reused for first stored col)
; $C7E8 - Flag for capture point 3 / Counter when overwriting first coord
; $C7E9 - Row being written when overwriting first coord
; $C7EA - Col being written when overwriting first coord
; $C7E3 - First coord capture flag
; $C7E4 - First stored row
; $C7E6 - wQRDebugCoords[0] after first store
; $C7E7 - wQRDebugCoords[1] after first store
; $C7F0 - BC after pop capture flag
; $C7F1 - BC.b after pop
; $C7F2 - BC.c after pop
; $C7F3 - BC at advance bitstream capture flag
; $C7F4 - BC.b at advance bitstream
; $C7F5 - BC.c at advance bitstream / Right attempt BC capture flag (overloaded)
; $C7F6 - BC.c before first right attempt / Set function marker (overloaded)
; $C7F7 - BC.b after first right attempt
; $C7F8 - BC.c after first right attempt
; $C7FB - wQRBitPosition at .done exit
; $C7FC - wQRByteIndex at .done exit
; $C7FD - Column value at .done exit (should show underflow)
; $C7FE - Bad col value (halt marker)
; $C7FF - Bad row value (halt marker)

; ---------------------------------------------------------------------------
; Debug_CaptureFetchByteComparison
; Captures the comparison values inside .fetch_next_byte
; Input: e = wQRByteIndex (after increment)
;        a = wQRTotalCodewords
; Output: a = wQRTotalCodewords (preserved!)
; ---------------------------------------------------------------------------
Debug_CaptureFetchByteComparison::
	push af  ; Save A (wQRTotalCodewords) - CRITICAL!
	push bc

	; Save inputs
	ld [$C7D0], a  ; Store wQRTotalCodewords first
	ld a, e
	ld [$C7D1], a  ; Store wQRByteIndex (incremented)

	; Calculate comparison result: total - index
	ld a, [$C7D0]  ; a = total
	sub e  ; a = total - index
	ld [$C7D2], a  ; Store difference

	; Capture flags (approximate - can't capture exact CP flags)
	; This is best-effort since we can't replay the exact CP operation
	ld a, [$C7D0]  ; a = total
	ld b, a
	ld a, e  ; a = index
	ld c, a
	ld a, b  ; a = total
	cp c     ; Compare total with index
	ld a, $00
	jr nc, .no_carry
	ld a, $01
.no_carry:
	ld [$C7D3], a  ; Store carry flag (1 if set, 0 if clear)

	ld a, b  ; a = total
	cp c     ; Compare again
	ld a, $00
	jr nz, .no_zero
	ld a, $01
.no_zero:
	ld [$C7D4], a  ; Store zero flag (1 if set, 0 if clear)

	; Increment call counter
	ld a, [$C7D5]
	inc a
	ld [$C7D5], a  ; Count how many times fetch_next_byte was called

	pop bc
	pop af  ; Restore A (wQRTotalCodewords) - CRITICAL!
	ret

; ---------------------------------------------------------------------------
; Debug_MarkExitRightColumn
; Marks that function exited via ret c after right column placement
; ---------------------------------------------------------------------------
Debug_MarkExitRightColumn::
	push af
	ld a, $E1
	ld [$C7E0], a  ; Marker: exited via ret c after right column (line ~182)
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_MarkExitLeftColumn
; Marks that function exited via ret c after left column placement
; ---------------------------------------------------------------------------
Debug_MarkExitLeftColumn::
	push af
	ld a, $E2
	ld [$C7E1], a  ; Marker: exited via ret c after left column (line ~197)
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_MarkExitDone
; Marks that function exited via .done (column underflow)
; Captures the column value that triggered the exit
; ---------------------------------------------------------------------------
Debug_MarkExitDone::
	push af
	ld a, $E3
	ld [$C7E2], a  ; Marker: exited via .done
	; Capture the column value (should have bit 7 set if underflow)
	ld a, [wQRDataTempCol]
	ld [$C7E3], a  ; Column value at exit
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureBitMaskState
; Captures bit mask and byte index state before exit
; ---------------------------------------------------------------------------
Debug_CaptureBitMaskState::
	push af
	ld a, [wQRBitPosition]
	ld [$C7E4], a  ; Last bit mask value before exit
	ld a, [wQRByteIndex]
	ld [$C7E5], a  ; Byte index when exit occurred
	ld a, [wQRCurrentByte]
	ld [$C7E6], a  ; Current byte value
	pop af
	ret

; ===========================================================================
; .try_place_bit Internal Tracing
; ===========================================================================

; ---------------------------------------------------------------------------
; Debug_TryPlaceBit_Entry
; Captures row/column at function entry and increments call counter
; Input: b = row, c = column
; ---------------------------------------------------------------------------
Debug_TryPlaceBit_Entry::
	push af
	ld a, b
	ld [$C7F0], a  ; Row
	ld a, c
	ld [$C7F1], a  ; Column

	; Increment call counter
	ld a, [$C7FE]
	inc a
	ld [$C7FE], a  ; Call counter

	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_TryPlaceBit_AfterReservedCheck
; Captures IsModuleReserved result
; Input: carry flag from IsModuleReserved
; ---------------------------------------------------------------------------
Debug_TryPlaceBit_AfterReservedCheck::
	push af
	ld a, $00
	jr nc, .not_reserved
	ld a, $01
.not_reserved:
	ld [$C7F2], a  ; 0=not reserved, 1=reserved
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_TryPlaceBit_BeforeSetModule
; Captures dark/light flag
; Input: a = dark/light flag (0=light, 1=dark)
; ---------------------------------------------------------------------------
Debug_TryPlaceBit_BeforeSetModule::
	push af
	ld [$C7F3], a  ; Store flag
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_TryPlaceBit_BeforeAdvance
; Captures bit mask before shift
; ---------------------------------------------------------------------------
Debug_TryPlaceBit_BeforeAdvance::
	push af
	ld a, [wQRBitPosition]
	ld [$C7F4], a  ; Mask before shift
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_TryPlaceBit_AfterMaskShift
; Captures bit mask after shift and zero flag status
; ---------------------------------------------------------------------------
Debug_TryPlaceBit_AfterMaskShift::
	push af
	ld a, [wQRBitPosition]
	ld [$C7F5], a  ; Mask after shift
	
	; Capture whether mask is zero (this affects jr nz decision)
	or a
	ld a, $00
	jr nz, .not_zero
	ld a, $01
.not_zero:
	ld [$C7F6], a  ; 0=not zero (will jump to .done_advance), 1=zero (will fetch)
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_TryPlaceBit_BeforeFetch
; Marks that we're about to call .fetch_next_byte
; ---------------------------------------------------------------------------
Debug_TryPlaceBit_BeforeFetch::
	push af
	ld a, $FA
	ld [$C7F7], a  ; Marker: about to fetch
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_TryPlaceBit_AfterFetch
; Captures carry flag from .fetch_next_byte and new mask
; ---------------------------------------------------------------------------
Debug_TryPlaceBit_AfterFetch::
	push af
	; Capture carry flag
	ld a, $00
	jr nc, .no_carry
	ld a, $01
.no_carry:
	ld [$C7F8], a  ; Carry from .fetch_next_byte
	
	; Capture new mask value
	ld a, [wQRBitPosition]
	ld [$C7F9], a  ; New mask (should be $80 if fetch succeeded)
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_TryPlaceBit_ExitPath
; Marks which exit path was taken
; Input: a = exit code (1=.done_advance, 2=.skip_module, 3=after ret c)
; ---------------------------------------------------------------------------
Debug_TryPlaceBit_ExitPath::
	push af
	ld [$C7FA], a  ; Exit path code
	
	; Capture carry flag at exit
	pop af
	push af
	ld a, $00
	jr nc, .carry_clear
	ld a, $01
.carry_clear:
	ld [$C7FB], a  ; Carry at exit (0=clear, 1=set)
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureCarryBeforeRetC
; Captures carry flag immediately before ret c instruction
; ---------------------------------------------------------------------------
Debug_CaptureCarryBeforeRetC::
	push af
	ld a, $00
	jr nc, .carry_clear
	ld a, $01
.carry_clear:
	ld [$C7FC], a  ; Carry flag right before ret c
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_CaptureCarryAfterTryPlaceBit
; Captures carry flag immediately after .try_place_bit returns
; ---------------------------------------------------------------------------
Debug_CaptureCarryAfterTryPlaceBit::
	push af
	ld a, $00
	jr nc, .carry_clear
	ld a, $01
.carry_clear:
	ld [$C7FD], a  ; Carry flag right after .try_place_bit
	pop af
	ret
