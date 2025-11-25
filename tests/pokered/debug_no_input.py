from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Running without input - watching for QR code trigger...')

last_ver_ptr = 0
last_lcdc = 0xFF

for frame in range(3600):  # 60 seconds
    pyboy.tick()

    # Check every 30 frames
    if frame % 30 == 0:
        ver_lo = pyboy.memory[0xC6EA]
        ver_hi = pyboy.memory[0xC6EB]
        ver_ptr = (ver_hi << 8) | ver_lo

        lcdc = pyboy.memory[0xFF40]
        d010 = pyboy.memory[0xD010]
        d011 = pyboy.memory[0xD011]

        # Check for stack corruption
        stack_top = pyboy.memory[0xDFFF]

        # Report significant changes
        if ver_ptr != last_ver_ptr or d010 == 0xDE or stack_top == 0x39:
            print(f'Frame {frame}: verPtr=0x{ver_ptr:04x}, LCDC=0x{lcdc:02x}, D010=0x{d010:02x}, D011=0x{d011:02x}, stack[0xDFFF]=0x{stack_top:02x}')
            last_ver_ptr = ver_ptr

            if stack_top == 0x39:
                print('STACK CORRUPTION - stopping')
                pyboy.screen.image.save('test_output/no_input_crash.png')
                break

            if d010 == 0xDE:
                print('GenerateQRMatrix entry detected!')

# Check what value $39 is in Pokemon charset
print('\nNote: 0x39 in Pokemon charset might be a specific character')
print('ASCII 0x39 = "9"')

pyboy.stop()
