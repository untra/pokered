from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Running extended test...')

# Run for 30 seconds of game time (1800 frames)
for i in range(1800):
    pyboy.tick()
    if i % 300 == 0:
        print(f'  Frame {i}...')

# Take a screenshot
pyboy.screen.image.save('test_output/extended_test.png')
print('Screenshot saved.')

# Correct addresses from pokered.sym
# 00:c680 wQRVRAMTileBase
# 00:c682 wQRTileIDOffset
# 00:c683 wQRDisplayRow
# 00:c684 wQRDisplayCol
# 00:c6ea wCurrentQRVersionPtr

# Check VRAM at $8700
qr_tiles = bytearray(pyboy.memory[i] for i in range(0x8700, 0x8800))
print(f'QR tiles (first 32 bytes): {qr_tiles[:32].hex()}')
has_data = any(b != 0 for b in qr_tiles)
print(f'QR tiles non-zero: {has_data}')

# Check display config with correct addresses
vram_base_lo = pyboy.memory[0xC680]
vram_base_hi = pyboy.memory[0xC681]
tile_id_offset = pyboy.memory[0xC682]
display_row = pyboy.memory[0xC683]
display_col = pyboy.memory[0xC684]
print(f'wQRVRAMTileBase: 0x{vram_base_hi:02x}{vram_base_lo:02x}')
print(f'wQRTileIDOffset: 0x{tile_id_offset:02x}')
print(f'wQRDisplayRow: 0x{display_row:02x}')
print(f'wQRDisplayCol: 0x{display_col:02x}')

# Check version pointer with correct address
ver_lo = pyboy.memory[0xC6EA]
ver_hi = pyboy.memory[0xC6EB]
print(f'wCurrentQRVersionPtr: 0x{ver_hi:02x}{ver_lo:02x}')

# Check stack pointer area
sp_area = bytearray(pyboy.memory[i] for i in range(0xDFE0, 0xE000))
print(f'Stack area (DFE0-DFFF): {sp_area.hex()}')

# Debug: Check if we're in the intro or QR code
# Check rLY to see if LCD is on
lcdstat = pyboy.memory[0xFF41]
print(f'LCD Status (FF41): 0x{lcdstat:02x}')

# Check LCDC
lcdc = pyboy.memory[0xFF40]
print(f'LCDC (FF40): 0x{lcdc:02x} (LCD on: {bool(lcdc & 0x80)})')

# Check what's in the QR URL buffer area
# Need to find wQRURLBuffer address from .sym
pyboy.stop()
print('Done.')
