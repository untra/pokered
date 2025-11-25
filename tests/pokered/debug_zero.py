from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Tracking exactly when wCurrentQRVersionPtr gets zeroed...')

# Fast forward past intro
for i in range(1210):
    pyboy.tick()

print('Starting detailed tracking at frame 1210...')

last_ver_ptr = 0
for frame in range(1210, 1250):
    pyboy.tick()

    ver_lo = pyboy.memory[0xC6EA]
    ver_hi = pyboy.memory[0xC6EB]
    ver_ptr = (ver_hi << 8) | ver_lo

    if ver_ptr != last_ver_ptr:
        # Dump nearby memory to see what's happening
        nearby = bytes(pyboy.memory[0xC6E0 + i] for i in range(32))
        print(f'Frame {frame}: verPtr {last_ver_ptr:04x} -> {ver_ptr:04x}')
        print(f'  Memory C6E0-C6FF: {nearby.hex()}')

        # Check bank from HRAM
        rom_bank = pyboy.memory[0xFF9D]  # hLoadedROMBank
        print(f'  ROM Bank (FF9D): {rom_bank:02x}')

        # Check debug markers
        d010 = pyboy.memory[0xD010]
        d011 = pyboy.memory[0xD011]
        print(f'  Debug D010: {d010:02x}, D011: {d011:02x}')

        last_ver_ptr = ver_ptr

pyboy.stop()
