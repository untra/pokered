from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking if GenerateQRMatrix sets carry flag...')

# We can check this by adding debug markers to the code
# Or by tracing PC through the code

# Let's check the debug markers that are set

# Fast forward to frame 1250
for i in range(1250):
    pyboy.tick()

# Check all our debug markers
print('\nDebug markers at frame 1250:')
d010 = pyboy.memory[0xD010]
d011 = pyboy.memory[0xD011]
print(f'  $D010: ${d010:02X} (DE=entered GenerateQRMatrix)')
print(f'  $D011: ${d011:02X} (AD=GetVersionWord returned)')

# Check the matrix byte values that were captured
c790 = pyboy.memory[0xC790]
c791 = pyboy.memory[0xC791]
print(f'  $C790-$C791: matrix_bytes = ${c790:02X}${c791:02X} = {(c790 << 8) | c791}')

c792 = pyboy.memory[0xC792]
c793 = pyboy.memory[0xC793]
print(f'  $C792-$C793: wQRMatrix addr = ${c792:02X}${c793:02X}')

d000 = pyboy.memory[0xD000]
d001 = pyboy.memory[0xD001]
d002 = pyboy.memory[0xD002]
d003 = pyboy.memory[0xD003]
print(f'  $D000-$D003: HL before clear = ${d000:02X}${d001:02X}, BC = ${d002:02X}${d003:02X}')

d004 = pyboy.memory[0xD004]
d005 = pyboy.memory[0xD005]
print(f'  $D004-$D005: HL after clear = ${d004:02X}${d005:02X}')

# Check if ConvertToTiles was called
# We don't have a marker for that, but we can check the tile buffer
tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
print(f'\n  Tile buffer: {tile_buf.hex()}')
print(f'  ConvertToTiles was {"NOT " if all(b == 0 for b in tile_buf) else ""}called')

# Check matrix
matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(16))
print(f'\n  Matrix first 16: {matrix.hex()}')
print(f'  Matrix has data: {any(b != 0 for b in matrix)}')

# Let me also add a debug marker at the point where ConvertToTiles should be called
# But first, let's check if the intro flow is correct

# Check if we went to display_failure
# In qr_intro.asm, display_failure jumps to .done which pops and returns
# If we're in the wait loop, we're past ConvertToTiles

pyboy.stop()
print('\nDone.')
