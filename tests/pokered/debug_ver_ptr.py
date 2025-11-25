from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Tracking wCurrentQRVersionPtr changes...')

# wCurrentQRVersionPtr = 0xC6EA
last_ver_ptr = 0

# Fast forward past intro setup
for i in range(1200):
    pyboy.tick()

print('Starting detailed tracking at frame 1200...')

for frame in range(1200, 1250):
    pyboy.tick()

    ver_lo = pyboy.memory[0xC6EA]
    ver_hi = pyboy.memory[0xC6EB]
    ver_ptr = (ver_hi << 8) | ver_lo

    if ver_ptr != last_ver_ptr:
        # Also check wQRAlignmentTable at 0xC6ED
        align_count = pyboy.memory[0xC6ED]
        align_center = pyboy.memory[0xC6EE]

        # Check a few other locations
        url_start = bytes(pyboy.memory[0xC50A + i] for i in range(4))

        print(f'Frame {frame}: verPtr changed {last_ver_ptr:04x} -> {ver_ptr:04x}')
        print(f'  wQRAlignmentTable: count={align_count}, center={align_center}')
        print(f'  wQRURLBuffer[0:4]: {url_start.hex()}')
        last_ver_ptr = ver_ptr

pyboy.stop()
