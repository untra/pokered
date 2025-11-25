from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking if QRStreamMatrixToVRAM is called...')

# Key addresses from sym file:
# 06:75b5 QRStreamMatrixToVRAM
# 06:7530 ConvertToTiles
# When bank 6 is loaded, these would be at $75b5 and $7530

# We can check by watching for changes in tile buffer or VRAM
# Or by checking if ConvertToTiles sets the carry flag

# Fast forward to frame 1200
for i in range(1200):
    pyboy.tick()

print('Tracking from frame 1200...')

# Watch key addresses
last_tile_buf = bytes(16)
last_vram = bytes(64)
last_pc_high = 0

tile_buf_changes = 0
vram_changes = 0

# Also check debug markers
last_d010 = pyboy.memory[0xD010]

for frame in range(1200, 1400):
    pyboy.tick()

    # Check debug markers (set in GenerateQRMatrix)
    d010 = pyboy.memory[0xD010]
    d011 = pyboy.memory[0xD011]

    if d010 != last_d010:
        print(f'Frame {frame}: D010 changed to ${d010:02X}')
        last_d010 = d010

    # Check tile buffer
    tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
    if tile_buf != last_tile_buf:
        print(f'Frame {frame}: Tile buffer changed!')
        print(f'  Old: {last_tile_buf.hex()}')
        print(f'  New: {tile_buf.hex()}')
        last_tile_buf = tile_buf
        tile_buf_changes += 1

    # Check VRAM
    vram = bytes(pyboy.memory[0x8700 + i] for i in range(64))
    if vram != last_vram:
        print(f'Frame {frame}: VRAM $8700 changed!')
        print(f'  First 16: {vram[:16].hex()}')
        last_vram = vram
        vram_changes += 1

print(f'\nSummary:')
print(f'  Tile buffer changes: {tile_buf_changes}')
print(f'  VRAM changes: {vram_changes}')

# Check final state
print(f'\nFinal state:')
tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
print(f'  Tile buffer: {tile_buf.hex()}')
vram = bytes(pyboy.memory[0x8700 + i] for i in range(64))
print(f'  VRAM $8700: {vram[:16].hex()}')

# Check if LCD is on
lcdc = pyboy.memory[0xFF40]
print(f'  LCDC: ${lcdc:02X} (LCD {"ON" if lcdc & 0x80 else "OFF"})')

# Check matrix (to confirm it was generated)
matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(8))
print(f'  Matrix first 8: {matrix.hex()}')

pyboy.stop()
print('\nDone.')
