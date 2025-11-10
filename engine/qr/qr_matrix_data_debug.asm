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
; Records first strip completion event
; ---------------------------------------------------------------------------
Debug_MarkStripComplete::
	push af
	ld a, [wQRDebugSequenceStripComplete]
	or a
	jr nz, .skip_mark
	ld a, $07
	ld [wQRDebugSequenceStripComplete], a
.skip_mark:
	pop af
	ret

; ---------------------------------------------------------------------------
; Debug_LogTimingColumnCheck
; Logs if we just hit column 6 (will be skipped on next iteration)
; Input: c = column value
; ---------------------------------------------------------------------------
Debug_LogTimingColumnCheck::
	push af
	ld a, c
	cp 6
	jr nz, .no_timing_skip
	ld a, $01
	ld [$C740], a  ; Flag that timing skip will occur
.no_timing_skip:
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
; $C7FE - Bad col value (halt marker)
; $C7FF - Bad row value (halt marker)
