#!/usr/bin/env python3
"""
Decode GetModuleAddress trace buffer from emulator memory.

The trace buffer at $D100 contains 10 entries, each 8 bytes:
- Byte 0: row
- Byte 1: col
- Byte 2: bit_index high
- Byte 3: bit_index low
- Byte 4: byte_offset
- Byte 5: bit_mask
- Byte 6: address high
- Byte 7: address low
"""

import sys


def calculate_expected(row, col, matrix_base=0xC686):
    """Python reference implementation."""
    bit_index = row * 29 + col
    byte_offset = bit_index // 8
    bit_position = bit_index % 8
    bit_masks = [0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01]
    bit_mask = bit_masks[bit_position]
    address = matrix_base + byte_offset
    return bit_index, byte_offset, bit_mask, address


def decode_trace(trace_bytes):
    """Decode trace buffer and compare with expected values."""
    print("GetModuleAddress Trace Analysis")
    print("=" * 100)
    print(f"{'#':>2} | {'Row':>3} {'Col':>3} | {'BitIdx':>6} {'ByteOff':>7} {'Mask':>5} {'Addr':>7} | {'Exp BitIdx':>10} {'Exp Byte':>8} {'Exp Mask':>8} {'Exp Addr':>9} | Match")
    print("-" * 100)

    errors = []

    for i in range(10):
        offset = i * 8
        if offset + 8 > len(trace_bytes):
            break

        entry = trace_bytes[offset:offset+8]

        # Parse entry
        row = entry[0]
        col = entry[1]
        bit_index_asm = (entry[2] << 8) | entry[3]
        byte_offset_asm = entry[4]
        bit_mask_asm = entry[5]
        addr_asm = (entry[6] << 8) | entry[7]

        # Calculate expected
        bit_index_exp, byte_offset_exp, bit_mask_exp, addr_exp = calculate_expected(row, col)

        # Check if entry is zero (not captured)
        if all(b == 0 for b in entry):
            print(f"{i:2d} | {row:3d} {col:3d} | (entry not captured)")
            continue

        # Compare
        match = (
            bit_index_asm == bit_index_exp and
            byte_offset_asm == byte_offset_exp and
            bit_mask_asm == bit_mask_exp and
            addr_asm == addr_exp
        )

        status = "✓" if match else "✗ ERROR"

        print(f"{i:2d} | {row:3d} {col:3d} | "
              f"{bit_index_asm:6d} {byte_offset_asm:7d} {hex(bit_mask_asm):>5s} {hex(addr_asm):>7s} | "
              f"{bit_index_exp:10d} {byte_offset_exp:8d} {hex(bit_mask_exp):>8s} {hex(addr_exp):>9s} | "
              f"{status}")

        if not match:
            errors.append({
                'index': i,
                'row': row,
                'col': col,
                'asm': (bit_index_asm, byte_offset_asm, bit_mask_asm, addr_asm),
                'expected': (bit_index_exp, byte_offset_exp, bit_mask_exp, addr_exp)
            })

    print("=" * 100)

    if errors:
        print(f"\n{len(errors)} ERROR(S) FOUND:")
        for err in errors:
            print(f"\nEntry {err['index']}: ({err['row']}, {err['col']})")
            print(f"  ASM:      bit_idx={err['asm'][0]}, byte={err['asm'][1]}, mask={hex(err['asm'][2])}, addr={hex(err['asm'][3])}")
            print(f"  Expected: bit_idx={err['expected'][0]}, byte={err['expected'][1]}, mask={hex(err['expected'][2])}, addr={hex(err['expected'][3])}")

            # Diagnose specific issues
            if err['asm'][0] != err['expected'][0]:
                print(f"  → bit_index calculation error: got {err['asm'][0]}, expected {err['expected'][0]}")
            if err['asm'][1] != err['expected'][1]:
                print(f"  → byte_offset calculation error: got {err['asm'][1]}, expected {err['expected'][1]}")
            if err['asm'][2] != err['expected'][2]:
                print(f"  → bit_mask lookup error: got {hex(err['asm'][2])}, expected {hex(err['expected'][2])}")
            if err['asm'][3] != err['expected'][3]:
                print(f"  → address calculation error: got {hex(err['asm'][3])}, expected {hex(err['expected'][3])}")

        return False
    else:
        print("\n✓ All captured entries match expected values!")
        return True


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 qr_decode_get_module_address_trace.py <trace_hex_file>")
        print("   or: python3 qr_decode_get_module_address_trace.py --stdin")
        print("\nTrace file format: 80 hex bytes (10 entries × 8 bytes)")
        sys.exit(1)

    if sys.argv[1] == "--stdin":
        # Read from stdin
        hex_str = sys.stdin.read().strip()
    else:
        # Read from file
        with open(sys.argv[1], 'r') as f:
            hex_str = f.read().strip()

    # Parse hex string (support with or without spaces)
    hex_str = hex_str.replace(' ', '').replace('\n', '')

    if len(hex_str) != 160:  # 80 bytes = 160 hex chars
        print(f"Warning: Expected 160 hex chars, got {len(hex_str)}")
        print("Padding with zeros...")
        hex_str = hex_str.ljust(160, '0')

    trace_bytes = bytes.fromhex(hex_str)

    success = decode_trace(trace_bytes)
    sys.exit(0 if success else 1)
