from pyboy import PyBoy

# Initialize PyBoy with debugging
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Detailed tile building debug...')

# Track when ConvertToTiles is called
# QRStreamMatrixToVRAM is at 06:75b5
# QRBuildTileFromMatrix is called from there

# Fast forward past intro
print('Fast-forwarding to frame 1240 (after matrix generated)...')
for i in range(1240):
    pyboy.tick()

# Check matrix
print('\nMatrix at frame 1240:')
matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(30))
print(f'  First 30 bytes: {matrix.hex()}')
print(f'  Any non-zero: {any(b != 0 for b in matrix)}')

# Now let's step through and watch the tile buffer more closely
print('\nStepping through frames 1240-1350...')

for frame in range(1240, 1350):
    # Run one frame
    pyboy.tick()

    # Check key variables
    tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
    vram_8700 = bytes(pyboy.memory[0x8700 + i] for i in range(16))

    # wQRBitPosition at $C671 is used as tile row in QRBuildTileFromMatrix
    # wQRCurrentByte at $C676 is used as tile column
    bit_pos = pyboy.memory[0xC671]
    cur_byte = pyboy.memory[0xC676]

    # Check LCDC status
    lcdc = pyboy.memory[0xFF40]

    # Only report when something changes or we see data
    if any(b != 0 for b in tile_buf):
        print(f'Frame {frame}: TILE BUFFER HAS DATA!')
        print(f'  Tile buffer: {tile_buf.hex()}')

    if any(b != 0 for b in vram_8700):
        print(f'Frame {frame}: VRAM $8700 HAS DATA!')
        print(f'  VRAM: {vram_8700.hex()}')

# Check if QRLookupModule could be returning wrong values
# It checks wQRMatrix bits based on tile row/col and pixel row/col
# Let's manually test what it should return for tile (0,0), pixel (0,0)

print('\n\nManual test of module lookup logic:')
print('For tile row=0, tile col=0, pixel row=0, pixel col=0:')

# Canvas coordinates
canvas_row = 0 * 8 + 0  # tile_row * 8 + pixel_row = 0
canvas_col = 0 * 8 + 0  # tile_col * 8 + pixel_col = 0

# Subtract quiet zone offset (1,1)
QR_CANVAS_TOP_OFFSET = 1
QR_CANVAS_LEFT_OFFSET = 1
QR_MATRIX_SIZE = 29

module_row = canvas_row - QR_CANVAS_TOP_OFFSET  # = -1 (out of bounds, should be light)
module_col = canvas_col - QR_CANVAS_LEFT_OFFSET  # = -1 (out of bounds)

print(f'  Canvas: ({canvas_row}, {canvas_col})')
print(f'  Module after offset: ({module_row}, {module_col})')

if module_row < 0 or module_col < 0 or module_row >= QR_MATRIX_SIZE or module_col >= QR_MATRIX_SIZE:
    print('  -> LIGHT (out of bounds / quiet zone)')
else:
    print('  -> Should lookup matrix')

# Now test tile (0,0), pixel (1,1) - first real module
print('\nFor tile row=0, tile col=0, pixel row=1, pixel col=1:')
canvas_row = 0 * 8 + 1  # = 1
canvas_col = 0 * 8 + 1  # = 1

module_row = canvas_row - QR_CANVAS_TOP_OFFSET  # = 0
module_col = canvas_col - QR_CANVAS_LEFT_OFFSET  # = 0

print(f'  Canvas: ({canvas_row}, {canvas_col})')
print(f'  Module: ({module_row}, {module_col})')

# Calculate bit index
bit_index = module_row * 29 + module_col  # = 0 for (0,0)
byte_index = bit_index // 8  # = 0
bit_offset = bit_index % 8   # = 0

print(f'  Bit index: {bit_index}, byte index: {byte_index}, bit offset: {bit_offset}')

# Get the actual byte from matrix
matrix_byte = pyboy.memory[0xC5D7 + byte_index]
print(f'  Matrix byte[{byte_index}] = ${matrix_byte:02X} = {matrix_byte:08b}')

# Bit mask for offset 0 should be $80 (MSB first)
bit_masks = [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]
mask = bit_masks[bit_offset]
is_dark = (matrix_byte & mask) != 0
print(f'  Mask for offset {bit_offset}: ${mask:02X}')
print(f'  Module is: {"DARK" if is_dark else "LIGHT"}')

pyboy.stop()
print('\nDone.')
