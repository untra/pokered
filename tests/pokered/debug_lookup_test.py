from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Testing QRLookupModule logic manually...')

# Fast forward to frame 1250
for i in range(1250):
    pyboy.tick()

# Read the matrix
matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(106))

# Test the QRLookupModule logic for tile (0,0), pixel (0,0)
# This should return LIGHT (quiet zone)

QR_CANVAS_TOP_OFFSET = 1
QR_CANVAS_LEFT_OFFSET = 1
QR_MATRIX_SIZE = 29
QR_TILE_SIZE = 8

bit_masks = [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]

def lookup_module(tile_row, tile_col, row_offset, col_offset):
    """Emulate QRLookupModule exactly"""
    # Compute canvas row (0-31)
    canvas_row = tile_row * QR_TILE_SIZE + row_offset  # = tile_row * 8 + row_offset

    # Check quiet zone
    if canvas_row < QR_CANVAS_TOP_OFFSET:
        return False, "quiet zone (top)"
    canvas_row -= QR_CANVAS_TOP_OFFSET
    if canvas_row >= QR_MATRIX_SIZE:
        return False, "quiet zone (bottom)"
    module_row = canvas_row  # 0-28

    # Compute canvas column (0-31)
    canvas_col = tile_col * QR_TILE_SIZE + col_offset

    if canvas_col < QR_CANVAS_LEFT_OFFSET:
        return False, "quiet zone (left)"
    canvas_col -= QR_CANVAS_LEFT_OFFSET
    if canvas_col >= QR_MATRIX_SIZE:
        return False, "quiet zone (right)"
    module_col = canvas_col  # 0-28

    # Compute bit index = row * 29 + column
    bit_index = module_row * 29 + module_col

    # Byte index and bit offset
    byte_index = bit_index // 8
    bit_offset = bit_index % 8

    # Get mask
    mask = bit_masks[bit_offset]

    # Test bit
    byte_val = matrix[byte_index]
    is_dark = (byte_val & mask) != 0

    return is_dark, f"module ({module_row},{module_col}) byte {byte_index} mask ${mask:02X} val ${byte_val:02X}"

# Test various positions
print('\nTesting various tile/pixel combinations:')
print('(Expected: tile (0,0) row 0 is quiet zone, row 1+ is matrix)')

tests = [
    (0, 0, 0, 0, False),   # quiet zone (0,0)
    (0, 0, 0, 1, False),   # quiet zone
    (0, 0, 1, 0, False),   # quiet zone (canvas row 1, col 0 -> module 0, col -1)
    (0, 0, 1, 1, True),    # finder pattern (0,0) should be DARK
    (0, 0, 1, 7, True),    # finder pattern (0,6) should be DARK
    (0, 0, 2, 1, True),    # finder pattern (1,0) should be DARK
    (0, 0, 2, 2, False),   # finder inner (1,1) should be LIGHT
]

for tile_row, tile_col, row_offset, col_offset, expected in tests:
    result, detail = lookup_module(tile_row, tile_col, row_offset, col_offset)
    status = '✓' if result == expected else '✗'
    print(f'  {status} tile({tile_row},{tile_col}) pixel({row_offset},{col_offset}): '
          f'{"DARK" if result else "LIGHT"} (expected {"DARK" if expected else "LIGHT"}) - {detail}')

# Now let's compute what tile 0 should look like
print('\n\nExpected tile (0,0) pattern (16 bytes, 2bpp):')
print('Canvas offset: (1,1) maps to module (0,0)')
print('Row 0: quiet zone (all light)')
print('Row 1-7: finder pattern starts at col 1')

tile_bytes = []
for row_offset in range(8):
    low_plane = 0
    high_plane = 0

    for col_offset in range(8):
        is_dark, _ = lookup_module(0, 0, row_offset, col_offset)
        if is_dark:
            # Set both planes for black pixel (DMG palette)
            bit = 7 - col_offset  # MSB first
            low_plane |= (1 << bit)
            high_plane |= (1 << bit)

    tile_bytes.append(low_plane)
    tile_bytes.append(high_plane)
    print(f'  Row {row_offset}: low=${low_plane:02X} high=${high_plane:02X}')

print(f'\nExpected tile data: {bytes(tile_bytes).hex()}')

pyboy.stop()
print('\nDone.')
