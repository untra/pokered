"""
Capture the exact comparison values inside .fetch_next_byte

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def run_emulator_test(result_queue):
    """Run the emulator and read fetch comparison data in a killable subprocess"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
            harness.tick(frames=60 * 10)

            results = {}

            # Debug values captured by Debug_CaptureFetchByteComparison
            results['total_codewords_captured'] = harness.read_memory(0xC7D0, length=1)[0]
            results['byte_index_captured'] = harness.read_memory(0xC7D1, length=1)[0]
            results['difference'] = harness.read_memory(0xC7D2, length=1)[0]
            results['carry_flag'] = harness.read_memory(0xC7D3, length=1)[0]
            results['zero_flag'] = harness.read_memory(0xC7D4, length=1)[0]
            results['call_count'] = harness.read_memory(0xC7D5, length=1)[0]

            # Actual memory values
            results['byte_index_actual'] = harness.read_memory(0xC127, length=1)[0]
            results['total_actual'] = harness.read_memory(0xC086, length=1)[0]

            result_queue.put(results)
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_fetch_comparison():
    """Check the actual values being compared in .fetch_next_byte"""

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
    print("FETCH_NEXT_BYTE COMPARISON DEBUG")
    print("="*70)

    total_codewords_captured = results['total_codewords_captured']
    byte_index_captured = results['byte_index_captured']
    difference = results['difference']
    carry_flag = results['carry_flag']
    zero_flag = results['zero_flag']
    call_count = results['call_count']

    print(f"\n.fetch_next_byte was called {call_count} times")
    print(f"\nLast comparison values:")
    print(f"  wQRByteIndex (after inc) = {byte_index_captured}")
    print(f"  wQRTotalCodewords = {total_codewords_captured}")
    print(f"  Difference (total - index) = {difference}")
    print(f"  Carry flag = {carry_flag} ({'SET' if carry_flag else 'CLEAR'})")
    print(f"  Zero flag = {zero_flag} ({'SET' if zero_flag else 'CLEAR'})")

    # Actual memory values
    print(f"\nActual memory values:")
    print(f"  wQRByteIndex = {results['byte_index_actual']}")
    print(f"  wQRTotalCodewords = {results['total_actual']}")

    print(f"\nComparison Analysis:")
    if total_codewords_captured == 70 and byte_index_captured == 12:
        print(f"  ✓ Values are as expected (70 vs 12)")
        print(f"  ✓ Carry should be CLEAR (70 >= 12)")
        print(f"  ✓ Zero should be CLEAR (70 != 12)")
        if carry_flag == 0 and zero_flag == 0:
            print(f"  ✓ Flags are correct - should NOT exit!")
            print(f"  ❌ MYSTERY: Why did it stop then?")
        else:
            print(f"  ❌ FLAGS ARE WRONG!")
            print(f"     Expected: carry=0, zero=0")
            print(f"     Got: carry={carry_flag}, zero={zero_flag}")
    elif total_codewords_captured == 0 and byte_index_captured == 0:
        print(f"  ⚠️  Debug capture didn't execute (both zero)")
        print(f"     Either QR_ENABLE_DEBUG_BUFFER not set or function not called")
    else:
        print(f"  ⚠️  Unexpected values:")
        print(f"     total={total_codewords_captured}, index={byte_index_captured}")
        if total_codewords_captured <= byte_index_captured:
            print(f"  ❌ FOUND IT: total <= index causes exit!")
            print(f"     Carry: {carry_flag}, Zero: {zero_flag}")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
