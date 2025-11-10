#!/usr/bin/env python3
"""
Test GetModuleAddress calculation by running qr_test_rom_v3.gbc and extracting trace.
"""

import sys
import subprocess
import struct
from pathlib import Path

# Add parent directory to path for qr imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from pyboy import PyBoy


def extract_trace(rom_path, trace_addr=0xD100, trace_size=80):
    """Run ROM and extract GetModuleAddress trace buffer.

    Args:
        rom_path: Path to ROM file
        trace_addr: Address of trace buffer (default $D100)
        trace_size: Size of trace buffer in bytes (default 80 = 10 entries × 8 bytes)

    Returns:
        tuple: (trace_bytes, pyboy_instance)
    """
    pyboy = PyBoy(rom_path, window="null")

    # Run for enough frames to complete QR generation
    # QR generation takes ~2-3 seconds, at 60 FPS that's ~120-180 frames
    # Run 300 frames to be safe
    for _ in range(300):
        pyboy.tick()

    # Extract trace buffer from memory
    trace_bytes = bytes([pyboy.memory[trace_addr + i] for i in range(trace_size)])

    return trace_bytes, pyboy


def main():
    """Build ROM, run it, extract trace, and analyze."""
    rom_path = Path(__file__).parent.parent / "qr_test_v3.gbc"

    if not rom_path.exists():
        print(f"ROM not found at {rom_path}")
        print("Building ROM...")
        result = subprocess.run(
            ["make", "test-rom-v3"],
            cwd=rom_path.parent,
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print("Build failed:")
            print(result.stdout)
            print(result.stderr)
            sys.exit(1)
        print("Build successful!")
        if not rom_path.exists():
            print(f"ERROR: ROM still not found after build at {rom_path}")
            sys.exit(1)

    print(f"Running ROM: {rom_path}")
    trace_bytes, pyboy = extract_trace(str(rom_path))

    print(f"\nExtracted {len(trace_bytes)} bytes from trace buffer at $D100")

    # Also check the marker at $D000
    marker_addr = 0xD000
    marker = pyboy.memory[marker_addr]
    print(f"Marker at $D000: {hex(marker)} (expected 0xAA if GetModuleAddress was called)")

    # Check QR test instrumentation markers
    print("\nChecking QR test instrumentation markers:")
    markers = {
        0xC600: ("Entry marker", 0xDD),
        0xC610: ("GenerateECC returned", 0xAA),
        0xC611: ("ECC passed", 0xEE),
        0xC612: ("Before GenerateQRMatrix", 0xDD),
        0xC613: ("After GenerateQRMatrix", 0xFF),
        0xC614: ("Matrix generation success", 0xCC),
        0xD010: ("Entered GenerateQRMatrix", 0xDE),
        0xD011: ("GetVersionWord returned", 0xAD),
    }

    for addr, (name, expected) in markers.items():
        val = pyboy.memory[addr]
        status = "✓" if val == expected else "✗"
        print(f"  ${addr:04x}: {hex(val):>5s} (expected {hex(expected):>5s}) {status} {name}")

    # Check SetModuleDark counter
    print("\nDebug counters:")
    # These are approximately at wQRMatrix + 106 + other buffers
    # Let me just check known locations from the test
    print(f"  SetModuleDark counter: {pyboy.memory[0xC600 + 0x10]}")  # Approximate

    # Check the debug counter
    counter_addr = 0xC000 + (0x686 + 106 + 32 + 16 + 12)  # Approximate wQRDebugGetModuleAddressCallCount
    # Actually, let me just scan for non-zero bytes
    print("\nFirst 50 non-zero bytes in $C000-$D200:")
    non_zero_count = 0
    for addr in range(0xC000, 0xD201):
        val = pyboy.memory[addr]
        if val != 0 and non_zero_count < 50:  # Show first 50 non-zero bytes
            print(f"  ${addr:04x}: {hex(val)}")
            non_zero_count += 1

    pyboy.stop()

    print("Trace (hex):")
    for i in range(0, len(trace_bytes), 16):
        chunk = trace_bytes[i:i+16]
        hex_str = ' '.join(f'{b:02x}' for b in chunk)
        ascii_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
        print(f"  {i:04x}: {hex_str:<48} {ascii_str}")

    # Write trace to temp file for decoder
    trace_file = Path("/tmp/qr_trace.hex")
    with open(trace_file, 'w') as f:
        f.write(trace_bytes.hex())

    print(f"\nTrace saved to {trace_file}")
    print("\nAnalyzing trace...")

    # Run decoder
    decoder_path = Path(__file__).parent / "qr_decode_get_module_address_trace.py"
    result = subprocess.run(
        ["python3", str(decoder_path), str(trace_file)],
        capture_output=True,
        text=True
    )

    print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)

    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
