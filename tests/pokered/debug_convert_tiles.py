from pyboy import PyBoy
from pyboy.utils import WindowEvent

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking ConvertToTiles execution...')

# From sym:
# 06:7530 ConvertToTiles
# 06:7533 DisplayQRCode

# Look at debug markers during QR generation
for i in range(1210):
    pyboy.tick()

print('Starting tracking at frame 1210...')

last_d010 = 0
last_d011 = 0
last_d012 = 0

for frame in range(1210, 1350):
    pyboy.tick()

    # Check debug markers
    d010 = pyboy.memory[0xD010]
    d011 = pyboy.memory[0xD011]
    d012 = pyboy.memory[0xD012]

    # Check function entry markers
    if d010 != last_d010 or d011 != last_d011 or d012 != last_d012:
        print(f'Frame {frame}: D010=${d010:02X} D011=${d011:02X} D012=${d012:02X}')
        last_d010 = d010
        last_d011 = d011
        last_d012 = d012

    # Check wQRBitPosition and wQRCurrentByte (used by QRBuildTileFromMatrix)
    if frame % 30 == 0:
        bit_pos = pyboy.memory[0xC671]  # wQRBitPosition
        cur_byte = pyboy.memory[0xC676]  # wQRCurrentByte
        print(f'  wQRBitPosition=${bit_pos:02X} wQRCurrentByte=${cur_byte:02X}')

pyboy.stop()
print('Done.')
