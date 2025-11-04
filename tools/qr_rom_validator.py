#!/usr/bin/env python3
"""
Game Boy ROM Header Validator

This module validates Game Boy ROM headers according to the official specification.
It checks:
- Nintendo logo (48 bytes at $0104-$0133)
- Header checksum ($014D)
- Entry point ($0100-$0103)
- Cartridge type, ROM size, RAM size
- Title and other metadata

Usage:
    from qr_rom_validator import validate_rom_header, print_rom_validation_report

    results = validate_rom_header('pokered.gbc')
    if not results['valid']:
        print_rom_validation_report(results)
        sys.exit(1)

Returns:
    Dictionary with keys:
    - valid: bool - True if ROM passes all critical checks
    - errors: list - Critical errors that prevent ROM from loading
    - warnings: list - Non-critical issues
    - info: dict - ROM metadata (title, type, size, etc.)
"""

from pathlib import Path
from typing import Dict, List, Tuple, Optional


# Nintendo logo bytes (48 bytes at $0104-$0133)
NINTENDO_LOGO = bytes([
    0xCE, 0xED, 0x66, 0x66, 0xCC, 0x0D, 0x00, 0x0B,
    0x03, 0x73, 0x00, 0x83, 0x00, 0x0C, 0x00, 0x0D,
    0x00, 0x08, 0x11, 0x1F, 0x88, 0x89, 0x00, 0x0E,
    0xDC, 0xCC, 0x6E, 0xE6, 0xDD, 0xDD, 0xD9, 0x99,
    0xBB, 0xBB, 0x67, 0x63, 0x6E, 0x0E, 0xEC, 0xCC,
    0xDD, 0xDC, 0x99, 0x9F, 0xBB, 0xB9, 0x33, 0x3E,
])

# Cartridge type mapping ($0147)
CARTRIDGE_TYPES = {
    0x00: "ROM ONLY",
    0x01: "MBC1",
    0x02: "MBC1+RAM",
    0x03: "MBC1+RAM+BATTERY",
    0x05: "MBC2",
    0x06: "MBC2+BATTERY",
    0x08: "ROM+RAM",
    0x09: "ROM+RAM+BATTERY",
    0x0B: "MMM01",
    0x0C: "MMM01+RAM",
    0x0D: "MMM01+RAM+BATTERY",
    0x0F: "MBC3+TIMER+BATTERY",
    0x10: "MBC3+TIMER+RAM+BATTERY",
    0x11: "MBC3",
    0x12: "MBC3+RAM",
    0x13: "MBC3+RAM+BATTERY",
    0x19: "MBC5",
    0x1A: "MBC5+RAM",
    0x1B: "MBC5+RAM+BATTERY",
    0x1C: "MBC5+RUMBLE",
    0x1D: "MBC5+RUMBLE+RAM",
    0x1E: "MBC5+RUMBLE+RAM+BATTERY",
}

# ROM size mapping ($0148)
ROM_SIZES = {
    0x00: (32 * 1024, 2),    # 32KB, 2 banks
    0x01: (64 * 1024, 4),    # 64KB, 4 banks
    0x02: (128 * 1024, 8),   # 128KB, 8 banks
    0x03: (256 * 1024, 16),  # 256KB, 16 banks
    0x04: (512 * 1024, 32),  # 512KB, 32 banks
    0x05: (1024 * 1024, 64), # 1MB, 64 banks
    0x06: (2048 * 1024, 128), # 2MB, 128 banks
    0x07: (4096 * 1024, 256), # 4MB, 256 banks
    0x08: (8192 * 1024, 512), # 8MB, 512 banks
}

# RAM size mapping ($0149)
RAM_SIZES = {
    0x00: (0, "No RAM"),
    0x01: (2 * 1024, "2KB"),
    0x02: (8 * 1024, "8KB"),
    0x03: (32 * 1024, "32KB (4 banks of 8KB)"),
    0x04: (128 * 1024, "128KB (16 banks of 8KB)"),
    0x05: (64 * 1024, "64KB (8 banks of 8KB)"),
}


