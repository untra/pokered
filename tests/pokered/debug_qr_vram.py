from pyboy import PyBoy
from pyboy.utils import WindowEvent

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking VRAM during QR matrix generation...')

# Fast forward to frame 1220
for i in range(1220):
    pyboy.tick()

print('Starting detailed tracking at frame 1220...')

for frame in range(1220, 1350):
    pyboy.tick()

    # Check matrix
    matrix = bytes(pyboy.memory[0xC5D7 + i] for i in range(8))

    # Check VRAM
    vram = bytes(pyboy.memory[0x8700 + i] for i in range(16))
    has_vram = any(b != 0 for b in vram)

    # Check tile buffer
    tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(8))

    # Check LCDC
    lcdc = pyboy.memory[0xFF40]

    # Report every frame for this range
    if frame % 10 == 0 or has_vram:
        print(f'Frame {frame}: matrix={matrix.hex()[:16]} vram={has_vram} tile_buf={tile_buf.hex()[:16]} LCDC=${lcdc:02X}')

    if has_vram:
        print('VRAM data found!')
        pyboy.screen.image.save('test_output/vram_found.png')
        break

pyboy.stop()
print('Done.')
