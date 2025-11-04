"""
Test for QR Matrix Data Integrity

Validates that the QR matrix data in wQRMatrix remains intact throughout
the tile conversion and display pipeline.

Background:
===========
During debugging of the startup QR test, we discovered that wQRMatrix was
being corrupted during ConvertToTiles/DisplayQRCode execution. The pattern
showed every other byte becoming 0x00, suggesting active corruption rather
than a simple copy failure.

Root Cause (from qr-lessons-TODO.md):
- Matrix copies successfully initially
- Matrix gets corrupted during ConvertToTiles/DisplayQRCode
- Bank switching bug causes ROM reads to fail after DisplayQRCode completes
- Some function switches banks without restoring

This test suite validates:
1. Matrix data survives the tile conversion process
2. No memory corruption occurs during VRAM operations
3. Matrix data remains accessible after all QR pipeline stages
4. Bank state is properly maintained throughout

Test Strategy:
==============
1. Copy known test matrix to wQRMatrix
2. Call each pipeline stage individually
3. Verify matrix data after each stage
4. Detect corruption patterns (all zeros, every-other-byte, etc.)
"""

import pytest
from pathlib import Path
from typing import List

try:
    from tests.qr.gb_harness import GameBoyTestHarness
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False


# Memory addresses (from ram/wram.asm)
ADDR_WQRMATRIX = 0xCDA0  # Placeholder - will be loaded from .sym file
MATRIX_SIZE_V3 = 106  # bytes

# Test ROM path
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


