# QR Code ECC Testing Guide

## Quick Test Commands

### Run All QR Tests
```bash
python3 -m pytest tests/qr/ -v
```

### Run Only ECC Tests
```bash
python3 -m pytest tests/qr/test_ecc.py tests/qr/test_ecc_asm.py -v
```

### Regenerate GF(256) Tables
```bash
python3 tools/qr_gen_gf256_tables.py
```

### Regenerate Test Fixtures
```bash
python3 tools/qr_gen_fixtures.py
```

## Manual Testing with Emulator

### Using SameBoy (Recommended)

1. Build the ROM:
   ```bash
   make clean && make
   ```

2. Open in SameBoy:
   ```bash
   /Applications/SameBoy.app/Contents/MacOS/SameBoy pokered.gbc
   ```

3. In SameBoy debugger:
   - Set breakpoint at `GenerateECC`
   - Load test data into `wQRCodewords` (address in symbol file)
   - Step through execution
   - After completion, examine `wQRCodewords+44` for ECC bytes

4. Compare with expected:
   - See `data/qr/test_fixtures.asm` for expected values
   - Or use Python: `python3 tests/qr/test_ecc_asm.py`

### Test Data Examples

#### Bulbasaur Test Case (V3-L)
```
Data (55 bytes):
[See tests/qr/fixtures/bulbasaur_v3_data.bin]

Expected ECC (15 bytes):
BB EB 50 D0 38 C8 78 D0 2B 16 51 EF 00 88 0B
```

#### Charmander Test Case (V3-L)
```
Data (55 bytes):
[See tests/qr/fixtures/charmander_v3_data.bin]

Expected ECC (15 bytes):
89 40 5E E2 47 59 B9 A1 4A 54 78 F1 EB 4E 0A
```

## Memory Locations

Find these addresses in `pokered.sym`:

```
wQRCodewords       ; 70 bytes: [0-54]=data (55 bytes), [55-69]=ECC (15 bytes) - V3-L
GenerateECC        ; Function entry point
GF256Multiply      ; GF multiplication function
GFLog              ; 256-byte log table
GFExp              ; 512-byte exp table
GeneratorPolynomial ; Generator polynomial for V3-L
```

## Verifying Implementation

### 1. Check Tables Generated Correctly
```bash
python3 tools/qr_gen_gf256_tables.py
# Should output:
#   gf_mult(2, 3) = 6 (expected: 6)
#   Generator poly first coef: $01
#   Generator poly last coef: $5E
```

### 2. Verify Python Reference Works
```bash
python3 -m pytest tests/qr/test_ecc.py -v
# All 13 tests should pass
```

### 3. Verify Test Fixtures Match
```bash
python3 -m pytest tests/qr/test_ecc_asm.py::test_python_ecc_matches_fixtures -v
# Should verify all 5 fixtures match Python output
```

### 4. Print Test Cases for Manual Verification
```bash
python3 tests/qr/test_ecc_asm.py
# Prints all test cases with data and expected ECC
```

## Debugging Tips

### If ECC Output is Wrong

1. **Check GF multiplication first**:
   - Manually test `gf_mult(2, 3)` should be 6
   - Test `gf_mult(0, x)` should be 0
   - Test `gf_mult(1, x)` should be x

2. **Verify tables loaded correctly**:
   - Check `GFLog[1]` = 0
   - Check `GFLog[2]` = 1
   - Check `GFExp[0]` = 1
   - Check `GFExp[1]` = 2

3. **Verify generator polynomial**:
   - Should be 27 bytes long
   - First byte should be $01
   - Last byte should be $5E

4. **Test with all-zeros**:
   - Input: 55 bytes of $00 (V3-L data size)
   - Expected output: 15 bytes of $00 (V3-L ECC size)
   - This is the simplest test case

5. **Use debugger to step through**:
   - Set breakpoint at start of `GenerateECC`
   - Watch the ECC bytes being calculated
   - Compare intermediate values with Python

### If Build Fails

```bash
# Clean and rebuild
make clean && make

# Check for assembly errors
rgbasm -o test.o engine/qr/qr_ecc.asm

# Verify tables file exists
ls -lh data/qr/qr_ecc_tables.asm
```

## Performance Testing

### Cycle Counting

In SameBoy or BGB:
1. Set breakpoint at `GenerateECC` entry
2. Note cycle counter value
3. Set breakpoint at `GenerateECC` return
4. Run until return
5. Calculate difference

Expected: ~30,000 cycles (~28ms at 1.05MHz)

### Timing on Hardware

If testing on real Game Boy:
1. Use timer interrupt to measure
2. Expected: <30ms per ECC generation
3. Total QR generation target: <3 seconds

## Test Coverage

Current test coverage:
- ✅ GF(256) table generation
- ✅ GF multiplication (5 test cases)
- ✅ ECC generation for V3-L (55 data + 15 ECC)
- ✅ Test fixtures (5 Pokémon, V3/V5/V11 versions)
- ⏳ Assembly validation (pending emulator)
- ⏳ Performance measurement (pending hardware)

## References

- `PHASE4_COMPLETE.md` - Detailed implementation documentation
- `tests/qr/test_ecc.py` - Python reference implementation
- `engine/qr/qr_ecc.asm` - Assembly implementation
- `data/qr/qr_ecc_tables.asm` - GF(256) lookup tables