def validate_rom_header(rom_path: Path) -> Dict:
    """
    Validate Game Boy ROM header and return detailed results.

    Args:
        rom_path: Path to Game Boy ROM file (.gb or .gbc)

    Returns:
        Dictionary with validation results:
        {
            'valid': bool,
            'errors': [str, ...],
            'warnings': [str, ...],
            'info': {
                'title': str,
                'cartridge_type': str,
                'rom_size_bytes': int,
                'rom_banks': int,
                'ram_size_bytes': int,
                'ram_description': str,
                'entry_point': int,
                'header_checksum': int,
                'header_checksum_valid': bool,
                'global_checksum': int,
            }
        }
    """
    rom_path = Path(rom_path)

    errors = []
    warnings = []
    info = {}

    # Check file exists
    if not rom_path.exists():
        return {
            'valid': False,
            'errors': [f"File not found: {rom_path}"],
            'warnings': [],
            'info': {}
        }

    # Read ROM file
    try:
        with open(rom_path, 'rb') as f:
            rom_data = f.read()
    except Exception as e:
        return {
            'valid': False,
            'errors': [f"Failed to read ROM: {e}"],
            'warnings': [],
            'info': {}
        }

    # Check minimum size (32KB)
    if len(rom_data) < 0x8000:
        errors.append(f"ROM too small: {len(rom_data)} bytes (minimum 32KB)")
        return {'valid': False, 'errors': errors, 'warnings': warnings, 'info': info}

    # Validate entry point ($0100-$0103)
    entry_bytes = rom_data[0x0100:0x0104]
    info['entry_point'] = int.from_bytes(entry_bytes[2:4], 'little') if len(entry_bytes) >= 4 else 0

    # Common entry points: NOP; JP $0150 (00 C3 50 01)
    if entry_bytes[0] != 0x00 or entry_bytes[1] != 0xC3:
        warnings.append(f"Unusual entry point: {entry_bytes.hex().upper()} (expected 00 C3 50 01)")

    # Validate Nintendo logo ($0104-$0133)
    logo = rom_data[0x0104:0x0134]
    if logo != NINTENDO_LOGO:
        errors.append("Nintendo logo mismatch - ROM will not boot on real hardware or emulators")

    # Extract title ($0134-$0143)
    title_bytes = rom_data[0x0134:0x0144]
    # Find null terminator or end
    null_idx = title_bytes.find(0)
    if null_idx != -1:
        title_bytes = title_bytes[:null_idx]
    try:
        info['title'] = title_bytes.decode('ascii').strip()
    except:
        info['title'] = title_bytes.hex()

    # Cartridge type ($0147)
    cart_type_byte = rom_data[0x0147]
    info['cartridge_type'] = CARTRIDGE_TYPES.get(cart_type_byte, f"Unknown (0x{cart_type_byte:02X})")

    if cart_type_byte not in CARTRIDGE_TYPES:
        warnings.append(f"Unknown cartridge type: 0x{cart_type_byte:02X}")

    # ROM size ($0148)
    rom_size_byte = rom_data[0x0148]
    if rom_size_byte in ROM_SIZES:
        info['rom_size_bytes'], info['rom_banks'] = ROM_SIZES[rom_size_byte]
    else:
        errors.append(f"Invalid ROM size code: 0x{rom_size_byte:02X}")
        info['rom_size_bytes'] = 0
        info['rom_banks'] = 0

    # Check actual file size matches declared size
    if info.get('rom_size_bytes', 0) > 0:
        if len(rom_data) < info['rom_size_bytes']:
            warnings.append(
                f"File size ({len(rom_data)} bytes) smaller than declared "
                f"({info['rom_size_bytes']} bytes)"
            )
        elif len(rom_data) > info['rom_size_bytes']:
            # This is OK if it's padded
            padding_bytes = len(rom_data) - info['rom_size_bytes']
            info['padding_bytes'] = padding_bytes

    # RAM size ($0149)
    ram_size_byte = rom_data[0x0149]
    if ram_size_byte in RAM_SIZES:
        info['ram_size_bytes'], info['ram_description'] = RAM_SIZES[ram_size_byte]
    else:
        warnings.append(f"Unknown RAM size code: 0x{ram_size_byte:02X}")
        info['ram_size_bytes'] = 0
        info['ram_description'] = "Unknown"

    # Destination code ($014A)
    dest_code = rom_data[0x014A]
    info['destination'] = "Japanese" if dest_code == 0x00 else "Non-Japanese"

    # Old licensee code ($014B)
    info['old_licensee_code'] = f"0x{rom_data[0x014B]:02X}"

    # ROM version ($014C)
    info['rom_version'] = rom_data[0x014C]

    # Header checksum ($014D)
    info['header_checksum'] = rom_data[0x014D]

    # Calculate header checksum
    # Algorithm: x = 0; for i in $0134..$014C: x = x - rom[i] - 1
    checksum = 0
    for i in range(0x0134, 0x014D):
        checksum = (checksum - rom_data[i] - 1) & 0xFF

    info['header_checksum_calculated'] = checksum
    info['header_checksum_valid'] = (checksum == info['header_checksum'])

    if not info['header_checksum_valid']:
        errors.append(
            f"Header checksum mismatch: ROM has 0x{info['header_checksum']:02X}, "
            f"calculated 0x{checksum:02X}"
        )

    # Global checksum ($014E-$014F) - optional, not usually validated
    info['global_checksum'] = int.from_bytes(rom_data[0x014E:0x0150], 'big')

    # Overall validation
    valid = len(errors) == 0

    return {
        'valid': valid,
        'errors': errors,
        'warnings': warnings,
        'info': info
    }


