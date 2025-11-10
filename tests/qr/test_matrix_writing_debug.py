"""
Matrix Writing Debug Test
==========================
Validates that early rows (0-21) are being written correctly by examining:
1. Matrix snapshots after each pattern placement phase
2. GetModuleAddress call trace for key positions
3. SetModuleDark/SetModuleLight call counters
4. Row 0-7 byte snapshots (should show finder pattern bits)

This test helps diagnose why top finders are blank while bottom finder works.
"""
import pytest
from pathlib import Path

try:
    from tests.qr.gb_harness import GameBoyTestHarness
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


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


@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
def test_matrix_writing_debug():
    """Comprehensive debug test for matrix row 0-21 writing issues."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found: {sym_path}")

    symbols = load_symbols(sym_path)

    with GameBoyTestHarness(ROM_PATH, headless=True) as harness:
        # Run for enough frames to complete matrix generation
        harness.tick(frames=6000)

        print("\n" + "="*70)
        print("MATRIX WRITING DEBUG ANALYSIS")
        print("="*70)

        # ===== PHASE MARKERS =====
        print("\n### Phase Execution Markers ###")
        phase_after_clear = harness.read_memory(symbols['wQRDebugPhaseAfterClear'], 1)[0]
        phase_after_finders = harness.read_memory(symbols['wQRDebugPhaseAfterFinders'], 1)[0]
        phase_after_separators = harness.read_memory(symbols['wQRDebugPhaseAfterSeparators'], 1)[0]
        phase_after_timing = harness.read_memory(symbols['wQRDebugPhaseAfterTiming'], 1)[0]
        phase_after_alignment = harness.read_memory(symbols['wQRDebugPhaseAfterAlignment'], 1)[0]

        print(f"After ClearMatrix:          0x{phase_after_clear:02X} (expect 0x01)")
        print(f"After PlaceFinderPatterns:  0x{phase_after_finders:02X} (expect 0x02)")
        print(f"After PlaceSeparators:      0x{phase_after_separators:02X} (expect 0x03)")
        print(f"After PlaceTimingPatterns:  0x{phase_after_timing:02X} (expect 0x04)")
        print(f"After PlaceAlignmentPattern: 0x{phase_after_alignment:02X} (expect 0x05)")

        all_phases_passed = (
            phase_after_clear == 0x01 and
            phase_after_finders == 0x02 and
            phase_after_separators == 0x03 and
            phase_after_timing == 0x04 and
            phase_after_alignment == 0x05
        )

        if all_phases_passed:
            print("  ✓ All phase markers reached")
        else:
            print("  ✗ Some phases did not complete!")

        # ===== MATRIX SNAPSHOTS =====
        print("\n### Matrix Snapshots (first 16 bytes) ###")
        snapshot2 = harness.read_memory(symbols['wQRMatrixSnapshot2'], 16)
        snapshot3 = harness.read_memory(symbols['wQRMatrixSnapshot3'], 16)
        snapshot4 = harness.read_memory(symbols['wQRMatrixSnapshot4'], 16)

        print("After ClearMatrix (snapshot2):")
        print("  " + " ".join(f"{b:02X}" for b in snapshot2))
        zeros_after_clear = sum(1 for b in snapshot2 if b == 0x00)
        print(f"  {zeros_after_clear}/16 bytes are 0x00 (expect 16)")

        print("\nAfter PlaceFinderPatterns (snapshot3):")
        print("  " + " ".join(f"{b:02X}" for b in snapshot3))
        changed_after_finders = sum(1 for b in snapshot3 if b != 0x00)
        print(f"  {changed_after_finders}/16 bytes changed from 0x00")
        if changed_after_finders == 0:
            print("  ⚠️  WARNING: NO bytes changed! Finders not written!")
        elif changed_after_finders < 4:
            print(f"  ⚠️  WARNING: Only {changed_after_finders} bytes changed (expected ~12 for finders)")
        else:
            print(f"  ✓ {changed_after_finders} bytes changed (finders appear to be written)")

        print("\nAfter All Patterns (snapshot4):")
        print("  " + " ".join(f"{b:02X}" for b in snapshot4))

        # ===== ROW 0-7 SPECIFIC SNAPSHOTS =====
        print("\n### Row 0-7 Byte Snapshots (first 3 bytes, covering bits 0-23) ###")
        row0_7_after_finders = harness.read_memory(symbols['wQRDebugRow0To7AfterFinders'], 3)
        row0_7_after_all = harness.read_memory(symbols['wQRDebugRow0To7AfterAll'], 3)

        print("After PlaceFinderPatterns:")
        print(f"  Byte 0: 0x{row0_7_after_finders[0]:02X} (binary: {row0_7_after_finders[0]:08b})")
        print(f"  Byte 1: 0x{row0_7_after_finders[1]:02X} (binary: {row0_7_after_finders[1]:08b})")
        print(f"  Byte 2: 0x{row0_7_after_finders[2]:02X} (binary: {row0_7_after_finders[2]:08b})")

        # Expected: Row 0 should have top-left finder pattern (7 dark modules: 0xFE = 11111110)
        if row0_7_after_finders[0] == 0xFE:
            print("  ✓ Byte 0 is 0xFE (top row of top-left finder present!)")
        elif row0_7_after_finders[0] == 0x00:
            print("  ✗ Byte 0 is 0x00 (top row of top-left finder MISSING!)")
        else:
            print(f"  ⚠️  Byte 0 is 0x{row0_7_after_finders[0]:02X} (unexpected pattern)")

        print("\nAfter All Patterns:")
        print(f"  Byte 0: 0x{row0_7_after_all[0]:02X} (binary: {row0_7_after_all[0]:08b})")
        print(f"  Byte 1: 0x{row0_7_after_all[1]:02X} (binary: {row0_7_after_all[1]:08b})")
        print(f"  Byte 2: 0x{row0_7_after_all[2]:02X} (binary: {row0_7_after_all[2]:08b})")

        # Check if row 0 has ANY bits set
        row0_has_bits_after_finders = (
            row0_7_after_finders[0] != 0x00 or
            row0_7_after_finders[1] != 0x00 or
            row0_7_after_finders[2] != 0x00
        )
        print(f"\n  Row 0-7 has data after finders: {row0_has_bits_after_finders}")

        # ===== CALL COUNTERS =====
        print("\n### Module Setting Call Counters ###")
        dark_counter = harness.read_memory(symbols['wQRDebugSetModuleDarkCounter'], 1)[0]
        light_counter = harness.read_memory(symbols['wQRDebugSetModuleLightCounter'], 1)[0]

        print(f"SetModuleDark calls:  {dark_counter}")
        print(f"SetModuleLight calls: {light_counter}")
        print(f"Total module sets:    {dark_counter + light_counter}")

        # Expected for V3 finders + separators + timing + alignment:
        # Finders: ~147 calls (3 finders × 49 modules each)
        # Separators: ~48 calls
        # Timing: ~26 calls
        # Alignment: ~25 calls
        # Total ≈ 246 calls
        expected_min = 200
        if (dark_counter + light_counter) < expected_min:
            print(f"  ⚠️  WARNING: Expected at least {expected_min} calls for all patterns!")
        else:
            print(f"  ✓ Sufficient module setting calls ({expected_min}+ expected)")

        # ===== GETMODULEADDRESS TRACE =====
        print("\n### GetModuleAddress Call Trace (first 10 calls) ###")
        get_module_counter = harness.read_memory(symbols['wQRDebugGetModuleAddressCounter'], 1)[0]
        print(f"GetModuleAddress calls logged: {get_module_counter}")

        address_mismatch_found = False
        if get_module_counter > 0:
            trace_data = harness.read_memory(symbols['wQRDebugGetModuleAddressCalls'], min(get_module_counter, 10) * 6)

            for i in range(min(get_module_counter, 10)):
                offset = i * 6
                row = trace_data[offset]
                col = trace_data[offset + 1]
                hl_hi = trace_data[offset + 2]
                hl_lo = trace_data[offset + 3]
                mask = trace_data[offset + 4]
                valid = trace_data[offset + 5]

                hl_addr = (hl_hi << 8) | hl_lo
                valid_str = "✓" if valid == 0x01 else "✗"

                print(f"  Call {i}: ({row:2d},{col:2d}) → HL=0x{hl_addr:04X} mask=0x{mask:02X} {valid_str}")

                # Check if address calculation is correct
                if valid == 0x01 and row < 29 and col < 29:
                    bit_index = row * 29 + col
                    byte_offset = bit_index // 8
                    expected_addr = symbols.get('wQRMatrix', 0) + byte_offset

                    if hl_addr != expected_addr:
                        print(f"    ⚠️  Address mismatch! Expected 0x{expected_addr:04X}")
                        address_mismatch_found = True

                    # Check bit mask
                    bit_pos = bit_index % 8
                    expected_mask = 0x80 >> bit_pos
                    if mask != expected_mask:
                        print(f"    ⚠️  Mask mismatch! Expected 0x{expected_mask:02X}")

        # ===== MATRIX BASE ADDRESS =====
        print("\n### Matrix Base Address Verification ###")
        matrix_base_bytes = harness.read_memory(symbols['wQRDebugMatrixBaseAddress'], 2)
        matrix_base = (matrix_base_bytes[0] << 8) | matrix_base_bytes[1]
        expected_matrix_base = symbols.get('wQRMatrix', 0)

        print(f"Captured wQRMatrix address: 0x{matrix_base:04X}")
        print(f"Expected wQRMatrix address: 0x{expected_matrix_base:04X}")

        matrix_address_correct = (matrix_base == expected_matrix_base)
        if matrix_address_correct:
            print(f"  ✓ Matrix address is correct")
        else:
            print(f"  ✗ CRITICAL: wQRMatrix address mismatch!")

        # ===== DIAGNOSTICS =====
        print("\n### Diagnostic Summary ###")
        issues = []

        if not all_phases_passed:
            issues.append("Not all phase markers were reached")

        if zeros_after_clear < 16:
            issues.append("ClearMatrix did not zero all bytes")

        if changed_after_finders == 0:
            issues.append("PlaceFinderPatterns made NO changes to matrix")
        elif changed_after_finders < 4:
            issues.append(f"PlaceFinderPatterns changed only {changed_after_finders} bytes (expected ~12)")

        if not row0_has_bits_after_finders:
            issues.append("Row 0-7 has NO bits set after finders (top-left and top-right finders missing!)")

        if (dark_counter + light_counter) < expected_min:
            issues.append(f"Too few module setting calls: {dark_counter + light_counter} < {expected_min}")

        if not matrix_address_correct:
            issues.append("wQRMatrix address is incorrect or corrupted")

        if address_mismatch_found:
            issues.append("GetModuleAddress returning incorrect addresses for some positions")

        if issues:
            print("❌ ISSUES DETECTED:")
            for issue in issues:
                print(f"  - {issue}")

            # Specific diagnostic recommendations
            print("\n### Recommended Next Steps ###")
            if not row0_has_bits_after_finders and (dark_counter + light_counter) >= expected_min:
                print("→ SetModule* functions are being called, but early rows aren't being written")
                print("→ Check GetModuleAddress calculation for rows 0-21")
                print("→ Check if matrix is being cleared after patterns are placed")

            if changed_after_finders == 0:
                print("→ No matrix changes detected after PlaceFinderPatterns")
                print("→ Check if PlaceFinderPatterns is actually executing")
                print("→ Check if SetModuleDark/SetModuleLight are writing to correct addresses")

            if address_mismatch_found:
                print("→ GetModuleAddress calculation error detected")
                print("→ Review bit_index formula: bit_index = row * 29 + col")
                print("→ Review byte_offset formula: byte_offset = bit_index / 8")

            pytest.fail(f"{len(issues)} issues found. See output above for details.")
        else:
            print("✅ All checks passed! Early row writing appears functional.")
            print("\nIf QR code still doesn't scan, the issue is likely in:")
            print("  - Mask application (data inversion)")
            print("  - Format info writing")
            print("  - Timing pattern placement")


if __name__ == "__main__":
    test_matrix_writing_debug()
