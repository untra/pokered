"""
QR Codeword Buffer Validation Test

Validates that the ASM encoding and ECC generation produces identical
codewords to the Python reference implementation.

This test helps isolate whether QR generation bugs are in:
- Encoding/ECC phase (codewords differ) → Fix qr_encode.asm or qr_ecc.asm
- Matrix generation phase (codewords match) → Fix qr_matrix_data.asm

Test procedure:
1. Run qr_test_v3.gbc ROM to encode URL and generate ECC
2. Read wQRCodewords buffer from emulator memory
3. Compare against Python reference codewords byte-by-byte
4. Report any mismatches with detailed diagnostics
"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness
from tests.qr.symbol_loader import load_symbol_table
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon
from tools.qr_version_metadata import DEFAULT_VERSION_ID, get_version


# Test URL (must match qr_test_v3.gbc ROM)
TEST_URL = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


def generate_python_codewords(url):
    """Generate expected codewords from Python reference"""
    # Get version metadata
    version_meta = get_version(DEFAULT_VERSION_ID)

    # Encode URL
    encoder = AlphanumericEncoder(data_capacity=version_meta.data_codewords)
    data_codewords = encoder.encode(url)

    # Generate ECC
    rs = QRReedSolomon(ecc_symbols=version_meta.ecc_codewords)
    ecc_codewords = rs.generate_ecc(data_codewords)

    # Combine
    total_codewords = data_codewords + ecc_codewords

    return data_codewords, ecc_codewords, total_codewords


def read_asm_codewords(harness, symbols):
    """Read wQRCodewords buffer from emulator memory"""
    wQRCodewords_addr = symbols["wQRCodewords"]

    # Read 70 bytes (55 data + 15 ECC)
    version_meta = get_version(DEFAULT_VERSION_ID)
    total_bytes = version_meta.data_codewords + version_meta.ecc_codewords

    codewords = list(harness.read_memory(wQRCodewords_addr, total_bytes))

    return codewords


def test_codeword_buffer_validation():
    """
    Validate that ASM encoding and ECC produces identical codewords to Python.

    This test verifies the correctness of:
    - qr_encode.asm (alphanumeric encoding)
    - qr_ecc.asm (Reed-Solomon error correction)
    - Memory management (no buffer corruption)
    """
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    print("\n" + "=" * 70)
    print(" QR CODEWORD BUFFER VALIDATION")
    print("=" * 70)

    # Generate Python reference codewords
    print(f"\n[1/3] Generating Python reference codewords...")
    print(f"   URL: {TEST_URL}")

    py_data, py_ecc, py_total = generate_python_codewords(TEST_URL)

    print(f"   Data codewords: {len(py_data)} bytes")
    print(f"   ECC codewords:  {len(py_ecc)} bytes")
    print(f"   Total:          {len(py_total)} bytes")

    # Run ASM implementation
    print(f"\n[2/3] Running ASM implementation ({ROM_PATH})...")

    with GameBoyTestHarness(str(ROM_PATH), headless=True) as harness:
        # Wait for encoding and ECC to complete
        # (Matrix generation happens later, we want to read codewords before that)
        wait_frames = 6000  # ~100 seconds, enough for full QR generation
        timeout_seconds = 120  # 2-minute timeout (slightly longer than expected)

        print(f"   Running for {wait_frames} frames (~{wait_frames//60}s) with {timeout_seconds}s timeout...")

        # Progress callback to show we're not hung
        def show_progress(current, total):
            elapsed = current / 60  # Convert frames to seconds
            print(f"      ... {current}/{total} frames ({elapsed:.1f}s elapsed)")

        try:
            harness.tick(wait_frames, timeout_seconds=timeout_seconds, progress_callback=show_progress)
        except TimeoutError as e:
            pytest.fail(f"ROM execution timed out: {e}")

        # Load symbols
        symbols = load_symbol_table(Path(ROM_PATH))

        # Read ASM codewords
        asm_codewords = read_asm_codewords(harness, symbols)
        print(f"   ✓ Read {len(asm_codewords)} bytes from wQRCodewords")

    # Compare codewords
    print(f"\n[3/3] Comparing ASM vs Python codewords...")

    version_meta = get_version(DEFAULT_VERSION_ID)
    data_boundary = version_meta.data_codewords  # 55

    mismatches = []
    data_errors = 0
    ecc_errors = 0

    for i in range(len(py_total)):
        asm_byte = asm_codewords[i]
        py_byte = py_total[i]

        if asm_byte != py_byte:
            is_data = i < data_boundary
            mismatches.append({
                'index': i,
                'asm': asm_byte,
                'python': py_byte,
                'zone': 'DATA' if is_data else 'ECC'
            })

            if is_data:
                data_errors += 1
            else:
                ecc_errors += 1

    # Display results
    print("\n" + "=" * 70)
    print(" COMPARISON RESULTS")
    print("=" * 70)

    if len(mismatches) == 0:
        print("\n🎉 PERFECT MATCH!")
        print("✅ All data codewords match Python reference")
        print("✅ All ECC codewords match Python reference")
        print(f"✅ All {len(py_total)} bytes identical")
        print("\n→ Encoding and ECC logic is CORRECT")
        print("→ Bug must be in matrix generation (qr_matrix_data.asm)")
        print("→ Or in module writing (SetModuleDark/SetModuleLight)")
        return True

    # Report mismatches
    print(f"\n❌ CODEWORD MISMATCH DETECTED")
    print(f"   Total errors: {len(mismatches)} out of {len(py_total)} bytes")
    print(f"   Data errors:  {data_errors} (out of {data_boundary} data bytes)")
    print(f"   ECC errors:   {ecc_errors} (out of {len(py_ecc)} ECC bytes)")
    print(f"   Accuracy:     {(len(py_total) - len(mismatches)) / len(py_total) * 100:.1f}%")

    # Categorize errors
    if data_errors > 0 and ecc_errors == 0:
        print("\n⚠️  DATA ENCODING ERRORS (ECC is correct)")
        print("→ Bug in qr_encode.asm (alphanumeric encoding)")
        print("→ Check URL encoding, character pair packing, or byte assembly")

    elif data_errors == 0 and ecc_errors > 0:
        print("\n⚠️  ECC GENERATION ERRORS (Data is correct)")
        print("→ Bug in qr_ecc.asm (Reed-Solomon error correction)")
        print("→ Check GF(256) arithmetic, polynomial division, or table lookups")

    elif data_errors > 0 and ecc_errors > 0:
        # Check if ECC errors are cascading from data errors
        # (If data is wrong, ECC will also be wrong)
        if ecc_errors >= data_errors:
            print("\n⚠️  DATA ENCODING ERRORS (ECC errors are cascading)")
            print("→ Primary bug in qr_encode.asm")
            print("→ ECC errors are consequence of wrong input data")
        else:
            print("\n⚠️  BOTH DATA AND ECC ERRORS (Independent issues)")
            print("→ Multiple bugs in encoding and ECC")

    # Show first 20 mismatches
    print(f"\n   First {min(20, len(mismatches))} mismatches:")
    for m in mismatches[:20]:
        zone = m['zone']
        idx = m['index']
        asm_val = m['asm']
        py_val = m['python']

        # Show as hex for easier debugging
        print(f"     [{idx:2d}] {zone:4s}  ASM=0x{asm_val:02X} ({asm_val:3d})  "
              f"Python=0x{py_val:02X} ({py_val:3d})  Diff={asm_val - py_val:+4d}")

    if len(mismatches) > 20:
        print(f"     ... and {len(mismatches) - 20} more")

    # Pattern analysis
    print("\n   Pattern analysis:")

    # Check if errors are clustered
    if len(mismatches) > 1:
        gaps = [mismatches[i+1]['index'] - mismatches[i]['index']
                for i in range(len(mismatches) - 1)]
        avg_gap = sum(gaps) / len(gaps) if gaps else 0

        if avg_gap < 2:
            print("     → Errors are CLUSTERED (consecutive bytes wrong)")
            print("     → Suggests systematic encoding bug or buffer corruption")
        elif avg_gap > 10:
            print("     → Errors are SCATTERED (isolated byte errors)")
            print("     → Suggests intermittent bug or specific edge cases")
        else:
            print("     → Errors are SEMI-REGULAR pattern")
            print("     → Check for off-by-one errors or loop issues")

    # Check for bit-level patterns
    bit_diffs = [m['asm'] ^ m['python'] for m in mismatches[:10]]
    if all(d == bit_diffs[0] for d in bit_diffs):
        print(f"     → All errors have same XOR pattern: 0x{bit_diffs[0]:02X}")
        print(f"     → Suggests constant offset or mask issue")

    # Diagnostic guidance
    print("\n" + "=" * 70)
    print(" DIAGNOSTIC GUIDANCE")
    print("=" * 70)

    if data_errors > 0:
        print("\n→ Debug qr_encode.asm:")
        print("  - Check AlphaNumEncode function")
        print("  - Verify character pair packing (11-bit values)")
        print("  - Check byte assembly and bit shifting")
        print("  - Compare against Python AlphanumericEncoder step-by-step")

    if ecc_errors > 0 and data_errors == 0:
        print("\n→ Debug qr_ecc.asm:")
        print("  - Verify GF(256) log/antilog tables")
        print("  - Check generator polynomial loading")
        print("  - Verify polynomial long division algorithm")
        print("  - Compare against Python QRReedSolomon step-by-step")

    print("\n" + "=" * 70)

    # Fail the test if mismatches found
    assert len(mismatches) == 0, \
        f"Codeword validation failed: {len(mismatches)} mismatches found"


if __name__ == "__main__":
    # Allow running as standalone script
    test_codeword_buffer_validation()
