#!/usr/bin/env python3
"""
Analyze QR Bitstream Alignment

Compares the ASM bitstream (byte index, bit position, bit value) against
the Python reference to detect if the bitstream ever drifts out of sync.

This will identify if the 73% accuracy issue is due to bitstream misalignment
(IsModuleReserved false negatives causing bit skips) or module writing bugs.
"""

import sys
sys.path.insert(0, '.')

from tests.qr.gb_harness import GameBoyTestHarness
from tools.qr_version_metadata import DEFAULT_VERSION_ID, get_version
from tests.qr.test_alphanumeric import AlphanumericEncoder
from tests.qr.test_ecc import QRReedSolomon


def read_16bit_counter(harness, address):
    """Read a 16-bit little-endian counter from memory"""
    low = harness.read_memory(address, 1)[0]
    high = harness.read_memory(address + 1, 1)[0]
    return (high << 8) | low


def read_bitstream_log(harness):
    """Read the bitstream log buffer from emulator memory"""
    # Read entry count
    entry_count = read_16bit_counter(harness, 0xD900)

    print(f"   Bitstream log entries: {entry_count}")

    # Read buffer (3 bytes per entry: byte_index, bit_position, bit_value)
    buffer_size = entry_count * 3
    buffer = harness.read_memory(0xDA00, buffer_size)

    # Parse into list of (byte_index, bit_position, bit_value) tuples
    entries = []
    for i in range(entry_count):
        offset = i * 3
        byte_idx = buffer[offset]
        bit_pos = buffer[offset + 1]
        bit_val = buffer[offset + 2]
        entries.append((byte_idx, bit_pos, bit_val))

    return entries


def generate_python_bitstream(url):
    """Generate expected bitstream from Python reference"""
    # Get version metadata
    version_meta = get_version(DEFAULT_VERSION_ID)

    # Encode URL
    encoder = AlphanumericEncoder(data_capacity=version_meta.data_codewords)
    data = encoder.encode(url)

    # Generate ECC
    rs = QRReedSolomon(ecc_symbols=version_meta.ecc_codewords)
    ecc = rs.generate_ecc(data)

    # Combine codewords
    codewords = data + ecc

    print(f"   Codewords: {len(data)} data + {len(ecc)} ECC = {len(codewords)} total")

    # Extract bit sequence (MSB first, matching ASM bit order)
    bits = []
    bit_masks = [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]

    for byte_idx, byte_val in enumerate(codewords):
        for bit_mask in bit_masks:
            bit_value = 1 if (byte_val & bit_mask) else 0
            bits.append((byte_idx, bit_mask, bit_value))

    return bits


