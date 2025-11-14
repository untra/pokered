"""Check the debug markers from fetch_next_byte"""
import sys
sys.path.insert(0, 'tests/qr')
from tests.qr.gb_harness import GameBoyTestHarness
from pathlib import Path

rom_path = Path("qr_test_v3.gbc")

with GameBoyTestHarness(rom_path, headless=True) as h:
    # Run for 10 seconds
    h.tick(frames=60 * 10)
    
    # Read debug markers
    c7f6 = h.read_memory(0xC7F6, length=1)[0]
    c7f7 = h.read_memory(0xC7F7, length=1)[0]
    
    print(f"Debug markers from last fetch_next_byte call:")
    print(f"  $C7F6 (byte_index + 1): {c7f6}")
    print(f"  $C7F7 (total_codewords): {c7f7}")
    print(f"\nComparison: {c7f6} >= {c7f7}? {c7f6 >= c7f7}")
    print(f"Expected: Should continue if {c7f6} < {c7f7}")
    
    if c7f6 < c7f7:
        print(f"\n❌ BUG: Comparison should have allowed continuation!")
        print(f"   The 'jr nc' should NOT have jumped")
    else:
        print(f"\n✓ Correct: {c7f6} >= {c7f7}, so exit is correct")
