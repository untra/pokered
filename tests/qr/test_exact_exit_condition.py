"""
Determine the EXACT reason for exit at byte 11.

Since all values appear correct but it still stops at byte 11, we need to find
the actual exit path taken.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def run_emulator_test(result_queue):
    """Run the emulator and read exit condition data in a killable subprocess"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
            harness.tick(frames=60 * 10)

            results = {}

            # Key variable addresses
            results['total_codewords'] = harness.read_memory(0xC086, length=1)[0]
            results['byte_index'] = harness.read_memory(0xC127, length=1)[0]
            results['pair_count'] = harness.read_memory(0xC124, length=1)[0]
            results['module_count'] = harness.read_memory(0xC125, length=1)[0]
            results['data_temp_col'] = harness.read_memory(0xC12E, length=1)[0]

            # Debug markers
            results['d0ff'] = harness.read_memory(0xD0FF, length=1)[0]
            results['d100'] = harness.read_memory(0xD100, length=1)[0]
            results['d101'] = harness.read_memory(0xD101, length=1)[0]
            results['d102'] = harness.read_memory(0xD102, length=1)[0]

            result_queue.put(results)
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_exact_exit_condition():
    """Check all possible exit markers"""

    # Check prerequisites
    try:
        from pyboy import PyBoy  # noqa: F401
    except ImportError:
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found")

    # Run emulator in separate process with timeout
    result_queue = multiprocessing.Queue()
    process = multiprocessing.Process(
        target=run_emulator_test,
        args=(result_queue,)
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
    print("\n" + "="*70)
    print("EXACT EXIT CONDITION ANALYSIS")
    print("="*70)

    total_codewords = results['total_codewords']
    byte_index = results['byte_index']
    pair_count = results['pair_count']
    module_count = results['module_count']
    data_temp_col = results['data_temp_col']

    print(f"\nKey Variables:")
    print(f"  wQRTotalCodewords = {total_codewords} (should be 70)")
    print(f"  wQRByteIndex = {byte_index} (last byte placed)")
    print(f"  wQRPairCount (cache) = {pair_count} (should be 29)")
    print(f"  wQRModuleCount = {module_count} (should be 29)")
    print(f"  wQRDataTempCol = {data_temp_col} (last column processed)")

    # Read debug markers
    d0ff = results['d0ff']
    d100 = results['d100']
    d101 = results['d101']
    d102 = results['d102']

    print(f"\nDebug Markers:")
    print(f"  $D0FF (wQRTotalCodewords after set): {d0ff}")
    print(f"  $D100 (wQRCharCount before): {d100}")
    print(f"  $D101 (wQRCharCount after): {d101}")
    print(f"  $D102 (wQRByteIndex after): {d102}")

    if d102 != 0:
        print(f"\n✓ PlaceDataModules completed and returned")
        print(f"  Final wQRByteIndex captured: {d102}")
    else:
        print(f"\n⚠️  PlaceDataModules may not have completed")

    # Calculate what SHOULD happen
    print(f"\nExpected Behavior:")
    print(f"  When wQRByteIndex = 11:")
    print(f"    .fetch_next_byte increments to 12")
    print(f"    Comparison: {total_codewords} vs 12")
    print(f"    Should exit? {total_codewords} <= 12 = {total_codewords <= 12}")

    if total_codewords > 12:
        print(f"\n❌ MYSTERY: Comparison should NOT cause exit!")
        print(f"   There must be an alternative exit path or logic error")

    # Check the column underflow scenario
    print(f"\nColumn Progression Analysis:")
    print(f"  Starting column: 28")
    print(f"  After each strip, column -= 2")
    print(f"  Current column: {data_temp_col}")

    # Estimate how many strips were processed
    strips_processed = (28 - data_temp_col) // 2
    print(f"  Estimated strips processed: {strips_processed}")

    # With 29 rows per strip and 2 bits per row (right+left), that's ~58 bits per strip
    # But reserved modules reduce this
    expected_bits_per_strip = 29 * 2  # Maximum if no reserved modules
    expected_bytes_per_strip = expected_bits_per_strip / 8

    print(f"  Expected bits per strip: ~{expected_bits_per_strip} (if no reserved)")
    print(f"  Expected bytes per strip: ~{expected_bytes_per_strip:.1f}")
    print(f"  Bytes placed: {byte_index + 1}")
    print(f"  Strips needed for {byte_index + 1} bytes: {(byte_index + 1) / expected_bytes_per_strip:.1f}")

    # If column exhausted prematurely, bit 7 would be set
    if data_temp_col & 0x80:
        print(f"\n❌ Column UNDERFLOW detected! (bit 7 set)")
        print(f"   Column went negative, triggering .done exit")
    else:
        print(f"\n✓ Column is valid (no underflow)")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
