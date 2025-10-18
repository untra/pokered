# QR Code Test ROM

## Overview

This is a dedicated minimal Game Boy ROM specifically created to test the QR code ECC (Error Correction Code) implementation. Unlike the main pokered ROM, this test ROM boots directly into the test harness and displays results on screen.

## Building and Running

### Build the Test ROM

```bash
make test-rom
```

This creates `qr_test.gbc` - a 32KB ROM containing only the test harness and ECC implementation.

### Run the Test ROM

```bash
make run-test-rom
```

This builds the test ROM (if needed) and launches it in SameBoy.

### Clean Up

```bash
make tidy
```

This removes the test ROM and all build artifacts.

## What the Test ROM Does

1. **Boots to test screen**: No title screen or game initialization
2. **Runs 5 ECC tests**: Tests Bulbasaur, Charmander, Squirtle, Pikachu, and Mew fixtures
3. **Displays results**: Shows "TESTS PASSED: X" and "TESTS FAILED: X"
4. **Shows status**: Displays either "ALL TESTS PASS!" or "SOME TESTS FAIL"
5. **Halts**: Enters infinite loop waiting for user input

## Test Results Interpretation

### Success
```
QR ECC TEST ROM

TESTS PASSED: 5

TESTS FAILED: 0

ALL TESTS PASS!
```

### Failure
```
QR ECC TEST ROM

TESTS PASSED: X

TESTS FAILED: Y

SOME TESTS FAIL
```

If any tests fail, you can use the SameBoy debugger to inspect memory:
- `wQRTestResults` at address shown in `.sym` file
- `wQRCodewords` contains the last test's data + ECC output

## Technical Details

### Files Created

- `qr_test_rom.asm` - Minimal test ROM assembly code
- `test_layout.link` - Linker layout for test ROM
- `qr_test.gbc` - Built test ROM (32KB)
- `qr_test.map` - Memory map
- `qr_test.sym` - Symbol file for debugging

### ROM Specifications

- **Size**: 32KB (MBC1, no RAM, no battery)
- **Title**: "QR ECC TEST"
- **ROM Bank 0**: Test harness, display routines, startup code
- **ROM Bank 1**: QR ECC implementation and test fixtures
- **WRAM**: QR code buffers and test results

### Memory Layout

**WRAM (Working RAM)**:
- `wQRCodewords`: 70 bytes (44 data + 26 ECC)
- `wQRTestResults`: 3 bytes ([tests_passed, tests_failed, current_index])

**ROM Bank 1**:
- GF(256) log/exp tables
- Generator polynomial
- Test fixtures (5 test cases)
- ECC generation code
- Test harness

## Advantages Over Main ROM Testing

1. **Fast boot**: No game initialization, goes straight to tests
2. **Visual output**: Results displayed on screen, no debugger required
3. **Standalone**: Can be distributed/tested independently
4. **Minimal**: Only 32KB vs 1MB for full pokered ROM
5. **No side effects**: Doesn't modify game save data or state

## Integration with Main ROM

The same ECC implementation files are used in both:
- `engine/qr/qr_ecc.asm` - ECC generation
- `engine/qr/qr_ecc_test.asm` - Test harness
- `data/qr/qr_ecc_tables.asm` - GF(256) tables
- `data/qr/test_fixtures.asm` - Test data

This ensures the test ROM validates the exact same code that will run in the main game.

## Debugging

To debug with SameBoy:

1. Build and run: `make run-test-rom`
2. Open debugger: Press `Cmd+D` (macOS) or `Ctrl+D` (Windows/Linux)
3. Check symbols: The `.sym` file shows all memory addresses
4. Set breakpoints: Use `breakpoint <address>` or `breakpoint <symbol>`
5. Inspect memory: Use `examine <address>` or `examine <symbol>`

Example debugging session:
```
# Set breakpoint at test entry
breakpoint TestECCEntry

# Run until breakpoint
continue

# Step through code
step

# Check test results
examine wQRTestResults

# Check ECC output
examine wQRCodewords+44
```

## Future Enhancements

Potential additions to the test ROM:

1. **Display QR code visually**: Show the actual 29×29 QR matrix
2. **More test cases**: Add edge cases and stress tests
3. **Performance metrics**: Display execution time
4. **Interactive mode**: Allow cycling through individual tests with buttons
5. **Comparison display**: Show expected vs actual ECC bytes side-by-side

## License

Same as pokered - https://github.com/pret/pokered

---

**Created**: October 18, 2025
**Purpose**: Validate QR ECC implementation (Phase 4 complete, Phase 5 pending)
