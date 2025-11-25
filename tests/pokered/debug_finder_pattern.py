from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking finder pattern in matrix...')

# Fast forward to frame 1250 (after matrix is fully generated)
for i in range(1250):
    pyboy.tick()

# Read the full matrix
matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(106))

print(f'\nFull matrix ({len(matrix)} bytes):')
print(f'  {matrix.hex()}')

# Decode the matrix to see the visual pattern
# QR code is 29x29 modules
# Each byte contains 8 bits (modules), MSB first
# Bit index = row * 29 + col
# Byte index = bit_index // 8
# Bit offset = bit_index % 8
# Mask for offset N is: [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01][N]

bit_masks = [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]

def get_module(row, col):
    if row < 0 or row >= 29 or col < 0 or col >= 29:
        return 0
    bit_index = row * 29 + col
    byte_index = bit_index // 8
    bit_offset = bit_index % 8
    byte_val = matrix[byte_index]
    return 1 if (byte_val & bit_masks[bit_offset]) else 0

print('\n\nVisual representation of matrix (# = dark, . = light):')
print('First 10 rows (should show finder pattern):')
for row in range(10):
    line = ''
    for col in range(29):
        module = get_module(row, col)
        line += '#' if module else '.'
    print(f'  Row {row:2d}: {line}')

print('\n\nExpected finder pattern (top-left corner):')
print('  Row 0: #######   (7 dark)')
print('  Row 1: #.....#')
print('  Row 2: #.###.#')
print('  Row 3: #.###.#')
print('  Row 4: #.###.#')
print('  Row 5: #.....#')
print('  Row 6: #######')
print('  Row 7: .......   (separator)')

# Check specific modules
print('\n\nModule values at key positions:')
print(f'  (0,0) = {get_module(0, 0)} (should be 1 = dark)')
print(f'  (0,1) = {get_module(0, 1)} (should be 1 = dark)')
print(f'  (0,6) = {get_module(0, 6)} (should be 1 = dark)')
print(f'  (1,0) = {get_module(1, 0)} (should be 1 = dark)')
print(f'  (1,1) = {get_module(1, 1)} (should be 0 = light)')
print(f'  (7,0) = {get_module(7, 0)} (should be 0 = separator)')
print(f'  (8,0) = {get_module(8, 0)} (should be format/data)')

# Check byte 0 in detail
print(f'\n\nByte 0 analysis:')
print(f'  Value: ${matrix[0]:02X} = {matrix[0]:08b}')
print(f'  Bit 7 (module 0,0): {"dark" if matrix[0] & 0x80 else "light"}')
print(f'  Bit 6 (module 0,1): {"dark" if matrix[0] & 0x40 else "light"}')
print(f'  Bit 5 (module 0,2): {"dark" if matrix[0] & 0x20 else "light"}')
print(f'  Bit 4 (module 0,3): {"dark" if matrix[0] & 0x10 else "light"}')
print(f'  Bit 3 (module 0,4): {"dark" if matrix[0] & 0x08 else "light"}')
print(f'  Bit 2 (module 0,5): {"dark" if matrix[0] & 0x04 else "light"}')
print(f'  Bit 1 (module 0,6): {"dark" if matrix[0] & 0x02 else "light"}')
print(f'  Bit 0 (module 0,7): {"dark" if matrix[0] & 0x01 else "light"}')

pyboy.stop()
print('\nDone.')
