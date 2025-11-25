from pyboy import PyBoy

# Initialize PyBoy
pyboy = PyBoy('pokered.gbc', window='null')
pyboy.set_emulation_speed(0)

print('Checking ApplyMask execution...')

# Fast forward to frame 1250 (when we should be in mask application)
for i in range(1250):
    pyboy.tick()

# Check critical variables
print('\nState at frame 1250:')

# wQRModuleCount should be 29 ($1D)
# Let me find the address from sym file
# From code: ld a, [wQRModuleCount]
# The sym file says wQRModuleCount is at...

# Check some known debug addresses
d027 = pyboy.memory[0xD027]
print(f'  $D027: ${d027:02X} (70=before masking)')

# Check debug counters from ApplyMask
d200 = pyboy.memory[0xD200] + (pyboy.memory[0xD201] << 8)
d202 = pyboy.memory[0xD202] + (pyboy.memory[0xD203] << 8)
d204 = pyboy.memory[0xD204] + (pyboy.memory[0xD205] << 8)
print(f'  Flip count: {d200}')
print(f'  Reserved skip count: {d202}')
print(f'  Invert skip count: {d204}')

# The masking function reads wQRModuleCount - address from sym file is $C508
wQRModuleCount = pyboy.memory[0xC508]
print(f'  wQRModuleCount: ${wQRModuleCount:02X} (should be $1D = 29)')

# Also check wQRRowBuffer (holds mask index)
# Need to find its address
# From qr_wram.inc, it's defined after wQRMatrix

# Let's run more frames and check if we're stuck in a loop
print('\nRunning 100 more frames and checking counters again...')
for _ in range(100):
    pyboy.tick()

d200_2 = pyboy.memory[0xD200] + (pyboy.memory[0xD201] << 8)
d202_2 = pyboy.memory[0xD202] + (pyboy.memory[0xD203] << 8)
d204_2 = pyboy.memory[0xD204] + (pyboy.memory[0xD205] << 8)
print(f'  Flip count: {d200_2}')
print(f'  Reserved skip count: {d202_2}')
print(f'  Invert skip count: {d204_2}')

# Check if we've progressed
if d200 == d200_2 and d202 == d202_2 and d204 == d204_2:
    print('  Counters unchanged - ApplyMask may have already finished or never started')
else:
    print('  Counters changed - ApplyMask is still running (infinite loop?)')

# Check $D028 (after ApplyFixedMask)
d028 = pyboy.memory[0xD028]
print(f'  $D028: ${d028:02X} (77=after ApplyFixedMask)')

pyboy.stop()
print('\nDone.')
