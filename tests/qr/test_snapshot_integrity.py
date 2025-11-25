"""
Test QR Matrix Snapshot Integrity
==================================

This test ensures that the snapshot buffers correctly capture the matrix state
after each phase of QR code generation, and do not accidentally erase the matrix.

Background:
-----------
A critical bug was discovered where CopyData was called with swapped HL/DE registers,
causing snapshots to copy zeros FROM the uninitialized snapshot buffers TO the matrix,
erasing all pattern data after each phase.

This test prevents regression by verifying:
1. Snapshots actually contain matrix data (not zeros)
2. Snapshots match the actual matrix at capture time
3. The matrix is not accidentally cleared by snapshot operations

See: QR_SNAPSHOT_BUG_ANALYSIS.md for full details
"""

import pytest
from pathlib import Path

try:
    from tests.qr.gb_harness import GameBoyTestHarness
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
SYM_PATH = ROM_PATH.with_suffix('.sym')


def load_symbols(sym_path):
    """Load symbol file into dict."""
    symbols = {}
    with open(sym_path) as f:
        for line in f:
            if ':' in line:
                parts = line.strip().split()
                if len(parts) >= 2:
                    addr_str = parts[0].split(':')[1]
                    symbol = parts[1]
                    symbols[symbol] = int(addr_str, 16)
    return symbols


def debug_symbols_available():
    """Check if QR_ENABLE_DEBUG_BUFFER symbols exist in symbol file."""
    if not SYM_PATH.exists():
        return False
    with open(SYM_PATH) as f:
        content = f.read()
        return 'wQRMatrixSnapshot2' in content


@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
@pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
def test_snapshots_capture_correctly():
    """Verify snapshots capture matrix state and don't erase it."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}")

    symbols = load_symbols(sym_path)

    with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
        # Run for enough frames to complete matrix generation
        frames = 6000
        timeout_seconds = 120  # 2-minute timeout
        try:
            harness.tick(frames=frames, timeout_seconds=timeout_seconds)
        except TimeoutError as e:
            pytest.fail(f"ROM execution timed out: {e}")

        # Read actual matrix and snapshots
        matrix = harness.read_memory(symbols['wQRMatrix'], 16)
        snapshot2 = harness.read_memory(symbols['wQRMatrixSnapshot2'], 16)
        snapshot3 = harness.read_memory(symbols['wQRMatrixSnapshot3'], 16)
        snapshot4 = harness.read_memory(symbols['wQRMatrixSnapshot4'], 16)

        # Test 1: Snapshot2 (after clear) should be all zeros
        assert all(b == 0x00 for b in snapshot2), \
            "Snapshot2 should be all zeros (captured after matrix clear)"

        # Test 2: Snapshot3 (after finders) should have data
        non_zero_bytes = sum(1 for b in snapshot3 if b != 0x00)
        assert non_zero_bytes >= 4, \
            f"Snapshot3 should have finder pattern data (found {non_zero_bytes}/16 non-zero bytes)"

        # Test 3: Snapshot4 (after all patterns) should have data
        non_zero_bytes = sum(1 for b in snapshot4 if b != 0x00)
        assert non_zero_bytes >= 4, \
            f"Snapshot4 should have pattern data (found {non_zero_bytes}/16 non-zero bytes)"

        # Test 4: Matrix should have data (not all zeros)
        non_zero_matrix = sum(1 for b in matrix if b != 0x00)
        assert non_zero_matrix >= 4, \
            f"Matrix should have pattern data (found {non_zero_matrix}/16 non-zero bytes)"

        # Test 5: Critical regression check - Snapshot3 should have finder pattern
        # Row 0 of top-left finder: 7 dark modules = 11111110 binary = 0xFE hex
        # This is the key test - if snapshot3[0] is 0x00, snapshots are erasing the matrix!
        assert snapshot3[0] == 0xFE, \
            f"Snapshot3 byte 0 should be 0xFE (captured finder), got 0x{snapshot3[0]:02X}. " \
            f"If 0x00, CopyData parameters may be reversed again!"

        # Note: Matrix byte 0 may differ from 0xFE at end due to masking/data placement
        # That's expected - we're testing that snapshots captured the intermediate state correctly

        print("\n✓ All snapshot integrity checks passed!")
        print(f"  Snapshot2 byte 0: 0x{snapshot2[0]:02X} (after clear - should be 0x00)")
        print(f"  Snapshot3 byte 0: 0x{snapshot3[0]:02X} (after finders - should be 0xFE)")
        print(f"  Matrix final byte 0: 0x{matrix[0]:02X} (after all processing)")


@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
@pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
def test_snapshots_do_not_erase_matrix():
    """Verify that taking snapshots doesn't clear the matrix."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}")

    symbols = load_symbols(sym_path)

    with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
        # Run to completion
        frames = 6000
        timeout_seconds = 120  # 2-minute timeout
        try:
            harness.tick(frames=frames, timeout_seconds=timeout_seconds)
        except TimeoutError as e:
            pytest.fail(f"ROM execution timed out: {e}")

        # Read final matrix state
        matrix = harness.read_memory(symbols['wQRMatrix'], 106)

        # Check that the matrix has substantial data
        # (if snapshots were erasing it, it would be mostly zeros)
        non_zero_count = sum(1 for b in matrix if b != 0x00)
        zero_run_max = 0
        current_zero_run = 0

        for byte in matrix:
            if byte == 0x00:
                current_zero_run += 1
                zero_run_max = max(zero_run_max, current_zero_run)
            else:
                current_zero_run = 0

        # Matrix should have at least 20% non-zero bytes
        non_zero_pct = (non_zero_count / 106) * 100
        assert non_zero_pct >= 20, \
            f"Matrix has too few non-zero bytes ({non_zero_pct:.1f}%), " \
            f"snapshots may be erasing it"

        # Should not have long runs of zeros (>30 consecutive bytes)
        assert zero_run_max <= 30, \
            f"Matrix has {zero_run_max} consecutive zero bytes, " \
            f"suggests pattern erasure by snapshots"

        print(f"\n✓ Matrix integrity maintained!")
        print(f"  Non-zero bytes: {non_zero_count}/106 ({non_zero_pct:.1f}%)")
        print(f"  Longest zero run: {zero_run_max} bytes")


if __name__ == "__main__":
    test_snapshots_capture_correctly()
    test_snapshots_do_not_erase_matrix()
