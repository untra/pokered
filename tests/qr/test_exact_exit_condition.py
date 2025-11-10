"""
Determine the EXACT reason for exit at byte 11.

Since all values appear correct but it still stops at byte 11, we need to find
the actual exit path taken.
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


def test_exact_exit_condition(harness):
    """Check all possible exit markers"""

    harness.tick(frames=60 * 10)

    print("\n" + "="*70)
    print("EXACT EXIT CONDITION ANALYSIS")
    print("="*70)

    # Check all values that affect the comparison
    total_codewords_addr = 0xC086
    byte_index_addr = 0xC127
    pair_count_addr = 0xC124
    module_count_addr = 0xC125
    data_temp_col_addr = 0xC12E

    total_codewords = harness.read_memory(total_codewords_addr, length=1)[0]
    byte_index = harness.read_memory(byte_index_addr, length=1)[0]
    pair_count = harness.read_memory(pair_count_addr, length=1)[0]
    module_count = harness.read_memory(module_count_addr, length=1)[0]
    data_temp_col = harness.read_memory(data_temp_col_addr, length=1)[0]

    print(f"\nKey Variables:")
    print(f"  wQRTotalCodewords = {total_codewords} (should be 70)")
    print(f"  wQRByteIndex = {byte_index} (last byte placed)")
    print(f"  wQRPairCount (cache) = {pair_count} (should be 29)")
    print(f"  wQRModuleCount = {module_count} (should be 29)")
    print(f"  wQRDataTempCol = {data_temp_col} (last column processed)")

    # Read debug markers if available
    d0ff = harness.read_memory(0xD0FF, length=1)[0]
    d100 = harness.read_memory(0xD100, length=1)[0]  # wQRCharCount before PlaceDataModules
    d101 = harness.read_memory(0xD101, length=1)[0]  # wQRCharCount after PlaceDataModules
    d102 = harness.read_memory(0xD102, length=1)[0]  # wQRByteIndex after PlaceDataModules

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