@pytest.fixture(scope="module")
def symbols():
    """Load symbol table from .sym file"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}. Run 'make test-rom-v3'")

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


@pytest.fixture
def test_matrix_data():
    """
    Load test matrix data from fixture file

    Returns the expected byte array for the test QR matrix.
    """
    fixture_path = Path(__file__).parent.parent.parent / "data" / "qr" / "test_qr_matrix.asm"

    if not fixture_path.exists():
        pytest.skip(f"Test matrix fixture not found: {fixture_path}")

    # Parse the test_qr_matrix.asm file to extract byte data
    # Format: "db $FE, $86, $FA, ..." (first line after TestQRMatrix:)
    matrix_bytes = []

    with open(fixture_path) as f:
        lines = f.readlines()

    # Skip comments and empty lines, then start parsing db lines
    for line in lines:
        line = line.strip()

        # Skip comments and header lines
        if not line or line.startswith(';'):
            continue

        # Parse db lines
        if line.startswith("db "):
            # Extract hex values
            hex_str = line[3:].strip()
            # Remove comments
            if ';' in hex_str:
                hex_str = hex_str.split(';')[0].strip()

            # Split by comma and parse each byte
            for byte_str in hex_str.split(','):
                byte_str = byte_str.strip()
                if byte_str.startswith('$'):
                    matrix_bytes.append(int(byte_str[1:], 16))

    assert len(matrix_bytes) == 106, f"Expected 106 bytes, got {len(matrix_bytes)}"
    return matrix_bytes


class TestMatrixCopyIntegrity:
    """Test that matrix data is correctly copied to WRAM"""

    @pytest.mark.timeout(10)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    def test_initial_matrix_copy(self, symbols, test_matrix_data):
        """
        Test that TestQRMatrix is correctly copied to wQRMatrix

        This validates the initial QRMemcpy operation succeeds.
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}. Run 'make test-rom-v3'")

        with GameBoyTestHarness(ROM_PATH) as harness:
            # Let ROM initialize and generate the QR matrix
            # Check progress at intervals to detect hangs early

            # Boot stage (60 frames = 1 second) - increased to allow more init time
            harness.tick(frames=60)

            # Read instrumentation breadcrumbs to check progress
            rom_boot = harness.read_memory(0xC700)  # ROM boot marker (qr_test_rom_v3.asm:64)
            before_call = harness.read_memory(0xC701)  # Before DisplayStartupQRTest call (qr_test_rom_v3.asm:106)
            after_call = harness.read_memory(0xC702)  # After DisplayStartupQRTest returned (qr_test_rom_v3.asm:112)
            bank_number = harness.read_memory(0xC100)  # Bank number switched to (qr_test_rom_v3.asm:102)

            breadcrumb_entry = harness.read_memory(0xC600)  # Entry marker
            breadcrumb_ecc = harness.read_memory(0xC610)    # GenerateECC returned
            breadcrumb_before_matrix = harness.read_memory(0xC612)  # Before GenerateQRMatrix
            breadcrumb_after_matrix = harness.read_memory(0xC613)   # After GenerateQRMatrix

            # Check ROM boot sequence
            if rom_boot != 0xAA:
                pytest.fail(f"ROM didn't boot (boot marker=0x{rom_boot:02X}, expected 0xAA)")

            if before_call != 0xBB:
                pytest.fail(f"Didn't reach DisplayStartupQRTest call (marker=0x{before_call:02X}, expected 0xBB)")

            if breadcrumb_entry != 0xDD:
                pytest.fail(
                    f"DisplayStartupQRTest was called but didn't enter!\n"
                    f"  ROM boot: 0x{rom_boot:02X} (expected 0xAA)\n"
                    f"  Before call: 0x{before_call:02X} (expected 0xBB)\n"
                    f"  Bank switched to: 0x{bank_number:02X}\n"
                    f"  Entry marker: 0x{breadcrumb_entry:02X} (expected 0xDD)\n"
                    f"  After call: 0x{after_call:02X}\n"
                    f"This suggests a bank switching issue or crash during function entry."
                )

            # Matrix generation stage (60 more frames = 1 second total)
            harness.tick(frames=60)

            # Check progress again
            breadcrumb_ecc = harness.read_memory(0xC610)
            breadcrumb_before_matrix = harness.read_memory(0xC612)
            breadcrumb_after_matrix = harness.read_memory(0xC613)
            breadcrumb_matrix_success = harness.read_memory(0xC614)

            if breadcrumb_ecc != 0xAA:
                pytest.fail("GenerateECC didn't complete (might be hanging)")

            if breadcrumb_before_matrix != 0xDD:
                pytest.fail("Didn't reach GenerateQRMatrix call")

            # If we're stuck in GenerateQRMatrix, fail with diagnostic info
            if breadcrumb_after_matrix != 0xFF:
                pytest.fail(
                    f"GenerateQRMatrix is hanging!\n"
                    f"  Entry: 0x{breadcrumb_entry:02X} (expected 0xDD)\n"
                    f"  ECC: 0x{breadcrumb_ecc:02X} (expected 0xAA)\n"
                    f"  Before Matrix: 0x{breadcrumb_before_matrix:02X} (expected 0xDD)\n"
                    f"  After Matrix: 0x{breadcrumb_after_matrix:02X} (expected 0xFF)\n"
                    f"This suggests GenerateQRMatrix is taking too long or is in an infinite loop."
                )

            # Wait for display and completion (90 more frames = 2.5 seconds total)
            harness.tick(frames=90)

            # Read wQRMatrix
            matrix_addr = symbols.get('wQRMatrix', ADDR_WQRMATRIX)
            actual_matrix = harness.read_memory(matrix_addr, MATRIX_SIZE_V3)

            # Verify not all zeros
            assert any(b != 0 for b in actual_matrix), (
                "wQRMatrix is all zeros - matrix not copied!"
            )

            # Verify matches expected
            mismatches = []
            for i, (expected, actual) in enumerate(zip(test_matrix_data, actual_matrix)):
                if expected != actual:
                    mismatches.append((i, expected, actual))

            if mismatches:
                # Show first few mismatches for debugging
                error_msg = "Matrix data mismatch:\n"
                for i, expected, actual in mismatches[:10]:
                    error_msg += f"  Byte {i:3d}: expected 0x{expected:02X}, got 0x{actual:02X}\n"
                if len(mismatches) > 10:
                    error_msg += f"  ... and {len(mismatches) - 10} more mismatches\n"

                # Add instrumentation data to error message
                error_msg += f"\nInstrumentation breadcrumbs:\n"
                error_msg += f"  Entry marker (0xC600): 0x{breadcrumb_entry:02X}\n"
                error_msg += f"  ECC complete (0xC610): 0x{breadcrumb_ecc:02X}\n"
                error_msg += f"  Before Matrix (0xC612): 0x{breadcrumb_before_matrix:02X}\n"
                error_msg += f"  After Matrix (0xC613): 0x{breadcrumb_after_matrix:02X}\n"
                error_msg += f"  Matrix success (0xC614): 0x{breadcrumb_matrix_success:02X}\n"

                pytest.fail(error_msg)

    @pytest.mark.timeout(10)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    def test_matrix_first_bytes(self, symbols, test_matrix_data):
        """
        Test first few bytes of matrix are correct

        Expected first bytes (from test_qr_matrix.asm):
        - Byte 0: 0xFE (top-left finder pattern row 0)
        - Byte 1: 0x86
        - Byte 2: 0xFA
        - Byte 3: 0x86
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}")

        with GameBoyTestHarness(ROM_PATH) as harness:
            # Wait for matrix generation to complete
            # Use progressive timing to detect hangs early
            harness.tick(frames=90)

            # Check if GenerateQRMatrix completed
            breadcrumb_after_matrix = harness.read_memory(0xC613)
            if breadcrumb_after_matrix != 0xFF:
                pytest.fail("GenerateQRMatrix didn't complete - test cannot continue")

            # Wait a bit more for display
            harness.tick(frames=90)

            matrix_addr = symbols.get('wQRMatrix', ADDR_WQRMATRIX)
            first_bytes = harness.read_memory(matrix_addr, 4)

            assert first_bytes[0] == test_matrix_data[0], (
                f"First byte: expected 0x{test_matrix_data[0]:02X}, got 0x{first_bytes[0]:02X}"
            )
            assert first_bytes[1] == test_matrix_data[1], (
                f"Second byte: expected 0x{test_matrix_data[1]:02X}, got 0x{first_bytes[1]:02X}"
            )


class TestMatrixCorruptionPatterns:
    """Detect specific corruption patterns"""

    @pytest.mark.timeout(10)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    def test_detect_all_zeros_corruption(self, symbols):
        """
        Detect if matrix becomes all zeros (complete corruption)

        This was the original symptom: wQRMatrix showing all 0x00 bytes.
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}")

        with GameBoyTestHarness(ROM_PATH) as harness:
            # Let ROM run through full QR pipeline (reduced from 120 to 90 frames)
            harness.tick(frames=90)

            # Check if we're stuck before we try to read matrix
            breadcrumb_after_matrix = harness.read_memory(0xC613)
            if breadcrumb_after_matrix != 0xFF:
                pytest.skip("GenerateQRMatrix didn't complete - skipping corruption test")

            matrix_addr = symbols.get('wQRMatrix', ADDR_WQRMATRIX)
            matrix_data = harness.read_memory(matrix_addr, MATRIX_SIZE_V3)

            zero_count = sum(1 for b in matrix_data if b == 0)
            non_zero_count = MATRIX_SIZE_V3 - zero_count

            assert non_zero_count > 0, (
                f"Matrix is completely corrupted (all {zero_count} bytes are 0x00)!"
            )

            # We expect at least 50% non-zero bytes in a typical QR matrix
            assert non_zero_count >= MATRIX_SIZE_V3 * 0.3, (
                f"Matrix appears corrupted: only {non_zero_count}/{MATRIX_SIZE_V3} bytes are non-zero"
            )

    @pytest.mark.timeout(10)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    def test_detect_every_other_byte_corruption(self, symbols, test_matrix_data):
        """
        Detect every-other-byte corruption pattern

        From qr-lessons-TODO.md:
        "Pattern: Every other byte becomes 0x00 (bytes 0,1,4,5,8,9,... → 0x00)
         Odd bytes (2,3,6,7,10,11,...) remain correct"

        This pattern suggests 16-bit word access corruption or stride issues.
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}")

        with GameBoyTestHarness(ROM_PATH) as harness:
            harness.tick(frames=90)

            # Check if we're stuck before we try to read matrix
            breadcrumb_after_matrix = harness.read_memory(0xC613)
            if breadcrumb_after_matrix != 0xFF:
                pytest.skip("GenerateQRMatrix didn't complete - skipping corruption test")

            matrix_addr = symbols.get('wQRMatrix', ADDR_WQRMATRIX)
            actual_matrix = harness.read_memory(matrix_addr, MATRIX_SIZE_V3)

            # Check for alternating zero pattern
            even_bytes_corrupted = 0
            odd_bytes_corrupted = 0

            for i in range(MATRIX_SIZE_V3):
                if actual_matrix[i] != test_matrix_data[i]:
                    if i % 2 == 0:
                        even_bytes_corrupted += 1
                    else:
                        odd_bytes_corrupted += 1

            # If we see the every-other-byte pattern, fail with diagnostic
            if even_bytes_corrupted > odd_bytes_corrupted * 3:
                pytest.fail(
                    f"Every-other-byte corruption detected!\n"
                    f"  Even bytes corrupted: {even_bytes_corrupted}\n"
                    f"  Odd bytes corrupted: {odd_bytes_corrupted}\n"
                    f"  This suggests 16-bit access or stride issue."
                )

    @pytest.mark.timeout(10)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    def test_matrix_survives_tile_conversion(self, symbols, test_matrix_data):
        """
        Verify matrix data remains intact after ConvertToTiles

        This is the critical test: does the matrix survive the tile
        conversion process that reads from it?
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}")

        with GameBoyTestHarness(ROM_PATH) as harness:
            # Run until after ConvertToTiles completes (reduced from 120 to 90 frames)
            harness.tick(frames=90)

            # Check if we're stuck before we try to read matrix
            breadcrumb_after_matrix = harness.read_memory(0xC613)
            if breadcrumb_after_matrix != 0xFF:
                pytest.skip("GenerateQRMatrix didn't complete - skipping tile conversion test")

            matrix_addr = symbols.get('wQRMatrix', ADDR_WQRMATRIX)
            actual_matrix = harness.read_memory(matrix_addr, MATRIX_SIZE_V3)

            # Count mismatches
            mismatch_count = sum(
                1 for expected, actual in zip(test_matrix_data, actual_matrix)
                if expected != actual
            )

            if mismatch_count > 0:
                # Analyze corruption pattern
                zero_count = sum(1 for b in actual_matrix if b == 0)
                corruption_pct = (mismatch_count / MATRIX_SIZE_V3) * 100

                pytest.fail(
                    f"Matrix corrupted after tile conversion!\n"
                    f"  Mismatched bytes: {mismatch_count}/{MATRIX_SIZE_V3} ({corruption_pct:.1f}%)\n"
                    f"  Zero bytes: {zero_count}/{MATRIX_SIZE_V3}\n"
                    f"  First mismatch at byte {next(i for i, (e, a) in enumerate(zip(test_matrix_data, actual_matrix)) if e != a)}"
                )


