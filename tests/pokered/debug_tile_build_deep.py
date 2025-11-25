from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Deep debug of tile building...')

# First, let's check the matrix at different points
print('\nFast-forwarding to frame 1200 (before ConvertToTiles)...')
for i in range(1200):
    pyboy.tick()

matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(16))
print(f'Matrix at frame 1200: {matrix.hex()}')

# Now run to where ConvertToTiles starts
print('\nRunning to frame 1350 (during ConvertToTiles)...')
for i in range(150):
    pyboy.tick()

d030 = pyboy.memory[0xD030]
d031 = pyboy.memory[0xD031]
print(f'$D030: ${d030:02X} (A0=entered), $D031: ${d031:02X} (tile count)')

matrix_2 = bytes(pyboy.memory[0xC5D7 + i] for i in range(16))
print(f'Matrix at frame 1350: {matrix_2.hex()}')

# Check wQRTileBuffer address
tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
print(f'Tile buffer: {tile_buf.hex()}')

# Now let's manually verify what QRLookupModule should return for tile (0,0), pixel (1,1)
# Matrix byte 0, bit 7 (mask $80)
matrix_byte_0 = pyboy.memory[0xC5D7]
print(f'\nManual verification for tile(0,0) pixel(1,1):')
print(f'  Matrix byte 0: ${matrix_byte_0:02X} = {matrix_byte_0:08b}')
print(f'  Bit 7 (mask $80): {"set (dark)" if matrix_byte_0 & 0x80 else "clear (light)"}')

# If matrix byte 0 has bit 7 set, the finder pattern is there
# Expected for V3 finder: byte 0 = $FE (11111110) - bits 7-1 dark, bit 0 light

# Check if the matrix was cleared/corrupted between frame 1200 and 1350
if matrix == matrix_2:
    print('  Matrix unchanged during conversion')
else:
    print('  WARNING: Matrix changed during conversion!')
    print(f'  Before: {matrix.hex()}')
    print(f'  After:  {matrix_2.hex()}')

# Run to completion
print('\nRunning to frame 1500...')
for i in range(150):
    pyboy.tick()

matrix_3 = bytes(pyboy.memory[0xC5D7 + i] for i in range(16))
print(f'Matrix at frame 1500: {matrix_3.hex()}')

# Check final state
d033 = pyboy.memory[0xD033]
print(f'$D033: ${d033:02X} (AF=completed)')

tile_buf_2 = bytes(pyboy.memory[0xC661 + i] for i in range(16))
print(f'Tile buffer: {tile_buf_2.hex()}')

pyboy.stop()
print('\nDone.')
