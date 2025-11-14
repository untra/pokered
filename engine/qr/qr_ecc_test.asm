; QR Code ECC Test Harness
; ========================
; This is a standalone test that can be called to validate the ECC implementation
;
; To use:
; 1. Build ROM with this included
; 2. INCLUDE appropriate test_fixtures_vX.asm file BEFORE this file
; 3. Set breakpoint at TestECCEntry
; 4. Call the function
; 5. Check wQRTestResults for pass/fail status

SECTION "QR ECC Test", ROMX

; Test result structure
; wQRTestResults[0] = number of tests passed
; wQRTestResults[1] = number of tests failed
; wQRTestResults[2] = current test index (0-4)

; Main test entry point
TestECCEntry::
	; Initialize test results
	; 0 tests passed
	xor a
	ld [wQRTestResults], a
	; 0 tests failed
	ld [wQRTestResults + 1], a
	; Current test = 0
	ld [wQRTestResults + 2], a

	; Test 1: Bulbasaur
	ld a, 0
	ld [wQRTestResults + 2], a
	call TestBulbasaur
	jr nz, .test1_fail
	ld hl, wQRTestResults
	inc [hl]
	jr .test2
.test1_fail:
	ld hl, wQRTestResults + 1
	inc [hl]

.test2:
	; Test 2: Charmander
	ld a, 1
	ld [wQRTestResults + 2], a
	call TestCharmander
	jr nz, .test2_fail
	ld hl, wQRTestResults
	inc [hl]
	jr .test3
.test2_fail:
	ld hl, wQRTestResults + 1
	inc [hl]

.test3:
	; Test 3: Squirtle
	ld a, 2
	ld [wQRTestResults + 2], a
	call TestSquirtle
	jr nz, .test3_fail
	ld hl, wQRTestResults
	inc [hl]
	jr .test4
.test3_fail:
	ld hl, wQRTestResults + 1
	inc [hl]

.test4:
	; Test 4: Pikachu
	ld a, 3
	ld [wQRTestResults + 2], a
	call TestPikachu
	jr nz, .test4_fail
	ld hl, wQRTestResults
	inc [hl]
	jr .test5
.test4_fail:
	ld hl, wQRTestResults + 1
	inc [hl]

.test5:
	; Test 5: Mew
	ld a, 4
	ld [wQRTestResults + 2], a
	call TestMew
	jr nz, .test5_fail
	ld hl, wQRTestResults
	inc [hl]
	jr .done
.test5_fail:
	ld hl, wQRTestResults + 1
	inc [hl]

.done:
	; Check if all tests passed
	ld a, [wQRTestResults]
	cp 5
	jr z, .all_pass

	; At least one test failed
	xor a
	ret

.all_pass:
	; All tests passed!
	ld a, $FF
	ret


; Test individual Pokémon
TestBulbasaur::
	ld hl, TestData_Bulbasaur
	ld de, TestECC_Bulbasaur
	jp TestECCWithData

TestCharmander::
	ld hl, TestData_Charmander
	ld de, TestECC_Charmander
	jp TestECCWithData

TestSquirtle::
	ld hl, TestData_Squirtle
	ld de, TestECC_Squirtle
	jp TestECCWithData

TestPikachu::
	ld hl, TestData_Pikachu
	ld de, TestECC_Pikachu
	jp TestECCWithData

TestMew::
	ld hl, TestData_Mew
	ld de, TestECC_Mew
	jp TestECCWithData


; Test ECC generation with given data
; Input:
;   HL = pointer to test data (55 bytes)
;   DE = pointer to expected ECC (15 bytes)
; Output:
;   Zero flag set if test passed, clear if failed
; Destroys: all registers
TestECCWithData::
	push de  ; Save expected ECC pointer

	; Copy test data to wQRCodewords
	ld de, wQRCodewords
	ld bc, 55
	call QRTestCopyData

	; Generate ECC
	call GenerateECC

	; Compare generated ECC with expected
	pop hl                      ; HL = expected ECC pointer
	ld de, wQRCodewords + 55    ; DE = generated ECC (start of ECC region)
	ld b, 15                    ; 15 bytes to compare

.compare_loop:
	ld a, [de]
	cp [hl]
	jr nz, .mismatch
	inc de
	inc hl
	dec b
	jr nz, .compare_loop

	; All bytes matched - test passed
	; Set zero flag
	xor a
	ret

.mismatch:
	; Test failed - store mismatch info
	ld a, b                     ; A = bytes remaining when mismatch found
	ld [wQRTestMismatchPos], a
	ld a, [de]                  ; A = actual value
	ld [wQRTestActualByte], a
	ld a, [hl]                  ; A = expected value
	ld [wQRTestExpectedByte], a

	; Clear zero flag to indicate failure
	or 1
	ret


; Copy data (simple memcpy)
; Input:
;   HL = source
;   DE = destination
;   BC = length
QRTestCopyData:
.loop:
	ld a, [hli]
	ld [de], a
	inc de
	dec bc
	ld a, b
	or c
	jr nz, .loop
	ret


; RAM for test results
SECTION "QR Test Results", WRAM0

wQRTestResults:: ds 3
wQRTestMismatchPos:: db
wQRTestActualByte:: db
wQRTestExpectedByte:: db
