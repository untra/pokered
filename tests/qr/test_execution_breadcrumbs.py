"""
Check execution breadcrumbs to see if QR generation is actually running.

Uses multiprocessing with hard kill to prevent hanging on bad builds.
"""

import pytest
import multiprocessing
from pathlib import Path

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
TIMEOUT_SECONDS = 10


def run_emulator_test(result_queue):
    """Run the emulator and read breadcrumb markers in a killable subprocess"""
    try:
        from tests.qr.gb_harness import GameBoyTestHarness

        with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
            harness.tick(frames=60 * 10)

            results = {}

            # Breadcrumb markers
            marker_addrs = [0xC600, 0xC610, 0xC611, 0xC612, 0xC613, 0xC614]
            results['markers'] = {addr: harness.read_memory(addr, length=1)[0] for addr in marker_addrs}

            # Descriptor pointer
            results['desc_ptr_lo'] = harness.read_memory(0xC438, length=1)[0]
            results['desc_ptr_hi'] = harness.read_memory(0xC439, length=1)[0]

            # Module count and total codewords
            results['module_count'] = harness.read_memory(0xC43B, length=1)[0]
            results['total_lo'] = harness.read_memory(0xC43C, length=1)[0]
            results['total_hi'] = harness.read_memory(0xC43D, length=1)[0]

            result_queue.put(results)
    except Exception as e:
        result_queue.put({'error': str(e)})


def test_execution_breadcrumbs():
    """Check if major functions were called"""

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
    print("EXECUTION BREADCRUMBS")
    print("="*70)

    # Marker definitions
    marker_defs = {
        0xC600: ("Entry marker", 0xDD),
        0xC610: ("GenerateECC returned", 0xAA),
        0xC611: ("ECC passed", 0xEE),
        0xC612: ("Before GenerateQRMatrix", 0xDD),
        0xC613: ("After GenerateQRMatrix", 0xFF),
        0xC614: ("Matrix generation success", 0xCC),
    }

    print("\nBreadcrumb Markers:")
    all_correct = True
    for addr, (desc, expected) in marker_defs.items():
        value = results['markers'][addr]
        status = "✓" if value == expected else "❌"
        print(f"  ${addr:04X} {desc:30s}: ${value:02X} (expected ${expected:02X}) {status}")
        if value != expected:
            all_correct = False

    if all_correct:
        print("\n✓ All breadcrumbs present - QR generation ran to completion")
    else:
        print("\n❌ Some breadcrumbs missing - QR generation failed early")

    # Check descriptor pointer
    desc_ptr = (results['desc_ptr_hi'] << 8) | results['desc_ptr_lo']
    print(f"\nDescriptor pointer: ${desc_ptr:04X}")

    # Check module count read
    print(f"Module count read: {results['module_count']}")

    # Check total codewords read
    total = (results['total_hi'] << 8) | results['total_lo']
    print(f"Total codewords read: {total}")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
