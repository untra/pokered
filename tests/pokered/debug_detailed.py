from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Detailed frame-by-frame analysis around crash...')

# Fast forward to frame 1230
for i in range(1230):
    pyboy.tick()

print('Checking frames 1230-1260 in detail...')

for frame in range(1230, 1260):
    pyboy.tick()

    # Check many memory locations
    ver_lo = pyboy.memory[0xC6EA]
    ver_hi = pyboy.memory[0xC6EB]
    ver_ptr = (ver_hi << 8) | ver_lo

    # Debug markers
    d010 = pyboy.memory[0xD010]
    d011 = pyboy.memory[0xD011]
    c790 = pyboy.memory[0xC790]
    c791 = pyboy.memory[0xC791]
    c792 = pyboy.memory[0xC792]
    c793 = pyboy.memory[0xC793]

    # Stack
    stack_top = pyboy.memory[0xDFFF]

    # QR Matrix start
    matrix_start = bytes(pyboy.memory[0xC5D7 + i] for i in range(4))

    # URL buffer
    url_start = bytes(pyboy.memory[0xC50A + i] for i in range(8))

    print(f'Frame {frame}:')
    print(f'  verPtr=0x{ver_ptr:04x}, D010=0x{d010:02x}, D011=0x{d011:02x}')
    print(f'  C790-93={c790:02x}{c791:02x}{c792:02x}{c793:02x} (matrix_bytes, wQRMatrix addr)')
    print(f'  matrix[0:4]={matrix_start.hex()}, url[0:8]={url_start.hex()}')
    print(f'  stack_top=0x{stack_top:02x}')

    if stack_top == 0x39:
        print('CRASHED')
        break

pyboy.stop()
