"""
Detailed diagnostic for .fetch_next_byte to understand why it exits at byte 12.

This test will capture the exact state of registers and memory during the
comparison to find the second bug.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def load_symbols():
    """Load symbol table"""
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
    """Run the emulator and read debug data in a killable subprocess"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
            harness.tick(frames=60 * 10)

            results = {}

            # Key addresses
            total_addr = symbols.get('wQRTotalCodewords')
            byte_index_addr = symbols.get('wQRByteIndex')
            codewords_addr = symbols.get('wQRCodewords')

            if not all([total_addr, byte_index_addr, codewords_addr]):
                result_queue.put({'error': 'symbols_not_found'})
                return

            # Read current state
            results['total_codewords'] = harness.read_memory(total_addr, length=1)[0]
            results['byte_index'] = harness.read_memory(byte_index_addr, length=1)[0]

            # Read codewords buffer
            results['codewords'] = list(harness.read_memory(codewords_addr, length=70))

            result_queue.put(results)
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_fetch_next_byte_comparison_values():
    """Capture the exact values used in the .fetch_next_byte comparison"""

    # Check prerequisites
    try:
        from pyboy import PyBoy  # noqa: F401
    except ImportError:
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found")

    symbols = load_symbols()
    if symbols is None:
        pytest.skip("Symbol file not found")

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
        if results['error'] == 'symbols_not_found':
            pytest.skip("Required symbols not found")
        pytest.fail(f"Emulator error: {results['error']}")

    # Print results
    print("\n" + "="*70)
    print("FETCH_NEXT_BYTE COMPARISON DEBUG")
    print("="*70)

    total_codewords = results['total_codewords']
    byte_index = results['byte_index']
    codewords = results['codewords']

    print(f"\nFinal State:")
    print(f"  wQRByteIndex = {byte_index}")
    print(f"  wQRTotalCodewords = {total_codewords}")
    print(f"  Next byte would be index {byte_index + 1}")

    # The comparison in .fetch_next_byte is:
    # ld a, [wQRByteIndex]
    # inc a                    ; A = byte_index + 1
    # ld e, a                  ; E = byte_index + 1
    # ld a, [wQRTotalCodewords]  ; A = 70
    # cp e                     ; Compare: A < E?
    # jr c, .no_data_pop       ; Exit if A < E
    # jr z, .no_data_pop       ; Exit if A == E

    byte_index_plus_1 = byte_index + 1
    print(f"\nComparison Logic:")
    print(f"  E = byte_index + 1 = {byte_index_plus_1}")
    print(f"  A = wQRTotalCodewords = {total_codewords}")
    print(f"  cp e ; Compare {total_codewords} with {byte_index_plus_1}")
    print(f"  Result: {total_codewords} < {byte_index_plus_1}? {total_codewords < byte_index_plus_1}")
    print(f"  Result: {total_codewords} == {byte_index_plus_1}? {total_codewords == byte_index_plus_1}")
    print(f"  Should exit? {total_codewords <= byte_index_plus_1}")

    if total_codewords > byte_index_plus_1:
        print(f"\n❌ MYSTERY: Comparison should NOT cause exit!")
        print(f"   {total_codewords} > {byte_index_plus_1}, so there should be more data")
        print(f"   There must be a DIFFERENT reason for early termination")
        print(f"\nPossible causes:")
        print(f"  1. Alternative exit path (not through .fetch_next_byte)")
        print(f"  2. Corrupted comparison (wrong value loaded)")
        print(f"  3. Flag corruption before comparison")
        print(f"  4. Loop logic error (exits before calling .fetch_next_byte)")

    # Check the actual codewords at the stopping point
    print(f"\nCodewords Buffer Inspection:")
    for i in range(max(0, byte_index - 2), min(70, byte_index + 5)):
        value = codewords[i]
        marker = " <-- STOPPED HERE" if i == byte_index else ""
        marker += " <-- NEXT" if i == byte_index + 1 else ""
        print(f"  wQRCodewords[{i:2d}] = ${value:02X} ({value:3d}){marker}")

    # Check if there are any zeros that might indicate uninitialized data
    zero_count = sum(1 for v in codewords if v == 0)

    print(f"\nData Quality:")
    print(f"  Zero bytes in wQRCodewords: {zero_count}/70")
    if zero_count > 50:
        print(f"  ⚠️  Most bytes are zero - data might not be initialized!")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
