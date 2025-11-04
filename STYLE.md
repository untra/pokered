# Style Guide

Some of the code will disagree with this guide. Older code is less likely to be correct. Use your best judgement.

When you come across an edge case that isn't referenced in this guide, please add it.


## Comments

```asm
; Use tabs for indentation, and spaces for alignment.
; When tabs get in the way of alignment, use spaces instead.

; Comments lead with spaces after the semicolon.

; 80 char soft limit. This isn't enforced, but you should try to keep lines from being any longer.
; rgbasm doesn't have newline escapes so there's no avoiding exceeding the limit for longer macros.

; capitalization and punctuation dont matter
; but it should be consistent with the surroundings

; Space out paragraphs with two newlines. Don't put ;s on blank lines.

; Code comments should be wrapped to whatever
; is most readable rather than what's closest
; to the 80 char limit.

; Especially since most code is going to be
; under 30 chars per line, including tabs.

; Comments should go above the code they're describing, not below, and not inline.
	ld a, [hl]
	add b
	ld [hl], a
	ret

; Avoid comments on the same line as instructions.
	cp 10
	jr c, .elsewhere ; don't do this

; If you have a larger comment and want to make
; a side note on a snippet of code:
	; You can indent the comment,
	; but each line should be shorter
	; and spaced away from the parent comment
	halt
	nop

; To comment out code, put the ; before the tab indent.
;	nop
	cp 10
;	jr c, .bye
	ret
```

## Labels

```asm
; ROM Labels
PascalCase: ; label
PascalCase:: ; global label
.snake_case ; local jump
.PascalCase: ; an atomic chunk of code or data that's local
; don't define unused labels when a comment would do

; Labels are prefixed with lower case letters depending on location
wPascalCase: ; wram
sPascalCase: ; sram
vPascalCase: ; vram
hPascalCase: ; hram
PascalCase:  ; rom

; Some constants are also prefixed
DEF rBGP EQU $ff47 ; hardware register

; Most other constants should be upper case
DEF UPPER_CASE EQU 1

; Long lists of constants should be aligned
DEF SHORT_CONSTANT       EQU 1
DEF LONGER_CONSTANT      EQU 2
DEF PRETTY_LONG_CONSTANT EQU 3
DEF TINY                 EQU 4

DEF BUT_ONLY_RELATED_CONSTANTS EQU 5
```

## Directives

```asm
; meta and high-level directives should be uppercase
SECTION "section", ROMX
INCLUDE "filename"
INCBIN "filename"
MACRO my_macro
	nop
ENDM
DEF TEST EQUS "test"
PURGE TEST
DEF TEST EQU 2

; data macros should be lowercase
	db 1
	dw 2
	my_macro SOME_CONSTANT
	; one exception is RGB
	RGB 31, 31, 31

; code macros are currently lowercase but this seems to be causing confusion with actual instructions
	ld b, TEST
	farcall DistantFunction
	ret

; the rest is up to you, just be consistent (prefer lowercase)
set X, 1
rept 10
	nop
endr
```

## Macros

```asm
MACRO when_in_doubt_lowercase

; only shift if it's required or more readable
	; dont
	db \1
	shift
	db \1

	; do
rept 10
	db \1
	shift
endr

	; do
	db \1, \2, \3, \4, \5
	shift 5
	db \1, \2, \3, \4, \5

ENDM


MACRO UPPER_CASE_IS_OK_SOMETIMES

; but I can't think of any examples besides ACRONYMS
ENDM
```
## Smart opportunities to refactor
Keep an eye out for opportunities to refactor them.

### Take advantage of up-to-date rgbds features

As of 0.3.7, we have these features that are little-used:

