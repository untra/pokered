"""
Detailed diagnostic for .fetch_next_byte to understand why it exits at byte 12.

This test will capture the exact state of registers and memory during the
comparison to find the second bug.
"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness


ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v3.gbc"


@pytest.fixture
def symbols():
    """Load symbol table"""
    sym_path = ROM_PATH.with_suffix('.sym')
    if not sym_path.exists():
        pytest.skip(f"Symbol file not found")

    symbols = {}
    with open(sym_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(';'):
                continue
            parts = line.split()
            if len(parts) >= 2:
                addr_bank = parts[0].split(':')
                if len(addr_bank) == 2:
                    addr = int(addr_bank[1], 16)
                    name = parts[1]
                    symbols[name] = addr
    return symbols


@pytest.fixture
def harness(symbols):
    """PyBoy emulator harness"""
    try:
        from pyboy import PyBoy
    except ImportError:
        pytest.skip("PyBoy not installed")

    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found")

    with GameBoyTestHarness(ROM_PATH, headless=True) as h:
        yield h


def test_fetch_next_byte_comparison_values(harness, symbols):
    """Capture the exact values used in the .fetch_next_byte comparison"""

    # Run to completion
    harness.tick(frames=60 * 10)

    print("\n" + "="*70)
    print("FETCH_NEXT_BYTE COMPARISON DEBUG")
    print("="*70)

    # Key addresses
    total_addr = symbols.get('wQRTotalCodewords')
    byte_index_addr = symbols.get('wQRByteIndex')
    codewords_addr = symbols.get('wQRCodewords')

    if not all([total_addr, byte_index_addr, codewords_addr]):
        pytest.skip("Required symbols not found")

    # Read current state
    total_codewords = harness.read_memory(total_addr, length=1)[0]
    byte_index = harness.read_memory(byte_index_addr, length=1)[0]

    print(f"\nFinal State:")
    print(f"  wQRByteIndex = {byte_index}")
    print(f"  wQRTotalCodewords = {total_codewords}")
    print(f"  Next byte would be index {byte_index + 1}")

    # The comparison in .fetch_next_byte is:
    # ld a, [wQRByteIndex]
    # inc a                    ; A = byte_index + 1
    # ld e, a                  ; E = byte_index + 1
    # ld a, [wQRTotalCodewords]  ; A = 70
    # cp e                     ; Compare: A < E?
    # jr c, .no_data_pop       ; Exit if A < E
    # jr z, .no_data_pop       ; Exit if A == E

    byte_index_plus_1 = byte_index + 1
    print(f"\nComparison Logic:")
    print(f"  E = byte_index + 1 = {byte_index_plus_1}")
    print(f"  A = wQRTotalCodewords = {total_codewords}")
    print(f"  cp e ; Compare {total_codewords} with {byte_index_plus_1}")
    print(f"  Result: {total_codewords} < {byte_index_plus_1}? {total_codewords < byte_index_plus_1}")
    print(f"  Result: {total_codewords} == {byte_index_plus_1}? {total_codewords == byte_index_plus_1}")
    print(f"  Should exit? {total_codewords <= byte_index_plus_1}")

    if total_codewords > byte_index_plus_1:
        print(f"\n❌ MYSTERY: Comparison should NOT cause exit!")
        print(f"   {total_codewords} > {byte_index_plus_1}, so there should be more data")
        print(f"   There must be a DIFFERENT reason for early termination")
        print(f"\nPossible causes:")
        print(f"  1. Alternative exit path (not through .fetch_next_byte)")
        print(f"  2. Corrupted comparison (wrong value loaded)")
        print(f"  3. Flag corruption before comparison")
        print(f"  4. Loop logic error (exits before calling .fetch_next_byte)")

    # Check the actual codewords at the stopping point
    print(f"\nCodewords Buffer Inspection:")
    for i in range(max(0, byte_index - 2), min(70, byte_index + 5)):
        value = harness.read_memory(codewords_addr + i, length=1)[0]
        marker = " <-- STOPPED HERE" if i == byte_index else ""
        marker += " <-- NEXT" if i == byte_index + 1 else ""
        print(f"  wQRCodewords[{i:2d}] = ${value:02X} ({value:3d}){marker}")

    # Check if there are any zeros that might indicate uninitialized data
    zero_count = 0
    for i in range(70):
        value = harness.read_memory(codewords_addr + i, length=1)[0]
        if value == 0:
            zero_count += 1

    print(f"\nData Quality:")
    print(f"  Zero bytes in wQRCodewords: {zero_count}/70")
    if zero_count > 50:
        print(f"  ⚠️  Most bytes are zero - data might not be initialized!")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
