from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Narrowing down crash point (frames 1200-1300)...')

# Fast forward to frame 1200
for i in range(1200):
    pyboy.tick()

print('At frame 1200, checking every frame...')

last_ver_ptr = 0
last_d010 = 0
last_d011 = 0

for frame in range(1200, 1300):
    pyboy.tick()

    ver_lo = pyboy.memory[0xC6EA]
    ver_hi = pyboy.memory[0xC6EB]
    ver_ptr = (ver_hi << 8) | ver_lo

    d010 = pyboy.memory[0xD010]
    d011 = pyboy.memory[0xD011]
    stack_top = pyboy.memory[0xDFFF]
    lcdc = pyboy.memory[0xFF40]

    # Report changes
    if ver_ptr != last_ver_ptr or d010 != last_d010 or d011 != last_d011:
        print(f'Frame {frame}: verPtr=0x{ver_ptr:04x}, D010=0x{d010:02x}, D011=0x{d011:02x}, LCDC=0x{lcdc:02x}, stack=0x{stack_top:02x}')
        last_ver_ptr = ver_ptr
        last_d010 = d010
        last_d011 = d011

        if stack_top == 0x39:
            print('STACK CORRUPTION!')
            # Dump more debug info
            print(f'  C790-C793 (matrix_bytes, wQRMatrix): {bytes(pyboy.memory[0xC790+i] for i in range(4)).hex()}')
            print(f'  D000-D005 (HL/BC debug): {bytes(pyboy.memory[0xD000+i] for i in range(6)).hex()}')
            break

pyboy.stop()