def print_rom_validation_report(results: Dict) -> None:
    """
    Pretty-print ROM validation results.

    Args:
        results: Dictionary returned by validate_rom_header()
    """
    print("\n" + "=" * 70)
    print("ROM VALIDATION REPORT")
    print("=" * 70)

    # Overall status
    if results['valid']:
        print("✅ ROM is VALID")
    else:
        print("❌ ROM is INVALID")

    # Errors
    if results['errors']:
        print("\n🛑 ERRORS (Critical):")
        for error in results['errors']:
            print(f"  - {error}")

    # Warnings
    if results['warnings']:
        print("\n⚠️  WARNINGS (Non-critical):")
        for warning in results['warnings']:
            print(f"  - {warning}")

    # Info
    if results['info']:
        print("\nℹ️  ROM Information:")
        info = results['info']

        if 'title' in info:
            print(f"  Title: {info['title']}")

        if 'cartridge_type' in info:
            print(f"  Cartridge Type: {info['cartridge_type']}")

        if 'rom_size_bytes' in info and 'rom_banks' in info:
            size_kb = info['rom_size_bytes'] // 1024
            print(f"  ROM Size: {size_kb}KB ({info['rom_banks']} banks)")

        if 'ram_size_bytes' in info and 'ram_description' in info:
            print(f"  RAM: {info['ram_description']}")

        if 'destination' in info:
            print(f"  Destination: {info['destination']}")

        if 'rom_version' in info:
            print(f"  Version: {info['rom_version']}")

        if 'entry_point' in info:
            print(f"  Entry Point: $0100 → ${info['entry_point']:04X}")

        if 'header_checksum_valid' in info:
            checksum_status = "✓" if info['header_checksum_valid'] else "✗"
            print(
                f"  Header Checksum: ${info['header_checksum']:02X} "
                f"(calculated: ${info.get('header_checksum_calculated', 0):02X}) {checksum_status}"
            )

        if 'global_checksum' in info:
            print(f"  Global Checksum: ${info['global_checksum']:04X}")

        if 'padding_bytes' in info:
            print(f"  Padding: {info['padding_bytes']} bytes")

    print("=" * 70 + "\n")


def main():
    """Command-line interface for ROM validation."""
    import sys
    import argparse

    parser = argparse.ArgumentParser(description="Validate Game Boy ROM headers")
    parser.add_argument("rom", help="Path to ROM file (.gb or .gbc)")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")

    args = parser.parse_args()

    results = validate_rom_header(args.rom)

    if args.json:
        import json
        print(json.dumps(results, indent=2))
    else:
        print_rom_validation_report(results)

    # Exit with error code if invalid
    sys.exit(0 if results['valid'] else 1)


if __name__ == "__main__":
    main()
