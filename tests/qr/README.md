# QR Code Test Suite for Pokémon Red

This directory contains a comprehensive Test-Driven Development (TDD) infrastructure for validating the QR code generation implementation in Game Boy Z80 assembly.

## Overview

The test suite implements a **multi-layer testing pyramid** to ensure correctness of the QR code implementation:

1. **Layer 1: Reference Implementation** - Python implementations that produce known-good outputs
2. **Layer 2: Binary Comparison** - Compare Python vs Assembly outputs byte-for-byte
3. **Layer 3: Visual Validation** - Verify QR codes are scannable
4. **Layer 4: Integration Testing** - Manual testing on hardware/emulators

## Quick Start

### Install Dependencies

```bash
pip install -r tests/requirements.txt
```

### Run All Tests

```bash
# From pokered root directory
python3 -m pytest tests/qr/ -v
```

### Run Specific Test Modules

```bash
# Alphanumeric encoding tests
python3 -m pytest tests/qr/test_alphanumeric.py -v

# Reed-Solomon ECC tests
python3 -m pytest tests/qr/test_ecc.py -v
```

## Test Modules

### `test_alphanumeric.py`
Tests the alphanumeric encoding mode for QR Code Version 3.

**Key Components:**
- `AlphanumericEncoder` - Reference implementation
- Character table mapping (0-9, A-Z, special chars)
- Pair encoding algorithm (11-bit values)
- Padding and terminator logic

**Test Coverage:**
- ✅ Character table validation
- ✅ Invalid character detection
- ✅ Simple encoding
- ✅ Sample URL encoding
- ✅ Edge cases (odd/even length, max capacity)
- ✅ Padding bytes verification

**Example:**
```python
encoder = AlphanumericEncoder()
url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
data_bytes = encoder.encode(url)  # Returns 55 bytes (V3-L)
```

### `test_ecc.py`
Tests Reed-Solomon Error Correction for QR Code V3-L.

**Key Components:**
- `QRReedSolomon` - Reference implementation using `reedsolo`
- Generator polynomial configuration (degree 26)
- GF(256) arithmetic
- ECC codeword generation

**Specifications:**
- Data capacity: 55 bytes (V3-L per QR spec)
- ECC codewords: 15 bytes (V3-L per QR spec)
- Total codewords: 70 bytes
- Blocks: 1
- Primitive polynomial: 0x11D

**Test Coverage:**
- ✅ Basic ECC generation
- ✅ Determinism verification
- ✅ Single-bit change detection
- ✅ Avalanche effect validation
- ✅ Test vector generation for assembly

**Example:**
```python
rs = QRReedSolomon()
ecc_bytes = rs.generate_ecc(data_bytes)  # Returns 15 bytes (V3-L)
full_codewords = rs.generate_full_codewords(data_bytes)  # Returns 70 bytes
```

## TDD Workflow

### Writing Assembly Code with TDD

Follow this workflow for each component:

#### 1. Write Python Reference First
```python
# In tests/qr/test_component.py
def test_my_feature():
    expected = [0x12, 0x34, 0x56]
    result = my_reference_impl()
    assert result == expected
```

#### 2. Generate Test Vectors
```python
# Generate expected outputs as assembly constants
def test_generate_fixtures():
    result = my_reference_impl()
    # Save to fixtures/my_feature.asm
    # Or use for binary comparison
```

#### 3. Write Assembly Stub
```asm
; In engine/qr/qr_component.asm
MyFunction::
    ; TODO: Implement
    ret
```

#### 4. Build and Test
```bash
make
# Run emulator with test harness
# Extract memory, compare with Python output
```

#### 5. Implement (TDD Green)
```asm
MyFunction::
    ; Actual implementation
    ld a, $12
    ; ...
    ret
```

#### 6. Verify and Iterate
```bash
# Run tests again
python3 -m pytest tests/qr/ -v
```

## Test Fixtures

The `fixtures/` directory contains known-good test data:

- **`urls.txt`** - Sample URLs for testing
- **`codewords.bin`** - Pre-encoded data + ECC bytes
- **`qr_matrices/`** - Complete QR code matrices (29×29)