def analyze_bitstream_alignment(rom_path="qr_test_v3.gbc"):
    """Run ROM and analyze bitstream alignment"""

    print("=" * 70)
    print(" QR BITSTREAM ALIGNMENT ANALYSIS")
    print("=" * 70)

    # Test URL (must match qr_test_v3.gbc ROM)
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"

    # Generate Python reference bitstream
    print("\n[1/3] Generating Python reference bitstream...")
    python_bitstream = generate_python_bitstream(url)
    print(f"   Total bits: {len(python_bitstream)}")

    # Run ASM and read log
    print(f"\n[2/3] Running ASM implementation ({rom_path})...")
    with GameBoyTestHarness(rom_path, headless=True) as harness:
        wait_frames = 6000
        print(f"   Running for {wait_frames} frames (~{wait_frames//60}s)...")
        harness.tick(wait_frames)

        asm_bitstream = read_bitstream_log(harness)
        print("   ✓ Bitstream log read from emulator")

    # Compare bitstreams
    print(f"\n[3/3] Comparing ASM vs Python bitstream...")

    min_len = min(len(asm_bitstream), len(python_bitstream))
    print(f"   Comparing first {min_len} placements...")

    first_byte_drift = None
    first_bit_drift = None
    first_value_mismatch = None
    mismatches = []

    for i in range(min_len):
        asm_byte, asm_bit_mask, asm_value = asm_bitstream[i]
        py_byte, py_bit_mask, py_value = python_bitstream[i]

        byte_match = asm_byte == py_byte
        bit_match = asm_bit_mask == py_bit_mask
        value_match = asm_value == py_value

        if not byte_match or not bit_match or not value_match:
            mismatches.append({
                'placement': i,
                'asm': asm_bitstream[i],
                'python': python_bitstream[i],
                'byte_match': byte_match,
                'bit_match': bit_match,
                'value_match': value_match
            })

            if not byte_match and first_byte_drift is None:
                first_byte_drift = i
            if not bit_match and first_bit_drift is None:
                first_bit_drift = i
            if not value_match and first_value_mismatch is None:
                first_value_mismatch = i

    # Display results
    print("\n" + "=" * 70)
    print(" COMPARISON RESULTS")
    print("=" * 70)

    if len(mismatches) == 0:
        print("\n🎉 PERFECT BITSTREAM ALIGNMENT!")
        print("✅ All byte indices match")
        print("✅ All bit positions match")
        print("✅ All bit values match")
        print("\n→ Bitstream fetch/advance logic is correct")
        print("→ IsModuleReserved is not causing bitstream drift")
        print("→ Bug must be in SetModuleDark/SetModuleLight or mask application")
        return True

    # Analyze mismatches
    print(f"\n❌ BITSTREAM MISALIGNMENT DETECTED")
    print(f"   Total mismatches: {len(mismatches)} out of {min_len} placements")
    print(f"   Accuracy: {(min_len - len(mismatches)) / min_len * 100:.1f}%")

    if first_byte_drift is not None:
        print(f"\n⚠️  BYTE INDEX DRIFT at placement {first_byte_drift}")
        m = mismatches[[m['placement'] for m in mismatches].index(first_byte_drift)]
        print(f"   ASM:    byte_index={m['asm'][0]}, bit_mask=0x{m['asm'][1]:02X}, value={m['asm'][2]}")
        print(f"   Python: byte_index={m['python'][0]}, bit_mask=0x{m['python'][1]:02X}, value={m['python'][2]}")
        print(f"   → Bitstream skipped or consumed extra byte before placement {first_byte_drift}")

    elif first_bit_drift is not None:
        print(f"\n⚠️  BIT POSITION DRIFT at placement {first_bit_drift}")
        m = mismatches[[m['placement'] for m in mismatches].index(first_bit_drift)]
        print(f"   ASM:    byte_index={m['asm'][0]}, bit_mask=0x{m['asm'][1]:02X}, value={m['asm'][2]}")
        print(f"   Python: byte_index={m['python'][0]}, bit_mask=0x{m['python'][1]:02X}, value={m['python'][2]}")
        print(f"   → Bit advance logic error (srl instruction or mask reset)")

    elif first_value_mismatch is not None:
        print(f"\n⚠️  BIT VALUE MISMATCH (but positions aligned) at placement {first_value_mismatch}")
        m = mismatches[[m['placement'] for m in mismatches].index(first_value_mismatch)]
        print(f"   ASM:    byte_index={m['asm'][0]}, bit_mask=0x{m['asm'][1]:02X}, value={m['asm'][2]}")
        print(f"   Python: byte_index={m['python'][0]}, bit_mask=0x{m['python'][1]:02X}, value={m['python'][2]}")
        print(f"   → Byte/bit positions match, but bit extraction is wrong")
        print(f"   → Check wQRCurrentByte loading or AND operation")

    # Show first 10 mismatches
    print(f"\n   First 10 mismatches:")
    for m in mismatches[:10]:
        asm_byte, asm_bit, asm_val = m['asm']
        py_byte, py_bit, py_val = m['python']
        status = []
        if not m['byte_match']: status.append(f"byte: {asm_byte}≠{py_byte}")
        if not m['bit_match']: status.append(f"bit: 0x{asm_bit:02X}≠0x{py_bit:02X}")
        if not m['value_match']: status.append(f"val: {asm_val}≠{py_val}")
        print(f"     [{m['placement']:3d}] {', '.join(status)}")

    # Diagnostic guidance
    print("\n" + "=" * 70)
    print(" DIAGNOSTIC GUIDANCE")
    print("=" * 70)

    if first_byte_drift is not None:
        print("\n→ Byte index drift indicates IsModuleReserved false negative")
        print("→ A reserved module was treated as data, consuming an extra bit")
        print("→ Check coordinate where drift started (use zone validator)")

    elif first_bit_drift is not None:
        print("\n→ Bit position drift indicates bit advance bug")
        print("→ Check .advance_bitstream logic (lines 398-423 in qr_matrix_data.asm)")
        print("→ Verify: srl instruction, wQRBitPosition reset, .fetch_next_byte")

    else:
        print("\n→ Value mismatches with correct positions suggest:")
        print("→ wQRCurrentByte not loaded correctly from wQRCodewords")
        print("→ OR: byte extraction logic (AND operation) is wrong")

    print("\n" + "=" * 70)

    return False


if __name__ == "__main__":
    success = analyze_bitstream_alignment()
    sys.exit(0 if success else 1)
