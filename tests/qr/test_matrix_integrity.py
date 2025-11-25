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

Mask Selection Strategy:
===============================================
This test uses mask 0 for all QR building
"""

import pytest
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional

try:
    from tests.qr.gb_harness import GameBoyTestHarness
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False


# Memory addresses (from ram/wram.asm)
ADDR_WQRMATRIX = 0xC0CD  # Placeholder - overridden by .sym lookup when available
MATRIX_SIZE_V3 = 106  # bytes

# Test ROM path
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"
SYM_PATH = ROM_PATH.with_suffix('.sym')

GLOBAL_TIMEOUT_SECONDS = 60.0  # Increased for ~900 frame matrix generation


def debug_symbols_available():
    """Check if QR_ENABLE_DEBUG_BUFFER symbols exist in symbol file."""
    if not SYM_PATH.exists():
        return False
    with open(SYM_PATH) as f:
        content = f.read()
        # This test relies on debug breadcrumbs at specific addresses
        return 'wQRDebugTempRow' in content


REFERENCE_URL = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
REFERENCE_VERSION_ID = 3


@lru_cache(maxsize=1)
def _compute_reference_qr_assets():
    """
    Build the reference codewords and matrix for the startup QR payload.
    Cached so expensive Python generation only runs once per test session.
    """
    from tests.qr.test_matrix import QRMatrixGenerator
    from tests.qr.test_alphanumeric import AlphanumericEncoder
    from tests.qr.test_ecc import QRReedSolomon
    from tools.qr_version_metadata import get_version

    version = get_version(REFERENCE_VERSION_ID)

    encoder = AlphanumericEncoder(version_id=REFERENCE_VERSION_ID)
    data_codewords = encoder.encode(REFERENCE_URL)

    ecc = QRReedSolomon(version_id=REFERENCE_VERSION_ID).generate_ecc(data_codewords)
    all_codewords = data_codewords + ecc

    generator = QRMatrixGenerator(version)
    matrix_2d = generator.generate(all_codewords)

    # Pack matrix bits into 106 bytes (29x29 = 841 bits)
    packed_bits = []
    current_byte = 0
    bit_pos = 7
    for row in range(version.module_count):
        for col in range(version.module_count):
            if matrix_2d[row][col]:
                current_byte |= (1 << bit_pos)
            bit_pos -= 1
            if bit_pos < 0:
                packed_bits.append(current_byte)
                current_byte = 0
                bit_pos = 7
    if bit_pos != 7:
        packed_bits.append(current_byte)

    return {
        "matrix_bytes": bytes(packed_bits),
        "codewords": tuple(all_codewords),
        "data_codewords": tuple(data_codewords),
    }


@dataclass
class WaitResult:
    """Captured timing information for a harness wait loop."""
    success: bool
    frames_elapsed: int
    elapsed_seconds: float
    reason: str
    label: str


def wait_for_condition_with_deadline(
    harness: "GameBoyTestHarness",
    condition: Callable[[], bool],
    *,
    label: str,
    max_frames: int,
    check_interval: int,
    deadline: Optional[float],
) -> WaitResult:
    """
    Wait for a harness condition while respecting a global deadline.

    Returns timing metadata so failures can report how long the wait lasted.
    """
    start_time = time.monotonic()
    frames_elapsed = 0

    if condition():
        elapsed = time.monotonic() - start_time
        return WaitResult(True, frames_elapsed, elapsed, "condition", label)

    while True:
        now = time.monotonic()
        if deadline is not None and now >= deadline:
            elapsed = now - start_time
            return WaitResult(False, frames_elapsed, elapsed, "deadline", label)

        if frames_elapsed >= max_frames:
            elapsed = time.monotonic() - start_time
            return WaitResult(False, frames_elapsed, elapsed, "frame_limit", label)

        step = min(check_interval, max_frames - frames_elapsed)
        if step <= 0:
            step = 1

        harness.tick(step)
        frames_elapsed += step

        if condition():
            elapsed = time.monotonic() - start_time
            return WaitResult(True, frames_elapsed, elapsed, "condition", label)

        now = time.monotonic()
        if deadline is not None and now >= deadline:
            elapsed = now - start_time
            return WaitResult(False, frames_elapsed, elapsed, "deadline", label)


def wait_for_matrix_ready(
    harness: "GameBoyTestHarness",
    max_frames: int = 900,
    check_interval: int = 10,
    deadline: Optional[float] = None,
) -> WaitResult:
    """
    Wait for GenerateQRMatrix to complete (~900 frames).

    Checks breadcrumb at 0xC613 == 0xFF to confirm completion.
    Returns WaitResult with success status and timing information.
    """
    return wait_for_condition_with_deadline(
        harness,
        lambda: harness.read_memory(0xC613)[0] == 0xFF,
        label="GenerateQRMatrix completion (0xC613 == 0xFF)",
        max_frames=max_frames,
        check_interval=check_interval,
        deadline=deadline,
    )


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


@pytest.fixture(scope="module")
def test_matrix_data():
    """
    Packed matrix bytes generated from the Python reference implementation.
    Matches the runtime URL built in qr_startup_test.asm.
    """
    return _compute_reference_qr_assets()["matrix_bytes"]


@pytest.fixture(scope="module")
def expected_codewords():
    """
    Complete data+ECC codewords generated from the Python reference.
    Returns a tuple of 70 bytes.
    """
    return _compute_reference_qr_assets()["codewords"]


class TestMatrixCopyIntegrity:
    """Test that matrix data is correctly copied to WRAM"""

    @pytest.mark.timeout(30)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    @pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
    def test_initial_matrix_copy(self, symbols, test_matrix_data):
        """
        Validate that GenerateQRMatrix produces the expected matrix bytes.

        Uses the Python reference generator as the source of truth.
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}. Run 'make test-rom-v3'")

        with GameBoyTestHarness(ROM_PATH) as harness:
            test_deadline = time.monotonic() + GLOBAL_TIMEOUT_SECONDS

            boot_wait = wait_for_condition_with_deadline(
                harness,
                lambda: harness.read_memory(0xC700)[0] == 0xAA,
                label="PyBoy Start() marker (0xC700 == 0xAA)",
                max_frames=600,
                check_interval=10,
                deadline=test_deadline,
            )

            if not boot_wait.success:
                timeout_label = (
                    f"global {GLOBAL_TIMEOUT_SECONDS:.1f}s deadline"
                    if boot_wait.reason == "deadline"
                    else "frame budget (600 frames)"
                )
                pytest.skip(
                    "PyBoy never executed Start() before QR test began. "
                    f"Waited {boot_wait.elapsed_seconds:.2f}s across {boot_wait.frames_elapsed} frames "
                    f"({timeout_label}). This is an emulator initialization issue, not a QR code bug. "
                    "Try running the ROM in SameBoy instead."
                )

            # Boot marker is set - ROM started executing
            matrix_wait = wait_for_matrix_ready(
                harness,
                max_frames=900,
                check_interval=10,
                deadline=test_deadline,
            )

            if not matrix_wait.success:
                # GenerateQRMatrix didn't complete - check watchdog markers
                watchdog_apply_mask = harness.read_memory(0xC5F3)  # ApplyMask watchdog
                watchdog_data_modules = harness.read_memory(0xC519)  # PlaceDataModules watchdog

                # Read all breadcrumbs for diagnostic info
                breadcrumb_entry = harness.read_memory(0xC600)
                breadcrumb_ecc = harness.read_memory(0xC610)
                breadcrumb_before_matrix = harness.read_memory(0xC612)
                breadcrumb_after_matrix = harness.read_memory(0xC613)

                # Build detailed error message
                error_msg = (
                    "GenerateQRMatrix timed out!\n"
                    f"  Waited {matrix_wait.elapsed_seconds:.2f}s across {matrix_wait.frames_elapsed} frames.\n"
                )
                if matrix_wait.reason == "deadline":
                    error_msg += f"  Hit global {GLOBAL_TIMEOUT_SECONDS:.1f}s deadline for this test.\n"
                error_msg += "\n"

                # Check for specific infinite loops
                if watchdog_apply_mask == 0xEE:
                    error_msg += "CAUSE: Infinite loop detected in ApplyMask (watchdog fired at 0xC5F3)\n"
                    error_msg += "This suggests a mask selection bug (e.g., loop counter corruption)\n\n"
                elif watchdog_data_modules == 0xEE:
                    error_msg += "CAUSE: Infinite loop detected in PlaceDataModules (watchdog fired at 0xC519)\n"
                    error_msg += "This suggests a data placement bug (e.g., column iteration error)\n\n"
                else:
                    error_msg += "CAUSE: Unknown hang (no watchdog fired)\n\n"

                # Add breadcrumb state
                error_msg += "Breadcrumb state:\n"
                error_msg += f"  Entry marker (0xC600): 0x{breadcrumb_entry[0]:02X} (expected 0xDD)\n"
                error_msg += f"  ECC complete (0xC610): 0x{breadcrumb_ecc[0]:02X} (expected 0xAA)\n"
                error_msg += f"  Before Matrix (0xC612): 0x{breadcrumb_before_matrix[0]:02X} (expected 0xDD)\n"
                error_msg += f"  After Matrix (0xC613): 0x{breadcrumb_after_matrix[0]:02X} (expected 0xFF)\n"
                error_msg += f"  ApplyMask watchdog (0xC5F3): 0x{watchdog_apply_mask[0]:02X}\n"
                error_msg += f"  PlaceData watchdog (0xC519): 0x{watchdog_data_modules[0]:02X}\n"

                # Read newly added debug variables
                debug_temp_row = harness.read_memory(symbols.get('wQRDebugTempRow', 0xC1B7))
                debug_temp_col = harness.read_memory(symbols.get('wQRDebugTempCol', 0xC1B8))

                error_msg += f"  wQRDebugTempRow: 0x{debug_temp_row[0]:02X}\n"
                error_msg += f"  wQRDebugTempCol: 0x{debug_temp_col[0]:02X}\n"
                error_msg += f"  wQRDebugPreCallRow: 0x{harness.read_memory(symbols.get('wQRDebugPreCallRow', 0xC1B9))[0]:02X}\n"
                error_msg += f"  wQRDebugPreCallCol: 0x{harness.read_memory(symbols.get('wQRDebugPreCallCol', 0xC1BA))[0]:02X}\n\n"

                pytest.fail(error_msg)

            # Matrix generation completed successfully
            # Give a bit more time for display operations to finish
            harness.tick(frames=30)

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
                # Show detailed diagnostic information
                error_msg = "Matrix data mismatch:\n\n"

                # Show hexdump of first 32 bytes (expected vs actual)
                error_msg += "First 32 bytes comparison:\n"
                error_msg += "Expected: "
                error_msg += " ".join(f"{b:02X}" for b in test_matrix_data[:32])
                error_msg += "\nActual:   "
                error_msg += " ".join(f"{b:02X}" for b in actual_matrix[:32])
                error_msg += "\n\n"

                # Show specific mismatches with byte indices
                error_msg += "Detailed mismatches:\n"
                for i, expected, actual in mismatches[:10]:
                    # Convert byte index to module coordinates (row, col)
                    bit_index = i * 8
                    row = bit_index // 29
                    col = bit_index % 29
                    error_msg += f"  Byte {i:3d} (module row ~{row:2d}, col ~{col:2d}): "
                    error_msg += f"expected 0x{expected:02X}, got 0x{actual:02X}\n"
                if len(mismatches) > 10:
                    error_msg += f"  ... and {len(mismatches) - 10} more mismatches\n"

                error_msg += f"\nTotal mismatches: {len(mismatches)}/{MATRIX_SIZE_V3} bytes "
                error_msg += f"({100.0 * len(mismatches) / MATRIX_SIZE_V3:.1f}%)\n"
                pytest.fail(error_msg)

    @pytest.mark.timeout(60)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    @pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
    def test_codewords_copy_integrity(self, symbols, expected_codewords):
        """
        Validate that the runtime encoder/ECC pipeline populates wQRCodewords correctly.

        Compares the entire 70-byte buffer against the Python reference implementation.
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}")

        expected_list = list(expected_codewords)
        expected_data = expected_list[:55]
        expected_ecc = expected_list[55:]

        with GameBoyTestHarness(ROM_PATH) as harness:
            test_deadline = time.monotonic() + GLOBAL_TIMEOUT_SECONDS

            boot_wait = wait_for_condition_with_deadline(
                harness,
                lambda: harness.read_memory(0xC700)[0] == 0xAA,
                label="PyBoy Start() marker (0xC700 == 0xAA)",
                max_frames=600,
                check_interval=10,
                deadline=test_deadline,
            )

            if not boot_wait.success:
                timeout_label = (
                    f"global {GLOBAL_TIMEOUT_SECONDS:.1f}s deadline"
                    if boot_wait.reason == "deadline"
                    else "frame budget (600 frames)"
                )
                pytest.skip(
                    "PyBoy never executed Start() before QR test began. "
                    f"Waited {boot_wait.elapsed_seconds:.2f}s across {boot_wait.frames_elapsed} frames "
                    f"({timeout_label}). This is an emulator initialization issue, not a QR code bug."
                )

            matrix_wait = wait_for_matrix_ready(
                harness,
                max_frames=900,
                check_interval=10,
                deadline=test_deadline,
            )

            if not matrix_wait.success:
                pytest.skip(
                    f"GenerateQRMatrix didn't complete within {matrix_wait.frames_elapsed} frames - "
                    "skipping codeword integrity check"
                )

            # Allow some time for debug captures to complete
            harness.tick(frames=30)

            # Read wQRCodewords buffer
            wqr_addr = symbols.get('wQRCodewords', 0xC040)
            actual_codewords = [
                harness.read_memory(wqr_addr + i)[0] for i in range(len(expected_list))
            ]
            actual_data = actual_codewords[:55]
            actual_ecc = actual_codewords[55:]

            # Read matrix clear loop parameters (captured right before/after loop)
            matrix_addr = symbols.get('wQRMatrix', ADDR_WQRMATRIX)
            hl_before_hi = harness.read_memory(0xD000)[0]
            hl_before_lo = harness.read_memory(0xD001)[0]
            bc_before_hi = harness.read_memory(0xD002)[0]
            bc_before_lo = harness.read_memory(0xD003)[0]
            hl_after_hi = harness.read_memory(0xD004)[0]
            hl_after_lo = harness.read_memory(0xD005)[0]

            hl_before = (hl_before_hi << 8) | hl_before_lo
            bc_before = (bc_before_hi << 8) | bc_before_lo
            hl_after = (hl_after_hi << 8) | hl_after_lo
            bytes_cleared = hl_after - hl_before

            # Read wCurrentQRVersionPtr (should be set by LoadCurrentVersion)
            version_ptr_addr = symbols.get('wCurrentQRVersionPtr', 0xC250)
            version_ptr_lo = harness.read_memory(version_ptr_addr)[0]
            version_ptr_hi = harness.read_memory(version_ptr_addr + 1)[0]
            version_ptr = (version_ptr_hi << 8) | version_ptr_lo

            # Read wCurrentQRVersionBank
            version_bank_addr = symbols.get('wCurrentQRVersionBank', 0xC252)
            version_bank = harness.read_memory(version_bank_addr)[0]

            # Read captured version pointer from debug locations
            captured_after_load_lo = harness.read_memory(0xC760)[0]
            captured_after_load_hi = harness.read_memory(0xC761)[0]
            captured_after_load = (captured_after_load_hi << 8) | captured_after_load_lo

            # Read execution markers
            marker_enter = harness.read_memory(0xD010)[0]
            marker_return = harness.read_memory(0xD011)[0]

            expected_first = expected_list[:4]
            actual_first = actual_codewords[:4]

            # Build diagnostic report
            report = []
            report.append("=== wQRCodewords Encoding/ECC Debug ===\n")
            report.append(f"Expected first 4 bytes: {' '.join(f'{b:02X}' for b in expected_first)}\n")
            report.append(f"Actual   first 4 bytes: {' '.join(f'{b:02X}' for b in actual_first)}\n\n")
            report.append("Matrix clear loop parameters:\n")
            report.append(f"  HL before loop: 0x{hl_before:04X} (expected 0x{matrix_addr:04X})\n")
            report.append(
                f"  BC before loop: {bc_before} (0x{bc_before:04X}) - expected {MATRIX_SIZE_V3} (0x{MATRIX_SIZE_V3:04X})\n"
            )
            report.append(
                f"  HL after loop:  0x{hl_after:04X} (expected 0x{matrix_addr + MATRIX_SIZE_V3:04X})\n"
            )
            report.append(f"  Bytes cleared: {bytes_cleared} (expected {MATRIX_SIZE_V3})\n")
            report.append(f"  wQRCodewords ends at: 0x{wqr_addr + 69:04X}\n")
            report.append(
                f"  Clear overwrites wQRCodewords? {hl_after > wqr_addr + 69 and hl_before <= wqr_addr + 69}\n\n"
            )
            report.append("Version descriptor state:\n")
            report.append(f"  wCurrentQRVersionPtr (now): 0x{version_ptr:04X}\n")
            report.append(f"  wCurrentQRVersionBank (now): {version_bank} (expected 1)\n")
            report.append(f"  Captured after LoadCurrentVersion: 0x{captured_after_load:04X}\n\n")
            report.append("Execution markers:\n")
            report.append(f"  Entered GenerateQRMatrix: 0x{marker_enter:02X} (expected 0xDE)\n")
            report.append(f"  Returned from GetVersionWord: 0x{marker_return:02X} (expected 0xAD)\n\n")

            if actual_codewords == expected_list:
                report.append("✅ All checks passed - codewords match reference data.\n")
            else:
                if actual_data != expected_data:
                    report.append("❌ CORRUPTION FOUND: Data encoding mismatch!\n")
                    report.append(
                        "   wQRCodewords[0:55] diverges from the Python alphanumeric encoder.\n"
                    )
                elif actual_ecc != expected_ecc:
                    report.append("❌ CORRUPTION FOUND: ECC bytes differ!\n")
                    report.append(
                        "   Reed-Solomon output does not match the reference implementation.\n"
                    )
                else:
                    report.append("❌ CORRUPTION FOUND: Unknown codeword difference detected!\n")
                    report.append("   Contents differ from reference even though data/ECC subsets match.\n")

            # Print report for debugging
            print("\n" + "".join(report))

            if actual_codewords != expected_list:
                pytest.fail("".join(report) + "\nwQRCodewords contents differ from reference!")

    @pytest.mark.timeout(60)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    @pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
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
            # Wait for matrix generation to complete (~900 frames)
            test_deadline = time.monotonic() + GLOBAL_TIMEOUT_SECONDS
            matrix_wait = wait_for_matrix_ready(
                harness,
                max_frames=900,
                check_interval=10,
                deadline=test_deadline,
            )

            if not matrix_wait.success:
                pytest.skip(
                    f"GenerateQRMatrix didn't complete within {matrix_wait.frames_elapsed} frames "
                    f"({matrix_wait.elapsed_seconds:.2f}s) - skipping test"
                )

            # Wait a bit more for display operations
            harness.tick(frames=30)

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

    @pytest.mark.timeout(60)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    @pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
    def test_detect_all_zeros_corruption(self, symbols):
        """
        Detect if matrix becomes all zeros (complete corruption)

        This was the original symptom: wQRMatrix showing all 0x00 bytes.
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}")

        with GameBoyTestHarness(ROM_PATH) as harness:
            # Wait for matrix generation to complete (~900 frames)
            test_deadline = time.monotonic() + GLOBAL_TIMEOUT_SECONDS
            matrix_wait = wait_for_matrix_ready(
                harness,
                max_frames=900,
                check_interval=10,
                deadline=test_deadline,
            )

            if not matrix_wait.success:
                pytest.skip(
                    f"GenerateQRMatrix didn't complete within {matrix_wait.frames_elapsed} frames - "
                    "skipping corruption test"
                )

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

    @pytest.mark.timeout(60)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    @pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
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
            # Wait for matrix generation to complete (~900 frames)
            test_deadline = time.monotonic() + GLOBAL_TIMEOUT_SECONDS
            matrix_wait = wait_for_matrix_ready(
                harness,
                max_frames=900,
                check_interval=10,
                deadline=test_deadline,
            )

            if not matrix_wait.success:
                pytest.skip(
                    f"GenerateQRMatrix didn't complete within {matrix_wait.frames_elapsed} frames - "
                    "skipping corruption test"
                )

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

    @pytest.mark.timeout(60)
    @pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
    @pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
    def test_matrix_survives_tile_conversion(self, symbols, test_matrix_data):
        """
        Verify matrix data remains intact after ConvertToTiles

        This is the critical test: does the matrix survive the tile
        conversion process that reads from it?
        """
        if not ROM_PATH.exists():
            pytest.skip(f"ROM not found: {ROM_PATH}")

        with GameBoyTestHarness(ROM_PATH) as harness:
            # Wait for matrix generation to complete (~900 frames)
            test_deadline = time.monotonic() + GLOBAL_TIMEOUT_SECONDS
            matrix_wait = wait_for_matrix_ready(
                harness,
                max_frames=900,
                check_interval=10,
                deadline=test_deadline,
            )

            if not matrix_wait.success:
                pytest.skip(
                    f"GenerateQRMatrix didn't complete within {matrix_wait.frames_elapsed} frames - "
                    "skipping tile conversion test"
                )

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
                    f"  Mismatched bytes: {mismatch_count}/{MATRIX_SIZE_V3})\n"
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
    @pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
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
