"""
Test descriptor field reads: Verify GetTotalDataBytes, GetTotalECCBytes, GetTotalCodewords

This test checks if the descriptor accessor functions are reading the correct values.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

# Test ROM path
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def load_symbols():
    """Load symbol table from .sym file"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        return None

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


def run_emulator_test(result_queue, symbols):
    """Run the emulator and read descriptor fields in a killable subprocess"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
            # Run for a bit to let initialization complete
            harness.tick(frames=60 * 2)

            results = {}

            # Read wQRECCDataBytes
            if 'wQRECCDataBytes' in symbols:
                addr = symbols['wQRECCDataBytes']
                results['data_bytes'] = harness.read_memory(addr, length=1)[0]

            # Read wQRECCTotalBytes
            if 'wQRECCTotalBytes' in symbols:
                addr = symbols['wQRECCTotalBytes']
                results['ecc_bytes'] = harness.read_memory(addr, length=1)[0]

            # Read wQRTotalCodewords
            if 'wQRTotalCodewords' in symbols:
                addr = symbols['wQRTotalCodewords']
                results['total_codewords'] = harness.read_memory(addr, length=1)[0]

            # Read codewords buffer bytes for inspection
            if 'wQRCodewords' in symbols:
                codewords_addr = symbols['wQRCodewords']
                results['byte_55'] = harness.read_memory(codewords_addr + 55, length=1)[0]
                results['byte_69'] = harness.read_memory(codewords_addr + 69, length=1)[0]
                results['byte_70'] = harness.read_memory(codewords_addr + 70, length=1)[0]

            result_queue.put(results)
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_descriptor_field_reads():
    """Test GetTotalDataBytes, GetTotalECCBytes, GetTotalCodewords"""

    # Check prerequisites
    try:
        from pyboy import PyBoy
    except ImportError:
        pytest.skip("PyBoy not installed. Install with: pip install pyboy")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}. Run 'make test-rom-v3'")

    symbols = load_symbols()
    if symbols is None:
        pytest.skip(f"Symbol file not found. Run 'make test-rom-v3'")

    # Run emulator in separate process with timeout
    result_queue = multiprocessing.Queue()
    process = multiprocessing.Process(
        target=run_emulator_test,
        args=(result_queue, symbols)
    )

    process.start()
    process.join(timeout=TIMEOUT_SECONDS)

    if process.is_alive():
        process.terminate()
        process.join(timeout=5)
        if process.is_alive():
            process.kill()
            process.join(timeout=5)
        pytest.fail(f"Test timed out after {TIMEOUT_SECONDS} seconds (emulator hung)")

    if result_queue.empty():
        pytest.fail("Emulator process died without returning results")

    results = result_queue.get()

    if 'error' in results:
        pytest.fail(f"Emulator error: {results['error']}")

    # Print results
    print("\n" + "="*60)
    print("DESCRIPTOR FIELD READ TEST")
    print("="*60)

    # Check wQRECCDataBytes
    if 'data_bytes' in results:
        data_bytes = results['data_bytes']
        print(f"\nwQRECCDataBytes = {data_bytes} (expected 55)")
        if data_bytes != 55:
            print(f"❌ CRITICAL: wQRECCDataBytes is wrong!")
            print(f"   This means GetTotalDataBytes returned {data_bytes} instead of 55")
    else:
        print("⚠️  wQRECCDataBytes symbol not found")

    # Check wQRECCTotalBytes
    if 'ecc_bytes' in results:
        ecc_bytes = results['ecc_bytes']
        print(f"wQRECCTotalBytes = {ecc_bytes} (expected 15)")
        if ecc_bytes != 15:
            print(f"❌ CRITICAL: wQRECCTotalBytes is wrong!")
            print(f"   This means GetTotalECCBytes returned {ecc_bytes} instead of 15")
    else:
        print("⚠️  wQRECCTotalBytes symbol not found")

    # Check wQRTotalCodewords
    if 'total_codewords' in results:
        total_codewords = results['total_codewords']
        print(f"wQRTotalCodewords = {total_codewords} (expected 70)")
        if total_codewords != 70:
            print(f"❌ CRITICAL: wQRTotalCodewords is wrong!")
            print(f"   This means either:")
            print(f"   1. GetTotalCodewords returned {total_codewords} instead of 70")
            print(f"   2. OR it was overwritten after being set to 70")
    else:
        print("⚠️  wQRTotalCodewords symbol not found")

    # Calculate what the total should be
    if 'data_bytes' in results and 'ecc_bytes' in results:
        data_bytes = results['data_bytes']
        ecc_bytes = results['ecc_bytes']
        calculated_total = data_bytes + ecc_bytes

        print(f"\nCalculated total: {data_bytes} + {ecc_bytes} = {calculated_total}")

        if calculated_total != 70:
            print(f"❌ MISMATCH: Descriptor fields sum to {calculated_total}, not 70!")
            print(f"   This indicates GetTotalDataBytes or GetTotalECCBytes is reading wrong offset!")

    # Check codewords buffer inspection
    if all(k in results for k in ['byte_55', 'byte_69', 'byte_70']):
        print(f"\nCodewords buffer inspection:")
        print(f"  wQRCodewords[55] (first ECC byte) = ${results['byte_55']:02X}")
        print(f"  wQRCodewords[69] (last ECC byte) = ${results['byte_69']:02X}")
        print(f"  wQRCodewords[70] (SHOULD BE wQRTotalCodewords) = ${results['byte_70']:02X}")

        if 'total_codewords' in results:
            total_value = results['total_codewords']
            byte_70 = results['byte_70']

            if byte_70 == total_value:
                print(f"  ✓ wQRCodewords[70] matches wQRTotalCodewords ({total_value})")
            else:
                print(f"  ❌ wQRCodewords[70] = {byte_70}, but wQRTotalCodewords = {total_value}")
                print(f"     Memory layout issue!")

    print("="*60)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
