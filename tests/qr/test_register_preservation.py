"""
Test Phase 6 diagnostics: Verify descriptor field reads and data placement markers

This test checks:
1. GetTotalCodewords returns 70
2. wQRTotalCodewords is set to 70 at runtime
3. Diagnostic markers during data placement
4. Register E values throughout the zigzag
"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness


# Test ROM path
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


@pytest.fixture
def symbols():
    """Load symbol table from .sym file"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}. Run 'make test-rom-v3'")

    symbols = {}
    with open(sym_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(';'):
                continue
            parts = line.split()
            if len(parts) >= 2:
                addr_bank = parts[0].split(':')
                if len(addr_bank) == 2:
                    addr = int(addr_bank[1], 16)
                    name = parts[1]
                    symbols[name] = addr
    return symbols


@pytest.fixture
def harness(symbols):
    """PyBoy emulator harness"""
    try:
        from pyboy import PyBoy
    except ImportError:
        pytest.skip("PyBoy not installed. Install with: pip install pyboy")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}. Run 'make test-rom-v3'")

    with GameBoyTestHarness(ROM_PATH, headless=True) as h:
        yield h


def test_diagnostic_markers(harness, symbols):
    """Read diagnostic markers to trace execution during data placement"""

    # Run for 10 seconds (should be enough time for Phase 6 to complete)
    harness.tick(frames=60 * 10)

    print("\n" + "="*60)
    print("PHASE 6 DIAGNOSTIC MARKERS")
    print("="*60)

    # Check wQRTotalCodewords (should be 70)
    if 'wQRTotalCodewords' in symbols:
        addr = symbols['wQRTotalCodewords']
        total_codewords = harness.read_memory(addr, length=1)[0]
        print(f"\nwQRTotalCodewords = {total_codewords} (expected 70)")
        if total_codewords != 70:
            print(f"❌ CRITICAL: wQRTotalCodewords is wrong! This will cause early termination.")
    else:
        print("⚠️  wQRTotalCodewords symbol not found")

    # Check wQRByteIndex (should be 69 if all 70 bytes were placed)
    if 'wQRByteIndex' in symbols:
        addr = symbols['wQRByteIndex']
        byte_index = harness.read_memory(addr, length=1)[0]
        print(f"wQRByteIndex = {byte_index} (expected 69)")
        if byte_index != 69:
            print(f"❌ Data placement stopped early at byte {byte_index}")
    else:
        print("⚠️  wQRByteIndex symbol not found")

    # Check wQRModuleCount (should be 29)
    if 'wQRModuleCount' in symbols:
        addr = symbols['wQRModuleCount']
        module_count = harness.read_memory(addr, length=1)[0]
        print(f"wQRModuleCount = {module_count} (expected 29)")
    else:
        print("⚠️  wQRModuleCount symbol not found")

    # Read diagnostic markers from memory
    print("\nDiagnostic Memory Markers:")

    # From qr_matrix_data.asm:91 - cached E after initial setup
    e_cached = harness.read_memory(0xC7F2, length=1)[0]
    print(f"  $C7F2 (E cached at strip start): {e_cached} (expected 29)")

    # From qr_matrix_data.asm:197-200 - D/E comparison values at last iteration
    d_value = harness.read_memory(0xC7F0, length=1)[0]
    e_value = harness.read_memory(0xC7F1, length=1)[0]
    print(f"  $C7F0 (D iteration index): {d_value}")
    print(f"  $C7F1 (E cached module_count): {e_value} (expected 29)")

    # From qr_matrix_data.asm:273-278 - termination markers
    marker_byte = harness.read_memory(0xC7F5, length=1)[0]
    byte_index_plus_1 = harness.read_memory(0xC7F6, length=1)[0]
    total_at_termination = harness.read_memory(0xC7F7, length=1)[0]
    print(f"  $C7F5 (Termination marker): ${marker_byte:02X} ($FF if ran out of data)")
    print(f"  $C7F6 (byte_index+1 at exit): {byte_index_plus_1}")
    print(f"  $C7F7 (wQRTotalCodewords at exit): {total_at_termination}")

    print("\nAnalysis:")

    # Check if E was corrupted
    if e_value != 29:
        print(f"❌ REGISTER E CORRUPTION DETECTED!")
        print(f"   E should be 29 (module_count) but was {e_value}")
        print(f"   This causes the loop to terminate after {e_value} rows instead of 29!")

    # Check if we ran out of data
    if marker_byte == 0xFF:
        print(f"❌ DATA EXHAUSTION DETECTED!")
        print(f"   Loop exited because byte_index+1 ({byte_index_plus_1}) >= wQRTotalCodewords ({total_at_termination})")

        # Check if wQRTotalCodewords is wrong
        if total_at_termination != 70:
            print(f"   ROOT CAUSE: wQRTotalCodewords = {total_at_termination}, should be 70!")
        else:
            print(f"   wQRTotalCodewords is correct (70), so data ran out naturally or was consumed by wrong modules")

    # If neither E corruption nor data exhaustion, something else is wrong
    if e_value == 29 and marker_byte != 0xFF:
        print(f"❓ Loop exited for unknown reason (not E corruption, not data exhaustion)")

    print("="*60)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