### Generating New Fixtures

```python
# From Python
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon

encoder = AlphanumericEncoder()
rs = QRReedSolomon()

url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
data = encoder.encode(url)
ecc = rs.generate_ecc(data)

# Now use data + ecc for assembly validation
```

## Assembly Validation Strategy

### Binary Comparison Tests

After implementing assembly code, validate using:

```python
# pseudo-code for assembly validation
def test_assembly_alphanumeric():
    # Build ROM with test hooks
    rom = build_test_rom()

    # Run in emulator
    emulator = Emulator(rom)
    emulator.write_memory(wQRURLBuffer, test_url)
    emulator.call_function("EncodeAlphanumeric")

    # Extract results
    result = emulator.read_memory(wQRCodewords, 44)

    # Compare with Python reference
    expected = python_encode(test_url)
    assert result == expected
```

### Memory Layout for Testing

When implementing assembly, expose these buffers for testing:

```asm
; In ram/wram.asm
wQRURLBuffer::     ds 64    ; Input URL (expanded buffer)
wQRCodewords::     ds 70    ; Data (55) + ECC (15) - V3-L
wQRTileBuffer::    ds 256   ; Final tiles for VRAM
```

## Example Test Vectors

### Test Vector 1: Bulbasaur
```
URL: HTTP://GBQR.US/GAME01/ABC4/001C4E (33 chars)

Data (55 bytes for V3-L):
  [See test fixtures at tests/qr/fixtures/bulbasaur_v3_data.bin]

ECC (15 bytes for V3-L):
  BB EB 50 D0 38 C8 78 D0 2B 16 51 EF 00 88 0B
```

Run `test_generate_test_vectors_for_assembly()` to generate complete vectors.

## Tools and Utilities

### `gb_harness.py` ✅
Emulator interface for running assembly tests using PyBoy:

**Features:**
- Load ROMs in headless mode (no GUI)
- Memory read/write: `harness.read_memory(0xC000, 44)`
- Execution control: `harness.tick(frames=100)`
- Screenshot capture: `harness.screenshot("test.png")`
- VRAM tile access: `harness.read_vram_tiles(0, 16)`
- State save/load for repeatability

**Example:**
```python
from tests.qr.gb_harness import GameBoyTestHarness

with GameBoyTestHarness("pokered.gbc") as harness:
    # Write test data
    harness.write_memory(0xC000, [0x12, 0x34, 0x56])

    # Execute for 100 frames
    harness.tick(100)

    # Read result (example: 55 data bytes for V3-L)
    result = harness.read_memory(0xC000, 55)

    # Capture screenshot
    image = harness.screenshot("test.png")
```

**Integration Tests:**
See `test_assembly_integration.py` for examples of:
- Comparing assembly output vs Python reference
- Binary comparison testing
- Screenshot-based validation

### `validate_qr.py` (TODO)
Visual QR code validation:
- Convert tile buffer to PNG
- Decode QR code with scanner
- Verify URL matches expected

## Coverage Goals

- ✅ Unit tests: 100% of Python reference code
- 🔄 Integration tests: All 151 Pokémon species
- 🔄 Visual validation: Random sample of 20 QR codes
- 🔄 Performance tests: Generation < 3 seconds

## Next Steps

1. Implement QR matrix generation tests
2. Create emulator test harness
3. Generate comprehensive test fixtures
4. Implement assembly code using TDD
5. Set up CI/CD pipeline

## Resources

- [Thonky QR Code Tutorial](https://www.thonky.com/qr-code-tutorial/)
- [ISO/IEC 18004 - QR Code Specification](https://www.iso.org/standard/62021.html)
- [reedsolo Documentation](https://github.com/tomerfiliba/reedsolomon)
- [pokered Wiki](https://github.com/pret/pokered/wiki)

## Contributing

When adding new tests:

1. Follow existing test patterns
2. Use descriptive test names
3. Add docstrings explaining what is tested
4. Generate test vectors for assembly validation
5. Update this README with new components

---

**Status**: 🚧 Phase 1 in progress - Foundation and reference implementations complete
