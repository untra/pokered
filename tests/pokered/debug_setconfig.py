from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking SetQRDisplayConfig execution...')

# SetQRDisplayConfig is at 06:7541 = $8000 + $7541 - $4000 = $7541 (bank 6 offset)
# In memory: bank 6 loads at $4000, so SetQRDisplayConfig is at $4000 + ($7541 - $4000) = $7541
# Wait, that's not right. Let me check the actual address when bank 6 is loaded.
# Bank 6 loads at $4000-$7FFF. SetQRDisplayConfig at offset $7541 means address $7541.

# Actually for PyBoy we need the 16-bit address: $7541 is already the ROM address
# when bank 6 is loaded.

# Let's track the config addresses
# wQRVRAMTileBase = $C680 (2 bytes)
# wQRTileIDOffset = $C682
# wQRDisplayRow = $C683
# wQRDisplayCol = $C684

print('Fast-forwarding to frame 1200...')
for i in range(1200):
    pyboy.tick()

print('Tracking config addresses...')
prev_values = {}

for frame in range(1200, 1300):
    pyboy.tick()

    vram_lo = pyboy.memory[0xC680]
    vram_hi = pyboy.memory[0xC681]
    tile_id = pyboy.memory[0xC682]
    disp_row = pyboy.memory[0xC683]
    disp_col = pyboy.memory[0xC684]

    current = (vram_lo, vram_hi, tile_id, disp_row, disp_col)
    if current != prev_values.get('config'):
        print(f'Frame {frame}: VRAM=${(vram_hi << 8) | vram_lo:04X} TileID=${tile_id:02X} Row=${disp_row:02X} Col=${disp_col:02X}')
        prev_values['config'] = current

# Also check the tile buffer to see if it gets written
print('\nChecking if tile buffer gets data...')
for frame in range(1300, 1400):
    pyboy.tick()

    tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
    if any(b != 0 for b in tile_buf):
        print(f'Frame {frame}: Tile buffer has data: {tile_buf.hex()}')
        break

# Final state
print('\nFinal state at frame 1400:')
vram_lo = pyboy.memory[0xC680]
vram_hi = pyboy.memory[0xC681]
tile_id = pyboy.memory[0xC682]
disp_row = pyboy.memory[0xC683]
disp_col = pyboy.memory[0xC684]
print(f'  VRAM base: ${(vram_hi << 8) | vram_lo:04X}')
print(f'  Tile ID offset: ${tile_id:02X}')
print(f'  Display row: ${disp_row:02X}')
print(f'  Display col: ${disp_col:02X}')

tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
print(f'  Tile buffer: {tile_buf.hex()}')

vram_tile = bytes(pyboy.memory[0x8700 + i] for i in range(16))
print(f'  VRAM $8700: {vram_tile.hex()}')

pyboy.stop()
print('Done.')
