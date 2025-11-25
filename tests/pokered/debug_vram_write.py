from pyboy import PyBoy
from pyboy.utils import WindowEvent

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking if VRAM write function is reached...')

# QRWriteStagingTileToVRAM is at 06:75D7 per the symbol file
# Let's track the PC to see if we ever enter this function

# Run up to the QR generation point
for i in range(1210):
    pyboy.tick()

print('Starting PC tracking at frame 1210...')

# Check addresses of key functions from sym file
# 06:75b5 QRStreamMatrixToVRAM
# 06:75d7 QRWriteStagingTileToVRAM

found_stream = False
found_write = False

for frame in range(1210, 1400):
    pyboy.tick()

    # Check VRAM status
    if frame % 50 == 0:
        vram = bytes(pyboy.memory[0x8700 + i] for i in range(16))
        tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
        has_vram = any(b != 0 for b in vram)
        has_tile = any(b != 0 for b in tile_buf)

        print(f'Frame {frame}: vram={has_vram} tile_buf={has_tile} vram[:8]={vram[:8].hex()} tile[:8]={tile_buf[:8].hex()}')

pyboy.stop()
print('Done.')
