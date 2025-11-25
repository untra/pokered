from pyboy import PyBoy
from pyboy.utils import WindowEvent

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Testing QR tile generation...')

# Run for 25 seconds (1500 frames) without button presses
# This should get us through the intro automatically
for i in range(1500):
    pyboy.tick()

print('Taking screenshot and checking VRAM...')

# Save screenshot
pyboy.screen.image.save('test_output/debug_tiles.png')

# Check VRAM at $8700 (should have QR tiles)
vram_tiles = bytearray(pyboy.memory[0x8700 + i] for i in range(256))
print(f'VRAM $8700 (first 64 bytes): {vram_tiles[:64].hex()}')
print(f'VRAM has non-zero data: {any(b != 0 for b in vram_tiles)}')

# Check wQRTileBuffer at $C661
tile_buf = bytearray(pyboy.memory[0xC661 + i] for i in range(16))
print(f'wQRTileBuffer: {tile_buf.hex()}')

# Check wQRVRAMTileBase
vram_lo = pyboy.memory[0xC680]
vram_hi = pyboy.memory[0xC681]
print(f'wQRVRAMTileBase: ${vram_hi:02X}{vram_lo:02X}')

# Check LCD status
lcdc = pyboy.memory[0xFF40]
print(f'LCDC: ${lcdc:02X} (LCD on: {bool(lcdc & 0x80)})')

# Check what's at the actual VRAM base configured
if vram_hi != 0 or vram_lo != 0:
    actual_base = (vram_hi << 8) | vram_lo
    print(f'VRAM at configured base ${actual_base:04X}:')
    actual_tiles = bytearray(pyboy.memory[actual_base + i] for i in range(64))
    print(f'  First 64 bytes: {actual_tiles.hex()}')
    print(f'  Has non-zero data: {any(b != 0 for b in actual_tiles)}')

pyboy.stop()
print('Done.')
