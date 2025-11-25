from pyboy import PyBoy
from pyboy.utils import WindowEvent

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Tracking QR code generation progress...')

# Track various QR state variables
last_vram_base = 0
last_tile_buf = bytes(16)
last_matrix = bytes(16)

for frame in range(2000):
    pyboy.tick()

    # Check every 30 frames
    if frame % 30 == 0:
        # Check VRAM base config
        vram_lo = pyboy.memory[0xC680]
        vram_hi = pyboy.memory[0xC681]
        vram_base = (vram_hi << 8) | vram_lo

        # Check tile buffer
        tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))

        # Check matrix start
        matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(16))

        # Check if VRAM has data
        vram_tile = bytes(pyboy.memory[0x8700 + i] for i in range(16))
        has_vram_data = any(b != 0 for b in vram_tile)

        # Report changes
        if vram_base != last_vram_base or tile_buf != last_tile_buf or matrix[:4] != last_matrix[:4]:
            print(f'Frame {frame}:')
            print(f'  VRAM base: ${vram_base:04X}')
            print(f'  Tile buffer: {tile_buf.hex()[:32]}...')
            print(f'  Matrix[0:4]: {matrix[:4].hex()}')
            print(f'  VRAM $8700 has data: {has_vram_data}')
            last_vram_base = vram_base
            last_tile_buf = tile_buf
            last_matrix = matrix

        # If VRAM has data, we found the QR code!
        if has_vram_data:
            print(f'Found QR data in VRAM at frame {frame}!')
            pyboy.screen.image.save('test_output/qr_found.png')
            break

pyboy.stop()
print('Done.')
