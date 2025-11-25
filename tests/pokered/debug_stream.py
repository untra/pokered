from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking QRStreamMatrixToVRAM execution...')

# Fast forward to frame 1400
for i in range(1400):
    pyboy.tick()

# Check debug markers
print('\nDebug markers at frame 1400:')
d030 = pyboy.memory[0xD030]
d031 = pyboy.memory[0xD031]
d032 = pyboy.memory[0xD032]
d033 = pyboy.memory[0xD033]

print(f'  $D030: ${d030:02X} (A0=entered QRStreamMatrixToVRAM)')
print(f'  $D031: ${d031:02X} (tile build count, should be 16)')
print(f'  $D032: ${d032:02X} (BB=at least one tile had data)')
print(f'  $D033: ${d033:02X} (AF=QRStreamMatrixToVRAM completed)')

# Check tile buffer
tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
print(f'\n  Tile buffer: {tile_buf.hex()}')

# Check VRAM
vram = bytes(pyboy.memory[0x8700 + i] for i in range(64))
has_vram = any(b != 0 for b in vram)
print(f'  VRAM $8700 has data: {has_vram}')
if has_vram:
    print(f'  VRAM $8700-$873F: {vram.hex()}')

# Run more frames and check again
print('\nRunning 200 more frames...')
for _ in range(200):
    pyboy.tick()

d033_2 = pyboy.memory[0xD033]
tile_buf_2 = bytes(pyboy.memory[0xC661 + i] for i in range(16))
vram_2 = bytes(pyboy.memory[0x8700 + i] for i in range(64))

print(f'  $D033: ${d033_2:02X}')
print(f'  Tile buffer: {tile_buf_2.hex()}')
print(f'  VRAM has data: {any(b != 0 for b in vram_2)}')

pyboy.stop()
print('\nDone.')
