"""
Check execution breadcrumbs to see if QR generation is actually running.
"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness


ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


@pytest.fixture
def harness():
    """PyBoy emulator harness"""
    try:
        from pyboy import PyBoy
    except ImportError:
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found")

    with GameBoyTestHarness(ROM_PATH, headless=True) as h:
        yield h


def test_execution_breadcrumbs(harness):
    """Check if major functions were called"""

    # Run to completion
    harness.tick(frames=60 * 10)

    print("\n" + "="*70)
    print("EXECUTION BREADCRUMBS")
    print("="*70)

    # These markers are set by qr_startup_test.asm
    markers = {
        0xC600: ("Entry marker", 0xDD),
        0xC610: ("GenerateECC returned", 0xAA),
        0xC611: ("ECC passed", 0xEE),
        0xC612: ("Before GenerateQRMatrix", 0xDD),
        0xC613: ("After GenerateQRMatrix", 0xFF),
        0xC614: ("Matrix generation success", 0xCC),
    }

    print("\nBreadcrumb Markers:")
    all_correct = True
    for addr, (desc, expected) in markers.items():
        value = harness.read_memory(addr, length=1)[0]
        status = "✓" if value == expected else "❌"
        print(f"  ${addr:04X} {desc:30s}: ${value:02X} (expected ${expected:02X}) {status}")
        if value != expected:
            all_correct = False

    if all_correct:
        print("\n✓ All breadcrumbs present - QR generation ran to completion")
    else:
        print("\n❌ Some breadcrumbs missing - QR generation failed early")

    # Check descriptor pointer
    desc_ptr_lo = harness.read_memory(0xC438, length=1)[0]
    desc_ptr_hi = harness.read_memory(0xC439, length=1)[0]
    desc_ptr = (desc_ptr_hi << 8) | desc_ptr_lo
    print(f"\nDescriptor pointer: ${desc_ptr:04X}")

    # Check module count read
    module_count = harness.read_memory(0xC43B, length=1)[0]
    print(f"Module count read: {module_count}")

    # Check total codewords read
    total_lo = harness.read_memory(0xC43C, length=1)[0]
    total_hi = harness.read_memory(0xC43D, length=1)[0]
    total = (total_hi << 8) | total_lo
    print(f"Total codewords read: {total}")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
