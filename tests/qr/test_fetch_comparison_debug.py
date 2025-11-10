"""
Capture the exact comparison values inside .fetch_next_byte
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


def test_fetch_comparison(harness):
    """Check the actual values being compared in .fetch_next_byte"""

    # Run to completion
    harness.tick(frames=60 * 10)

    print("\n" + "="*70)
    print("FETCH_NEXT_BYTE COMPARISON DEBUG")
    print("="*70)

    # Read debug values captured by Debug_CaptureFetchByteComparison
    # NOTE: $C7D0 = total (a), $C7D1 = index (e)
    total_codewords_captured = harness.read_memory(0xC7D0, length=1)[0]
    byte_index_captured = harness.read_memory(0xC7D1, length=1)[0]
    difference = harness.read_memory(0xC7D2, length=1)[0]
    carry_flag = harness.read_memory(0xC7D3, length=1)[0]
    zero_flag = harness.read_memory(0xC7D4, length=1)[0]
    call_count = harness.read_memory(0xC7D5, length=1)[0]

    print(f"\n.fetch_next_byte was called {call_count} times")
    print(f"\nLast comparison values:")
    print(f"  wQRByteIndex (after inc) = {byte_index_captured}")
    print(f"  wQRTotalCodewords = {total_codewords_captured}")
    print(f"  Difference (total - index) = {difference}")
    print(f"  Carry flag = {carry_flag} ({'SET' if carry_flag else 'CLEAR'})")
    print(f"  Zero flag = {zero_flag} ({'SET' if zero_flag else 'CLEAR'})")

    # Check actual wQRByteIndex and wQRTotalCodewords from memory
    byte_index_actual = harness.read_memory(0xC127, length=1)[0]
    total_actual = harness.read_memory(0xC086, length=1)[0]

    print(f"\nActual memory values:")
    print(f"  wQRByteIndex = {byte_index_actual}")
    print(f"  wQRTotalCodewords = {total_actual}")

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