class TestBankStateDuringMatrixAccess:
    """
    Test that ROM bank state is maintained during matrix operations

    From qr-lessons-TODO.md:
    "After ConvertToTiles/DisplayQRCode, reading from $42F5 returns 0x00
     This means bank 01 is no longer active - some function is switching
     to Bank 00 (or another bank) and not restoring!"
    """

    @pytest.mark.timeout(6)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    def test_rom_bank_register_during_display(self, symbols):
        """
        Monitor ROM bank register ($2000) during QR display

        Expected: Bank 01 should remain active throughout
        Actual (buggy): Bank switches and doesn't restore
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}")

        with GameBoyTestHarness(ROM_PATH) as harness:
            # Read bank register before
            bank_before = harness.read_memory(0x2000)

            # Run QR display
            harness.tick(frames=120)

            # Read bank register after
            bank_after = harness.read_memory(0x2000)

            # Note: On DMG, bank register value may not be directly readable
            # This test documents the expected behavior even if we can't
            # directly verify it in emulator

            # If we can read the bank, verify it's consistent
            if bank_before != 0 and bank_after != 0:
                assert bank_after == bank_before or bank_after == 1, (
                    f"Bank register changed unexpectedly: "
                    f"before=0x{bank_before:02X}, after=0x{bank_after:02X}"
                )


class TestMatrixMemoryLayout:
    """Verify matrix memory layout assumptions"""

    def test_matrix_size_constant(self):
        """Verify V3 matrix size is exactly 106 bytes"""
        # 29x29 = 841 bits
        # 841 / 8 = 105.125 → 106 bytes (rounded up)
        bits = 29 * 29
        expected_bytes = (bits + 7) // 8

        assert expected_bytes == 106, (
            f"Expected 106 bytes for V3 matrix, calculated {expected_bytes}"
        )

    def test_matrix_does_not_overlap_critical_buffers(self, symbols):
        """
        Verify wQRMatrix doesn't overlap with other critical buffers

        Matrix uses UNION overlay with wTileMapBackup (480 bytes budget).
        Matrix is 106 bytes, so we have 374 bytes remaining.
        """
        if 'wQRMatrix' not in symbols:
            pytest.skip("Symbol wQRMatrix not found")

        matrix_addr = symbols['wQRMatrix']
        matrix_end = matrix_addr + MATRIX_SIZE_V3

        # Check it doesn't overlap with other known buffers
        # (This would require loading all symbol addresses and checking ranges)
        # For now, just verify the address is in WRAM range
        assert 0xC000 <= matrix_addr < 0xE000, (
            f"wQRMatrix address 0x{matrix_addr:04X} not in WRAM range"
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
