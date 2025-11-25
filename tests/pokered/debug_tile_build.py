from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking tile building process...')

# Fast forward to when config is set (frame ~1220)
print('Fast-forwarding to frame 1220...')
for i in range(1220):
    pyboy.tick()

# Check matrix first - is it populated?
print('\nMatrix data (wQRMatrix at $C5D7):')
for row in range(4):
    row_bytes = bytes(pyboy.memory[0xC5D7 + row * 8 + i] for i in range(8))
    print(f'  Bytes {row*8}-{row*8+7}: {row_bytes.hex()}')

# The matrix should have finder patterns - check byte 0
# 29x29 matrix, byte 0 is bits 0-7 of row 0
# Row 0 should be: 1111111 0 x... (7 dark modules for finder, then light)
# In MSB-first packing: 0xFE for bits 0-6 dark, bit 7 light

byte0 = pyboy.memory[0xC5D7]
print(f'\nByte 0 of matrix: ${byte0:02X} = {byte0:08b}')
if byte0 == 0xFE:
    print('  This looks like a finder pattern! (7 dark + 1 light)')
elif byte0 == 0:
    print('  Matrix is empty!')
else:
    print(f'  Unexpected value - matrix may have data')

# Now let's step through ConvertToTiles more carefully
# QRStreamMatrixToVRAM iterates 4x4 tiles (16 total)
# For each tile: QRBuildTileFromMatrix then QRWriteStagingTileToVRAM

# Let's track wQRTileBuffer address ($C661) frame by frame
print('\nTracking tile buffer during conversion...')

prev_tile_buf = bytes(16)
prev_wram_snapshot = bytes(32)

for frame in range(1220, 1300):
    pyboy.tick()

    tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
    vram_tile0 = bytes(pyboy.memory[0x8700 + i] for i in range(16))

    # Also check some scratch variables
    bit_pos = pyboy.memory[0xC671]  # wQRBitPosition
    cur_byte = pyboy.memory[0xC676]  # wQRCurrentByte (used as tile column)

    if tile_buf != prev_tile_buf or any(b != 0 for b in vram_tile0):
        print(f'Frame {frame}:')
        print(f'  Tile buffer: {tile_buf.hex()[:32]}')
        print(f'  VRAM $8700: {vram_tile0.hex()[:32]}')
        print(f'  wQRBitPosition=${bit_pos:02X} wQRCurrentByte=${cur_byte:02X}')
        prev_tile_buf = tile_buf

    # Check for VRAM writes
    has_vram = any(b != 0 for b in vram_tile0)
    if has_vram:
        print(f'\n*** VRAM has data at frame {frame}! ***')
        break

# Let's also look at wQRMatrix more thoroughly
print('\nFull matrix dump (first 30 bytes):')
matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(30))
print(f'  {matrix.hex()}')

# Check if LCD is on
lcdc = pyboy.memory[0xFF40]
print(f'\nLCDC: ${lcdc:02X} (LCD {"ON" if lcdc & 0x80 else "OFF"})')

pyboy.stop()
print('Done.')
