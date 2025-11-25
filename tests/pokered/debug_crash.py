from pyboy import PyBoy
from pyboy.utils import WindowEvent

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Running debug crash test...')

# Run incrementally and check for changes
last_ver_ptr = 0
last_lcdc = 0xFF

for frame in range(2400):  # 40 seconds
    pyboy.tick()

    # Check every 60 frames (1 second)
    if frame % 60 == 0:
        ver_lo = pyboy.memory[0xC6EA]
        ver_hi = pyboy.memory[0xC6EB]
        ver_ptr = (ver_hi << 8) | ver_lo

        lcdc = pyboy.memory[0xFF40]

        # Check debug markers at D010, D011
        d010 = pyboy.memory[0xD010]
        d011 = pyboy.memory[0xD011]

        # Check display config
        vram_lo = pyboy.memory[0xC680]
        vram_hi = pyboy.memory[0xC681]

        if ver_ptr != last_ver_ptr or lcdc != last_lcdc or d010 != 0 or d011 != 0:
            print(f'Frame {frame}: verPtr=0x{ver_ptr:04x}, LCDC=0x{lcdc:02x}, D010=0x{d010:02x}, D011=0x{d011:02x}, VRAM=0x{vram_hi:02x}{vram_lo:02x}')
            last_ver_ptr = ver_ptr
            last_lcdc = lcdc

        # Check for stack corruption indicator
        stack_top = pyboy.memory[0xDFFF]
        if stack_top == 0x39:
            print(f'Frame {frame}: STACK CORRUPTION DETECTED (0x39 pattern)')
            pyboy.screen.image.save('test_output/crash_frame.png')
            break

    # Check for button inputs at key moments
    if frame == 300:  # 5 seconds - first A press
        pyboy.send_input(WindowEvent.PRESS_BUTTON_A)
        pyboy.tick()
        pyboy.send_input(WindowEvent.RELEASE_BUTTON_A)
        print(f'Frame {frame}: Pressed A')

    if frame == 540:  # 9 seconds - second A press
        pyboy.send_input(WindowEvent.PRESS_BUTTON_A)
        pyboy.tick()
        pyboy.send_input(WindowEvent.RELEASE_BUTTON_A)
        print(f'Frame {frame}: Pressed A')

    if frame == 780:  # 13 seconds - START press
        pyboy.send_input(WindowEvent.PRESS_BUTTON_START)
        pyboy.tick()
        pyboy.send_input(WindowEvent.RELEASE_BUTTON_START)
        print(f'Frame {frame}: Pressed START')

# Final state dump
print('\n--- FINAL STATE ---')
print(f'wCurrentQRVersionPtr: 0x{pyboy.memory[0xC6EB]:02x}{pyboy.memory[0xC6EA]:02x}')
print(f'LCDC: 0x{pyboy.memory[0xFF40]:02x}')
print(f'Debug D010: 0x{pyboy.memory[0xD010]:02x}')
print(f'Debug D011: 0x{pyboy.memory[0xD011]:02x}')
print(f'Debug D000-D005: {bytes(pyboy.memory[0xD000+i] for i in range(6)).hex()}')
print(f'Debug C790-C793: {bytes(pyboy.memory[0xC790+i] for i in range(4)).hex()}')

# Save final screenshot
pyboy.screen.image.save('test_output/debug_final.png')

pyboy.stop()
print('Done.')
