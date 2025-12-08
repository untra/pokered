"""
Verify whether the displayed QR code is from the precomputed fixture
or from the dynamically generated wQRMatrix.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def run_emulator_test(result_queue):
    """Run the emulator and read matrix data in a killable subprocess"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
            harness.tick(frames=60 * 10)

            results = {}

            # Read runtime wQRMatrix (first 32 bytes)
            wqr_matrix_addr = 0xC0A0
            results['runtime_bytes'] = list(harness.read_memory(wqr_matrix_addr, length=32))

            # Read wQRByteIndex
            results['byte_index'] = harness.read_memory(0xC127, length=1)[0]

            result_queue.put(results)
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_fixture_vs_runtime():
    """Compare runtime wQRMatrix against precomputed fixture"""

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
    print("FIXTURE vs RUNTIME MATRIX COMPARISON")
    print("="*70)

    # Precomputed fixture values from test_qr_matrix.asm
    # These are the first 32 bytes of the expected matrix
    fixture_bytes = [
        0xFE, 0xCC, 0xEB, 0xFC, 0x15, 0xDD, 0x50, 0x6E,
        0xBB, 0xBE, 0xBB, 0x74, 0xEE, 0xC5, 0xDB, 0xAA,
        0x22, 0x2E, 0xC1, 0x62, 0x2D, 0x07, 0xFA, 0xAA,
        0xAF, 0xE0, 0x1D, 0xDE, 0x00, 0x23, 0xB3, 0x2B,
    ]

    runtime_bytes = results['runtime_bytes']

    print(f"\nFirst 32 bytes comparison:")
    print(f"{'Offset':<8} {'Fixture':<10} {'Runtime':<10} {'Match':<8}")
    print("-" * 40)

    matches = 0
    for i in range(32):
        match_status = "✓" if fixture_bytes[i] == runtime_bytes[i] else "❌"
        if fixture_bytes[i] == runtime_bytes[i]:
            matches += 1
        print(f"${i:02X}      ${fixture_bytes[i]:02X}        ${runtime_bytes[i]:02X}        {match_status}")

    match_percentage = (matches / 32) * 100

    print("\n" + "="*70)
    print(f"Match Rate: {matches}/32 ({match_percentage:.1f}%)")
    print("="*70)

    if matches == 32:
        print("\n✓ FIXTURE USED: Display is using precomputed fixture!")
        print("  This explains why visual looks good despite wQRByteIndex=11")
        print("  The dynamic matrix generation is NOT working correctly")
    elif matches == 0:
        print("\n✓ RUNTIME GENERATED: Display is using dynamically generated matrix")
        print("  wQRByteIndex=11 measurement may be incorrect or timing issue")
    else:
        print(f"\n⚠️  PARTIAL MATCH: {matches}/32 bytes match fixture")
        print("  This is unexpected - investigating required")

    # Show wQRByteIndex
    print(f"\nwQRByteIndex = {results['byte_index']} (last byte placed)")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
