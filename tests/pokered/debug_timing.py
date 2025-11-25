from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking timing of QR generation steps...')

# Track when each step happens
last_matrix = bytes(8)
last_vram_config = (0, 0, 0)
matrix_found_frame = None
config_found_frame = None

for frame in range(1500):
    pyboy.tick()

    # Check matrix (first 8 bytes)
    matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(8))

    # Check VRAM config
    vram_lo = pyboy.memory[0xC680]
    vram_hi = pyboy.memory[0xC681]
    tile_id = pyboy.memory[0xC682]

    # Check VRAM at $8700
    vram_tile = bytes(pyboy.memory[0x8700 + i] for i in range(16))
    has_vram = any(b != 0 for b in vram_tile)

    # Check tile buffer
    tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
    has_tile_buf = any(b != 0 for b in tile_buf)

    # Detect when config is set
    if vram_hi == 0x87 and vram_lo == 0x00 and tile_id == 0x70:
        if config_found_frame is None:
            config_found_frame = frame
            print(f'Frame {frame}: Config set (VRAM=$8700, TileID=$70)')

    # Detect when matrix has data
    if any(b != 0 for b in matrix):
        if matrix_found_frame is None:
            matrix_found_frame = frame
            print(f'Frame {frame}: Matrix has data: {matrix.hex()}')

    # Detect VRAM write
    if has_vram:
        print(f'Frame {frame}: VRAM $8700 has data!')
        break

    # Detect tile buffer usage
    if has_tile_buf and last_matrix != matrix:
        print(f'Frame {frame}: Tile buffer has data: {tile_buf.hex()[:32]}')

    last_matrix = matrix

print(f'\nSummary:')
print(f'  Config set at frame: {config_found_frame}')
print(f'  Matrix populated at frame: {matrix_found_frame}')

# Let's also check the final state
print(f'\nFinal state at frame 1500:')
matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(30))
print(f'  Matrix: {matrix.hex()[:60]}...')

tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
print(f'  Tile buffer: {tile_buf.hex()}')

vram_tile = bytes(pyboy.memory[0x8700 + i] for i in range(64))
has_vram = any(b != 0 for b in vram_tile)
print(f'  VRAM $8700 has data: {has_vram}')
if has_vram:
    print(f'  VRAM $8700-$873F: {vram_tile.hex()}')

pyboy.stop()
print('Done.')