- `HIGH()` and `LOW()` work for constants
- `BANK(@)` gets the current bank; `BANK("Section Name")` is also valid (some labels can thus be removed)
- `\` continues lines, like in C or Python, which could help clean up long macros (`trainer`, `npctrade`) and implement new ones (like for data/trainers/attributes.asm or data/pokemon/base_stats/\*.asm)
- `assert` verifies implicit assumptions that are necessary for the code to work


### Meaningless temporary labels

Look for `UnknownText_*`, `UnknownScript_*`, `Unknown_*`, `Function_*` and `MovementData_*`.


### Hard-coded "magic numbers"

Most of the time, raw numbers should not exist because there are more meaningful replacements. Examples:

- `BANK(Label)`: Mostly finished for WRAM labels, but still a problem with mobile code.
- `SomeLabelEnd - SomeLabel`: Some structs and sub-structs still have hard-coded sizes like this.
- `(SomeGFXLabel.End - SomeGFXLabel) / LEN_2BPP_TILE`: pokered and pokegold-spaceworld already do this.
- Bit flags: Use `SOME_BIT_F` constants instead of hard-coding bits 0-7 for the `bit`/`res`/`set` instructions. Find opportunities with:
```bash
grep -rE --include='*.asm' --exclude-dir=mobile '^\s(bit|res|set) [0-7],'
```
- Bit masks: Use `1 << SOME_BIT_F` masks and the `maskbits` macro.
- Jumptable indexes: Look for raw values being loaded into `[wJumptableIndex]`.


### Text label styles in [data/text/](../tree/master/data/text/)

Currently a mixture of `Text_*`, `*Text`, and `BattleText_*`. Likewise for the [engine/](../tree/master/engine/) labels that just `text_far` to one of them.

The convention that should be used is as follows:

- Use suffixes, i.e. not `Text_Something`, but `SomethingText`. Same for `Movement`.
- Labels that are referenced through `text_far` should be prefixed with an underscore, e.g. `SomethingText: text_far _SomethingText`.


### WRAM label style

- `wMapObjects` and friends to be re-formatted to `wObjectEvents`
- `wObjectStructs` and friends to be re-formatted to `wMapObjects`
- Removal of struct macros which include only a partial label definition (e.g. `wNorthMapConnection:: map_connection_struct wNorth`)


### Project structure

- Split big files into meaningful parts
- Give files meaningful names
- Remove redundancy in names such as `thing/thing_subthing.asm` → `thing/subthing.asm`
- Move files into their proper directories:
  - Palettes in `gfx/`
  - Pointer tables in `data/`
- Group related things in meaningful directories.
- Future of `SECTION`s; Namely determining the purpose of them and when they should be defined. 

### Unused/Unreferenced/Stubs

Currently, a mixture of `UnusedFunction`, `Unreferenced_Function` and `StubbedFunction` is being used. This should be changed, where appropriate names can be given, to comments right after the label in question, meaning the following:

- `unused` for code or data that is referenced but never used, through branches that are never taken during normal gameplay
- `unreferenced` for code or data that's never referenced, thus can never be used, even with glitches, short of arbitrary code execution
- `stub` for functions that were supposed to do something but don't, because their functionality was removed


## Debugging and Testing Practices

### Test Timing and Validation

When writing integration tests that validate memory state:

- **Wait for completion**: Don't check intermediate state during multi-stage operations. If a function has an intentional delay (like display timing), tests must wait for that delay plus any cleanup/restoration logic.
- **Document expected flow**: Complex test routines may intentionally corrupt then restore data (e.g., tile conversion consuming matrix data, then restoration for validation). Comment this clearly.
- **Frame counts matter**: PyBoy tests should tick enough frames to allow:
  - Initial operation completion
  - Any deliberate wait periods (e.g., 180-frame QR display)
  - Data restoration for validation

Example: Don't check `wQRMatrix` at 60 frames if the routine waits 180 frames before restoring it.

### Instrumentation and Root Cause Analysis

When debugging complex multi-stage operations:

1. **Start with minimal instrumentation**: Add single-byte reads to scratch RAM before adding complex logging
2. **Verify both source and destination**: Check that ROM reads succeed AND RAM writes complete
3. **Check timing, not just correctness**: If data appears correct sometimes but not others, suspect timing issues before code bugs
4. **Test the test**: If validation fails but visual output looks correct, the test harness may be checking at the wrong time

**Anti-pattern**: Assuming code is broken when tests fail. Check test assumptions first.

### Code Duplication and Shared Logic

When two functions calculate the same value (e.g., bit indices, byte addresses):

- **Prefer refactoring over duplication**: Extract shared calculations into a common helper function
- **Use proven implementations**: If one version is thoroughly tested, make the other call it rather than reimplementing
- **Document why duplication exists**: If performance requires duplication, comment the relationship and maintenance requirements

Example from QR codebase:
```asm
; DON'T duplicate bit index calculation
QRLookupModule::
    ; ... calculate row * width + col manually ...

; DO reuse proven code
QRLookupModule::
    ; ... coordinate transforms ...
    call GetModuleAddress  ; leverage tested implementation
    and [hl]
    ret
```

### Register Usage and Data Flow

When reusing registers across calculation stages:

- **Document register lifecycle**: Comment when a register's purpose changes (e.g., "d was tile_x, now canvas_x")
- **Verify consumption order**: Ensure values are fully consumed before registers are repurposed
- **Test boundary conditions**: Verify 16-bit overflow safety for max values (document safety margins)

Example:
```asm
; d/e: tile coordinates (0-3, consumed by line 350)
; b/c: canvas coordinates (0-31, consumed by line 365)
; d/e: module coordinates (0-36, reused after b/c done)
```

### Bank Switching Validation

When working with banked ROM data:

- **Test early and late**: Verify bank is correct both at function entry and after cross-bank calls
- **Instrument bank register**: Temporarily save `[rROMB0]` to scratch RAM to track switching
- **Check both success and failure paths**: Bank corruption often happens in error handling

### Overflow and Capacity Checking

When performing arithmetic that approaches limits:

- **Document max values**: Comment the largest possible intermediate results
- **Add assertions**: Use `assert` to verify assumptions about value ranges
- **Test at boundaries**: Create test cases for maximum QR versions/sizes
- **Calculate safety margins**: Document headroom (e.g., "V11 max 3720, 16-bit max 65535, 94.3% headroom")

### Test Coverage Strategy

For mathematical/algorithmic code:

1. **Python reference first**: Write expected behavior in high-level language
2. **Generate fixtures**: Auto-generate test data from Python to ensure consistency
3. **Test all boundaries**: Min, max, and edge cases for each version/variant
4. **Integration tests last**: Only test ROM behavior after unit tests pass

**Don't skip Python tests** even if assembly seems simpler. The reference implementation is the source of truth.

### Symptoms vs Root Causes

Common symptom/cause mismatches encountered:

| Symptom | Likely Root Cause | Debug Approach |
|---------|------------------|----------------|
| All-zero buffer | Data never written OR timing issue | Instrument write point, check frame count |
| Every-other-byte corruption | Pointer arithmetic bug OR intended consumption | Check if restoration happens later |
| Bank read returns 0x00 | Bank switched OR ROM not built | Check `[rROMB0]`, rebuild ROM |
| Test passes in one tool, fails in another | Test timing difference | Increase frame count, add delays |
| Coordinate calculation wrong | Overflow OR test setup | Check 16-bit limits, verify test inputs |

**Key lesson**: When debugging, assume your test is wrong before assuming the code is wrong, especially if:
- Visual output looks correct
- Data appears correct at some point but not at test time
- One validation tool succeeds while another fails
