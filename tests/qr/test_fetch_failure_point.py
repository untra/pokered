"""
Test to find exactly when fetch_next_byte starts failing
"""
import pytest
from tests.qr.gb_harness import GameBoyTestHarness

@pytest.fixture
def harness():
    return GameBoyTestHarness('qr_test_v3.gbc', ticks=600)

@pytest.fixture
def symbols(harness):
    return harness.symbols

def test_fetch_failure_point(harness, symbols):
    """Determine exactly when and why fetch_next_byte returns carry"""
    
    # Run for 10 seconds
    harness.tick(frames=60 * 10)
    
    if 'wQRByteIndex' not in symbols or 'wQRTotalCodewords' not in symbols:
        pytest.skip("Required symbols not found")
    
    byte_index = harness.read_memory(symbols['wQRByteIndex'], length=1)[0]
    total_codewords = harness.read_memory(symbols['wQRTotalCodewords'], length=1)[0]
    
    print(f"\n=== Final State ===")
    print(f"wQRByteIndex = {byte_index} (last byte that was successfully placed)")
    print(f"wQRTotalCodewords = {total_codewords}")
    print(f"Expected final value: 69 (for all 70 bytes 0-69)")
    
    # The fetch_next_byte increments first, then checks
    # So if byte_index = 11, it means:
    # - Byte 11 was successfully fetched and placed
    # - Then it tried to fetch byte 12
    # - byte_index became 12
    # - Then comparison: 12 >= 70? No, should continue
    # - But it returned carry anyway
    
    print(f"\n=== Analysis ===")
    print(f"Last successful fetch: byte {byte_index}")
    print(f"Next fetch would be: byte {byte_index + 1}")
    print(f"Comparison in fetch_next_byte:")
    print(f"  cp c means: l ({byte_index + 1}) compared with c ({total_codewords})")
    print(f"  jr nc means: jump if l >= c")
    print(f"  {byte_index + 1} >= {total_codewords}? {byte_index + 1 >= total_codewords}")
    
    if byte_index + 1 < total_codewords:
        print(f"\n❌ BUG: Should NOT have exited!")
        print(f"   The comparison should have allowed more bytes")
    else:
        print(f"\n✓ Correct exit condition")
    
    # Let's also check the actual codewords buffer
    if 'wQRCodewords' in symbols:
        codewords_addr = symbols['wQRCodewords']
        print(f"\n=== wQRCodewords Buffer Inspection ===")
        print(f"Address: ${codewords_addr:04X}")
        
        # Read first 15 bytes
        bytes_data = harness.read_memory(codewords_addr, length=15)
        print(f"First 15 bytes: {' '.join(f'{b:02X}' for b in bytes_data)}")
        
        # Read bytes around byte_index
        if byte_index > 0:
            bytes_around = harness.read_memory(codewords_addr + byte_index - 1, length=5)
            print(f"Bytes {byte_index-1} to {byte_index+3}: {' '.join(f'{b:02X}' for b in bytes_around)}")
        
        # Check if byte 12 exists
        if byte_index + 1 < 70:
            next_byte = harness.read_memory(codewords_addr + byte_index + 1, length=1)[0]
            print(f"Byte {byte_index + 1} (should have been fetched next): ${next_byte:02X}")
