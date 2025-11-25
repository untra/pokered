from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Testing QRLookupModule behavior...')

# Run until QR matrix is generated
for i in range(1250):
    pyboy.tick()

# Check matrix data at wQRMatrix ($C5D7)
# The matrix should have finder patterns at corners
print('\nChecking matrix data at wQRMatrix ($C5D7):')
for row in range(8):
    row_bytes = bytes(pyboy.memory[0xC5D7 + row * 4 + i] for i in range(4))
    print(f'  Row {row}: {row_bytes.hex()}')

# Check the first finder pattern - it should be:
# Row 0: 7 dark modules = 0b1111111x = $FE or $FF depending on packing
# In packed format (MSB first), bits 0-6 of byte 0 should be dark
print('\nFirst 8 bytes of matrix (should show finder pattern):')
first_8 = bytes(pyboy.memory[0xC5D7 + i] for i in range(8))
print(f'  Hex: {first_8.hex()}')
print(f'  Binary: {" ".join(f"{b:08b}" for b in first_8)}')

# Check wQRTileBuffer area ($C661)
print('\nChecking wQRTileBuffer ($C661):')
tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
print(f'  Hex: {tile_buf.hex()}')

# Let's check if ConvertToTiles was called by checking the tile buffer address
print('\nChecking QR VRAM config:')
vram_lo = pyboy.memory[0xC680]  # wQRVRAMTileBase
vram_hi = pyboy.memory[0xC681]
print(f'  wQRVRAMTileBase: ${(vram_hi << 8) | vram_lo:04X}')

# Check wQRDisplayRow/Col
display_row = pyboy.memory[0xC682]  # wQRDisplayRow
display_col = pyboy.memory[0xC683]  # wQRDisplayCol
print(f'  wQRDisplayRow: ${display_row:02X}')
print(f'  wQRDisplayCol: ${display_col:02X}')

# Check tile ID offset
tile_id = pyboy.memory[0xC684]  # wQRTileIDOffset
print(f'  wQRTileIDOffset: ${tile_id:02X}')

# Now let's run a few more frames and check if tile buffer changes
print('\nRunning more frames and checking tile buffer...')
for frame in range(1250, 1350, 10):
    for _ in range(10):
        pyboy.tick()

    tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
    has_data = any(b != 0 for b in tile_buf)

    # Also check VRAM at $8700
    vram_tile = bytes(pyboy.memory[0x8700 + i] for i in range(16))
    has_vram = any(b != 0 for b in vram_tile)

    if has_data or has_vram:
        print(f'  Frame {frame}: tile_buf={tile_buf.hex()[:32]} vram={has_vram}')

# Check what's at VRAM $8700 (where tiles should be)
print('\nVRAM at $8700 (QR tile area):')
for tile in range(4):
    tile_data = bytes(pyboy.memory[0x8700 + tile * 16 + i] for i in range(16))
    has_data = any(b != 0 for b in tile_data)
    print(f'  Tile {tile}: {tile_data.hex()[:32]}... has_data={has_data}')

pyboy.stop()
print('Done.')
