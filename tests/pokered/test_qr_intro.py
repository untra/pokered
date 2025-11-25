import os
import sys
from pyboy import PyBoy
from pyboy.utils import WindowEvent

def test_qr_intro():
    # Ensure output directory exists
    output_dir = "test_output"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # Initialize PyBoy
    rom_path = "pokered.gbc"
    if not os.path.exists(rom_path):
        print(f"Error: {rom_path} not found.")
        return

    # Initialize PyBoy in headless mode
    pyboy = PyBoy(rom_path, window_type="null")
    pyboy.set_emulation_speed(0) # Run as fast as possible

    print("Starting QR Intro Test...")

    # Helper to run for N seconds (assuming 60 FPS)
    def run_seconds(seconds):
        for _ in range(int(60 * seconds)):
            pyboy.tick()

    # 1. Wait 5 seconds (Intro starts)
    print("Waiting 5 seconds...")
    run_seconds(5)
    
    # Press 'A' to skip (Game Freak logo / Intro)
    print("Pressing 'A'...")
    pyboy.send_input(WindowEvent.PRESS_BUTTON_A)
    pyboy.tick()
    pyboy.send_input(WindowEvent.RELEASE_BUTTON_A)
    
    # Take screenshot 1
    pyboy.screen.image.save(f"{output_dir}/screenshot_1_after_first_A.png")
    print("Screenshot 1 saved.")

    # 2. Wait 4 seconds
    print("Waiting 4 seconds...")
    run_seconds(4)

    # Press 'A' again (Skip to QR?)
    print("Pressing 'A'...")
    pyboy.send_input(WindowEvent.PRESS_BUTTON_A)
    pyboy.tick()
    pyboy.send_input(WindowEvent.RELEASE_BUTTON_A)

    # Take screenshot 2
    pyboy.screen.image.save(f"{output_dir}/screenshot_2_after_second_A.png")
    print("Screenshot 2 saved.")

    # 3. Wait 4 seconds (QR code should be visible)
    print("Waiting 4 seconds...")
    run_seconds(4)

    # Take screenshot 3
    pyboy.screen.image.save(f"{output_dir}/screenshot_3_final.png")
    print("Screenshot 3 saved.")

    # Press 'A' again (Skip to QR?)
    print("Pressing 'A'...")
    pyboy.send_input(WindowEvent.PRESS_BUTTON_START)
    pyboy.tick()
    pyboy.send_input(WindowEvent.RELEASE_BUTTON_START)

    # 4. Wait 4 seconds (QR code should be visible)
    print("Waiting 4 seconds...")
    run_seconds(4)

    # Take QR expected screenshot 4
    pyboy.screen.image.save(f"{output_dir}/screenshot_4_expected.png")
    print("Screenshot 4 saved.")

    # Dump Memory (WRAM)
    # WRAM is 0xC000 - 0xDFFF (8KB)
    # VRAM is 0x8000 - 0x9FFF (8KB)
    
    # Read WRAM (0xC000 to 0xDFFF inclusive, so size is 0x2000)
    # pyboy.memory.read_range returns a list of integers
    wram_data = bytearray(pyboy.memory[i] for i in range(0xC000, 0xE000))
    with open(f"{output_dir}/wram_dump.bin", "wb") as f:
        f.write(wram_data)
    print("WRAM dumped.")

    # Read VRAM (0x8000 to 0x9FFF inclusive, so size is 0x2000)
    vram_data = bytearray(pyboy.memory[i] for i in range(0x8000, 0xA000))
    with open(f"{output_dir}/vram_dump.bin", "wb") as f:
        f.write(vram_data)
    print("VRAM dumped.")

    # Verify QR Tiles at $8700 (Tile $70)
    # 16 tiles * 16 bytes/tile = 256 bytes
    qr_tiles_start = 0x8700
    qr_tiles_end = 0x8700 + 256
    qr_tiles_data = bytearray(pyboy.memory[i] for i in range(qr_tiles_start, qr_tiles_end))
    
    with open(f"{output_dir}/qr_tiles_dump.bin", "wb") as f:
        f.write(qr_tiles_data)
    print(f"QR Tiles dumped from {hex(qr_tiles_start)}.")

    # Check if any data was written (QR code should not be all zeros)
    if any(b != 0 for b in qr_tiles_data):
        print("SUCCESS: QR tiles detected in VRAM at $8700.")
    else:
        print("FAILURE: QR tiles area at $8700 is empty (all zeros).")

    # Verify Tilemap at $98C8 (Row 6, Col 8)
    # 4x4 tiles
    tilemap_base = 0x9800
    row = 6
    col = 8
    start_addr = tilemap_base + (row * 32) + col
    print(f"Checking Tilemap at {hex(start_addr)}...")
    
    tilemap_data = []
    for r in range(4):
        addr = start_addr + (r * 32)
        row_data = [pyboy.memory[addr + c] for c in range(4)]
        tilemap_data.append(row_data)
        print(f"Row {r}: {[hex(x) for x in row_data]}")

    # Check if tilemap contains expected tile IDs ($70-$7F)
    # We expect $70, $71, $72, $73 in first row, etc.
    expected_start = 0x70
    match = True
    for r in range(4):
        for c in range(4):
            expected = expected_start + (r * 4) + c
            if tilemap_data[r][c] != expected:
                match = False
    
    if match:
        print("SUCCESS: Tilemap contains correct QR tile IDs ($70-$7F).")
    else:
        print("FAILURE: Tilemap does not match expected QR tile IDs.")

    # Print PC to diagnose hang
    # pc = pyboy.cpu.pc
    # print(f"Final PC: {hex(pc)}")
    # print(f"PyBoy attributes: {dir(pyboy)}")

    # Check QR Configuration Variables
    # wQRTileIDOffset: $C682
    # wQRDisplayRow: $C683
    # wQRDisplayCol: $C684
    
    tile_id_offset = pyboy.memory[0xC682]
    display_row = pyboy.memory[0xC683]
    display_col = pyboy.memory[0xC684]
    
    print(f"wQRTileIDOffset: {hex(tile_id_offset)} (Expected: 0x70)")
    print(f"wQRDisplayRow: {hex(display_row)} (Expected: 0x6)")
    print(f"wQRDisplayCol: {hex(display_col)} (Expected: 0x8)")

    # Debug Markers (enabled by QR_ENABLE_DEBUG_BUFFER)
    # $C790/$C791: matrix_bytes (high/low)
    # $C792/$C793: wQRMatrix address (high/low)
    # $D000-$D005: HL/BC before/after clear loop
    
    matrix_bytes_hi = pyboy.memory[0xC790]
    matrix_bytes_lo = pyboy.memory[0xC791]
    matrix_bytes = (matrix_bytes_hi << 8) | matrix_bytes_lo
    print(f"DEBUG: matrix_bytes = {hex(matrix_bytes)} (Expected: 0x6A)")

    matrix_addr_hi = pyboy.memory[0xC792]
    matrix_addr_lo = pyboy.memory[0xC793]
    matrix_addr = (matrix_addr_hi << 8) | matrix_addr_lo
    print(f"DEBUG: wQRMatrix addr = {hex(matrix_addr)} (Expected: ~0xC5D7)")

    hl_before_hi = pyboy.memory[0xD000]
    hl_before_lo = pyboy.memory[0xD001]
    hl_before = (hl_before_hi << 8) | hl_before_lo
    print(f"DEBUG: HL before clear = {hex(hl_before)}")

    bc_before_hi = pyboy.memory[0xD002]
    bc_before_lo = pyboy.memory[0xD003]
    bc_before = (bc_before_hi << 8) | bc_before_lo
    print(f"DEBUG: BC before clear = {hex(bc_before)}")
    
    
    # Check wQRVRAMTileBase ($C680/$C681)
    vram_base_lo = pyboy.memory[0xC680]
    vram_base_hi = pyboy.memory[0xC681]
    vram_base = (vram_base_hi << 8) | vram_base_lo
    print(f"wQRVRAMTileBase: {hex(vram_base)} (Expected: 0x8700)")

    
    # Check if PC is in the wait loop of DisplayIntroQR
    # We'd need the symbol file to be sure, but we can guess or check range.
    # DisplayIntroQR is in ROMX.
    
    pyboy.stop()
    print("Test Complete.")

if __name__ == "__main__":
    test_qr_intro()
