"""
Phase 1: Component Diagnosis - Identify Which Component is Failing
===================================================================

This test reads the debug counters from the ROM to determine which component
is responsible for the matrix corruption.

Expected counts for V3 QR code (29x29):
- Finder patterns: ~63 modules (3 finders × 7×7, minus overlaps)
- Timing patterns: ~46 modules (2 strips of 29 - overlaps)
- Alignment pattern: ~25 modules (1 pattern × 5×5)
- Format info: ~31 modules (2 copies × 15 bits + extra)
- Data area: ~560 modules (estimated)
- TOTAL EXPECTED: ~700 SetModule calls

Analysis:
- If counters < 100: Zigzag placement terminating early or skipping modules
- If counters 600-800: Coordinates incorrect OR IsModuleReserved broken
- If GetModuleAddress counter << SetModule counters: Register corruption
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


def debug_symbols_available():
    """Check if QR_ENABLE_DEBUG_BUFFER symbols exist in symbol file."""
    if not SYM_PATH.exists():
        return False
    with open(SYM_PATH) as f:
        content = f.read()
        return 'wQRDebugPlacementCounter' in content


@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
@pytest.mark.skipif(not debug_symbols_available(), reason="QR_ENABLE_DEBUG_BUFFER not enabled")
def test_phase1_component_diagnosis():
    """
    Phase 1: Read debug counters and identify failing component.
    """
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    print("\n" + "="*70)
    print("PHASE 1: COMPONENT DIAGNOSIS")
    print("="*70)

    with GameBoyTestHarness(ROM_PATH) as harness:
        # Wait for matrix generation to complete (~900 frames)
        harness.tick(frames=900)

        # Load symbols
        sym_path = ROM_PATH.with_suffix('.sym')
        symbols = {}
        with open(sym_path) as f:
            for line in f:
                if ':' in line:
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        addr_str = parts[0].split(':')[1]
                        symbol = parts[1]
                        symbols[symbol] = int(addr_str, 16)

        # Read debug counters
        get_module_address_counter = harness.read_memory(
            symbols['wQRDebugGetModuleAddressCounter'], 1
        )[0]

        set_module_dark_counter = harness.read_memory(
            symbols['wQRDebugSetModuleDarkCounter'], 1
        )[0]

        set_module_light_counter = harness.read_memory(
            symbols['wQRDebugSetModuleLightCounter'], 1
        )[0]

        # Read placement counter (successful data module placements)
        placement_counter = harness.read_memory(
            symbols['wQRDebugPlacementCounter'], 1
        )[0]

        # Calculate total SetModule calls
        total_set_module_calls = set_module_dark_counter + set_module_light_counter

        # Read phase markers to verify execution completed
        phase_after_clear = harness.read_memory(symbols['wQRDebugPhaseAfterClear'], 1)[0]
        phase_after_finders = harness.read_memory(symbols['wQRDebugPhaseAfterFinders'], 1)[0]
        phase_after_separators = harness.read_memory(symbols['wQRDebugPhaseAfterSeparators'], 1)[0]
        phase_after_timing = harness.read_memory(symbols['wQRDebugPhaseAfterTiming'], 1)[0]
        phase_after_alignment = harness.read_memory(symbols['wQRDebugPhaseAfterAlignment'], 1)[0]

        # Read IsModuleReserved trace
        reserve_trace_counter = harness.read_memory(0xC800, 1)[0]

        # Display results
        print("\n--- Debug Counters ---")
        print(f"GetModuleAddress calls:    {get_module_address_counter:4d}")
        print(f"SetModuleDark calls:       {set_module_dark_counter:4d}")
        print(f"SetModuleLight calls:      {set_module_light_counter:4d}")
        print(f"Total SetModule calls:     {total_set_module_calls:4d}")
        print(f"Placement counter:         {placement_counter:4d}")
        print(f"IsModuleReserved calls:    {reserve_trace_counter:4d}")

        print("\n--- Phase Markers ---")
        print(f"After Clear:       {phase_after_clear:3d} (expect 1)")
        print(f"After Finders:     {phase_after_finders:3d} (expect 2)")
        print(f"After Separators:  {phase_after_separators:3d} (expect 3)")
        print(f"After Timing:      {phase_after_timing:3d} (expect 4)")
        print(f"After Alignment:   {phase_after_alignment:3d} (expect 5)")

        # Verify phases completed
        assert phase_after_clear == 1, "Clear phase didn't complete"
        assert phase_after_finders == 2, "Finder phase didn't complete"
        assert phase_after_separators == 3, "Separator phase didn't complete"
        assert phase_after_timing == 4, "Timing phase didn't complete"
        assert phase_after_alignment == 5, "Alignment phase didn't complete"

        print("\n--- Analysis ---")

        # Expected values for V3 QR code
        EXPECTED_FIXED_PATTERNS = 165  # Finder (147) + timing (46) + alignment (25) - overlaps (~53) = ~165
        EXPECTED_DATA_MODULES = 560    # Approximate data area size
        EXPECTED_TOTAL = EXPECTED_FIXED_PATTERNS + EXPECTED_DATA_MODULES  # ~725

        print(f"Expected SetModule calls: ~{EXPECTED_TOTAL} (fixed patterns: ~{EXPECTED_FIXED_PATTERNS}, data: ~{EXPECTED_DATA_MODULES})")

        # Diagnosis logic
        if total_set_module_calls < 100:
            diagnosis = "CRITICAL: Zigzag placement terminating early or skipping modules"
            component = "PlaceDataModules (zigzag logic)"
        elif total_set_module_calls < 400:
            diagnosis = "Zigzag is placing some modules but stopping prematurely"
            component = "PlaceDataModules (loop termination logic)"
        elif get_module_address_counter < (total_set_module_calls * 0.8):
            diagnosis = "GetModuleAddress calls << SetModule calls: Register corruption detected"
            component = "Register preservation between GetModuleAddress and SetModule"
        elif abs(total_set_module_calls - EXPECTED_TOTAL) > 100:
            diagnosis = f"SetModule call count off by {abs(total_set_module_calls - EXPECTED_TOTAL)}"
            component = "Coordinate calculation OR IsModuleReserved"
        else:
            diagnosis = "Call counts look reasonable - likely coordinate corruption"
            component = "Coordinate transformation between functions"

        print(f"\nDIAGNOSIS: {diagnosis}")
        print(f"SUSPECTED COMPONENT: {component}")

        # Detailed breakdown
        print("\n--- Detailed Breakdown ---")

        # Read first 20 IsModuleReserved calls
        reserve_trace = harness.read_memory(0xC801, min(reserve_trace_counter * 4, 40))

        print("\nFirst 10 IsModuleReserved calls:")
        reserved_count = 0
        free_count = 0
        for i in range(min(10, reserve_trace_counter)):
            row = reserve_trace[i*4 + 0]
            col = reserve_trace[i*4 + 1]
            result = reserve_trace[i*4 + 2]
            res_str = "RESERVED" if result == 0xFF else "FREE"
            print(f"  Call {i:2d}: ({row:2d},{col:2d}) → {res_str}")
            if result == 0xFF:
                reserved_count += 1
            else:
                free_count += 1

        if reserve_trace_counter > 0:
            reserved_ratio = reserved_count / min(10, reserve_trace_counter)
            print(f"\nReserved ratio (first 10): {reserved_ratio:.1%}")
            if reserved_ratio > 0.5:
                print("⚠️  WARNING: >50% of first checks returned RESERVED")
                print("    This suggests IsModuleReserved is broken OR coordinates are wrong")

        # Read GetModuleAddress call trace (first 10 calls)
        # NOTE: GetModuleAddress writes to $D100 (simplified format: 2 bytes per call)
        gma_trace_counter = harness.read_memory(
            symbols['wQRDebugGetModuleAddressCounter'], 1
        )[0]

        gma_trace = harness.read_memory(0xD100, min(20, gma_trace_counter * 2))

        print(f"\nFirst {min(10, gma_trace_counter)} GetModuleAddress calls:")
        for i in range(min(10, gma_trace_counter)):
            row = gma_trace[i*2 + 0]
            col = gma_trace[i*2 + 1]
            print(f"  Call {i:2d}: ({row:2d},{col:2d})")

        # Placement counter analysis
        print(f"\n--- Placement Counter Analysis ---")
        print(f"Successful data placements: {placement_counter}")
        if placement_counter == 0:
            print("⚠️  NO data modules were placed!")
            print("    This means try_place_bit never succeeded OR counter is broken")
        elif placement_counter < 100:
            print(f"⚠️  Only {placement_counter} placements - zigzag stopped early")
        else:
            print(f"✓  Placement counter looks reasonable")

        # Read actual matrix data to check if it's corrupted
        matrix_data = harness.read_memory(symbols['wQRMatrix'], 16)
        print(f"\nFirst 16 bytes of matrix: {' '.join(f'{b:02X}' for b in matrix_data)}")

        zeros = sum(1 for b in matrix_data if b == 0)
        if zeros == 16:
            print("⚠️  Matrix is all zeros - patterns didn't write!")
        elif zeros > 12:
            print("⚠️  Matrix mostly zeros - very sparse data")

        print("\n" + "="*70)
        print("PHASE 1 COMPLETE")
        print("="*70)
        print(f"\nNext steps: Instrument {component}")
        print("Then proceed to Phase 2 for detailed component analysis")


if __name__ == "__main__":
    test_phase1_component_diagnosis()
