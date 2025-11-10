"""
Validate that the wQRPairCount cache is working correctly.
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


def test_cache_values(harness, symbols):
    """Check if wQRPairCount cache is set and used correctly"""

    # Run to completion
    harness.tick(frames=60 * 10)

    print("\n" + "="*70)
    print("CACHE VALIDATION TEST")
    print("="*70)

    # Key addresses
    module_count_addr = symbols.get('wQRModuleCount')
    pair_count_addr = symbols.get('wQRPairCount')
    byte_index_addr = symbols.get('wQRByteIndex')

    if not all([module_count_addr, pair_count_addr, byte_index_addr]):
        pytest.skip("Required symbols not found")

    # Read values
    module_count = harness.read_memory(module_count_addr, length=1)[0]
    pair_count = harness.read_memory(pair_count_addr, length=1)[0]
    byte_index = harness.read_memory(byte_index_addr, length=1)[0]

    print(f"\nMemory Values:")
    print(f"  wQRModuleCount at ${module_count_addr:04X} = {module_count}")
    print(f"  wQRPairCount at ${pair_count_addr:04X} = {pair_count}")
    print(f"  wQRByteIndex at ${byte_index_addr:04X} = {byte_index}")

    print(f"\nCache Validation:")
    if pair_count == 29:
        print(f"  ✓ wQRPairCount cached correctly (29)")
    else:
        print(f"  ❌ wQRPairCount NOT cached correctly (expected 29, got {pair_count})")

    if module_count == 29:
        print(f"  ✓ wQRModuleCount is correct (29)")
    else:
        print(f"  ⚠️  wQRModuleCount corrupted (expected 29, got {module_count})")

    print(f"\nResult:")
    if byte_index == 11:
        print(f"  ❌ STILL FAILING: Only {byte_index + 1} bytes placed")
        if pair_count != 29:
            print(f"     ROOT CAUSE: Cache not working!")
        elif module_count != 29:
            print(f"     MYSTERY: Cache is correct but still failing")
            print(f"     Possible: Code still reading from wQRModuleCount instead of cache")
        else:
            print(f"     MYSTERY: Both values correct, unknown cause")
    else:
        print(f"  ✓ SUCCESS: {byte_index + 1} bytes placed")

    print("="*70)


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v", "-s"])
