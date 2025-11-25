from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking flow debug markers...')

# Fast forward to frame 1400 (give more time for masking)
for i in range(1400):
    pyboy.tick()

# Check debug markers
print('\nDebug markers at frame 1250:')
d010 = pyboy.memory[0xD010]
d011 = pyboy.memory[0xD011]
d012 = pyboy.memory[0xD012]
d013 = pyboy.memory[0xD013]
d014 = pyboy.memory[0xD014]
d015 = pyboy.memory[0xD015]
d016 = pyboy.memory[0xD016]
d017 = pyboy.memory[0xD017]
d018 = pyboy.memory[0xD018]
d020 = pyboy.memory[0xD020]
d021 = pyboy.memory[0xD021]
d022 = pyboy.memory[0xD022]
d023 = pyboy.memory[0xD023]
d024 = pyboy.memory[0xD024]
d025 = pyboy.memory[0xD025]
d026 = pyboy.memory[0xD026]
d027 = pyboy.memory[0xD027]
d028 = pyboy.memory[0xD028]

print(f'  $D010: ${d010:02X} (DE=entered GenerateQRMatrix)')
print(f'  $D011: ${d011:02X} (AD=GetVersionWord returned)')
print(f'  $D020: ${d020:02X} (21=after clear loop)')
print(f'  $D021: ${d021:02X} (22=after PlaceFinderPatterns)')
print(f'  $D022: ${d022:02X} (23=after PlaceSeparators)')
print(f'  $D023: ${d023:02X} (24=after PlaceTimingPatterns)')
print(f'  $D024: ${d024:02X} (25=after PlaceAlignmentPattern)')
print(f'  $D025: ${d025:02X} (26=before step 6 data placement)')
print(f'  $D026: ${d026:02X} (60=after PlaceDataModules)')
print(f'  $D027: ${d027:02X} (70=before step 7 masking)')
print(f'  $D028: ${d028:02X} (77=after ApplyFixedMask)')
print(f'  $D015: ${d015:02X} (71=after PlaceFinderPatterns step 7.5)')
print(f'  $D016: ${d016:02X} (72=after PlaceSeparators step 7.5)')
print(f'  $D017: ${d017:02X} (80=after WriteFormatInfo)')
print(f'  $D018: ${d018:02X} (FF=just before scf/ret)')
print(f'  $D012: ${d012:02X} (01=GenerateQRMatrix carry set, 00=carry clear)')
print(f'  $D013: ${d013:02X} (02=about to call ConvertToTiles)')
print(f'  $D014: ${d014:02X} (03=ConvertToTiles carry set, 04=carry clear)')

# Interpret results
print('\nInterpretation:')
if d018 == 0xFF:
    print('  Reached just before scf/ret in GenerateQRMatrix')
else:
    print('  Did NOT reach scf/ret - something crashed/returned early!')

if d012 == 0x01:
    print('  GenerateQRMatrix returned with carry SET (success)')
else:
    print('  GenerateQRMatrix returned with carry CLEAR (FAILURE!)')

if d013 == 0x02:
    print('  ConvertToTiles was called')
else:
    print('  ConvertToTiles was NOT called')

if d014 == 0x03:
    print('  ConvertToTiles returned with carry SET (success)')
elif d014 == 0x04:
    print('  ConvertToTiles returned with carry CLEAR (FAILURE!)')
else:
    print(f'  ConvertToTiles status unknown (marker not set)')

# Check tile buffer
tile_buf = bytes(pyboy.memory[0xC661 + i] for i in range(16))
print(f'\n  Tile buffer: {tile_buf.hex()}')

# Check VRAM
vram = bytes(pyboy.memory[0x8700 + i] for i in range(16))
print(f'  VRAM $8700: {vram.hex()}')

pyboy.stop()
print('\nDone.')
