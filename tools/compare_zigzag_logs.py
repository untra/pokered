#!/usr/bin/env python3
"""
Compare ASM zigzag log against Python reference.

Reads both log files and compares them entry-by-entry to identify
where the zigzag traversal diverges (if at all).
"""

import sys
from pathlib import Path

# Paths
project_root = Path(__file__).parent.parent
python_log = project_root / 'test_output' / 'python_zigzag_log.txt'
asm_log = project_root / 'test_output' / 'asm_zigzag_log.txt'

def parse_log(log_path):
    """Parse a zigzag log file"""
    entries = []
    with open(log_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('=') or line.startswith('Python') or line.startswith('ASM') or line.startswith('Version') or line.startswith('Codewords') or line.startswith('Total') or line.startswith('Format') or line.startswith('ROM') or line.startswith('Frames') or line.startswith('Index'):
                continue
            if line.startswith('-'):
                continue

            parts = line.split()
            if len(parts) >= 4:
                try:
                    index = int(parts[0])
                    row = int(parts[1])
                    col = int(parts[2])
                    bit = int(parts[3])
                    entries.append({'index': index, 'row': row, 'col': col, 'bit': bit})
                except ValueError:
                    continue

    return entries

def main():
    if not python_log.exists():
        print(f"ERROR: Python log not found: {python_log}")
        print("Run: python3 tools/generate_python_zigzag_log.py")
        sys.exit(1)

    if not asm_log.exists():
        print(f"ERROR: ASM log not found: {asm_log}")
        print("Run: python3 tools/extract_asm_zigzag_log.py")
        sys.exit(1)

    print("Comparing zigzag traversal logs...")
    print(f"Python reference: {python_log}")
    print(f"ASM output:       {asm_log}")
    print()

    # Parse logs
    python_entries = parse_log(python_log)
    asm_entries = parse_log(asm_log)

    print(f"Python entries: {len(python_entries)}")
    print(f"ASM entries:    {len(asm_entries)}")
    print()

    # Compare entry-by-entry
    mismatches = []
    for i in range(min(len(python_entries), len(asm_entries))):
        py = python_entries[i]
        asm = asm_entries[i]

        if py['row'] != asm['row'] or py['col'] != asm['col'] or py['bit'] != asm['bit']:
            mismatches.append({
                'index': i,
                'python': py,
                'asm': asm
            })

    if len(mismatches) == 0:
        print("✅ PERFECT MATCH!")
        print(f"   All {len(python_entries)} entries match exactly!")
        print()
        print("   Zigzag traversal is CORRECT!")
        print("   The 67-byte error must be elsewhere (e.g., bit extraction, packing)")
        return 0
    else:
        print(f"❌ MISMATCH FOUND!")
        print(f"   {len(mismatches)} out of {len(python_entries)} entries differ")
        print()

        print("First 10 mismatches:")
        print("-" * 70)
        for m in mismatches[:10]:
            i = m['index']
            py = m['python']
            asm = m['asm']

            print(f"Entry {i}:")
            print(f"  Python: row={py['row']:2d} col={py['col']:2d} bit={py['bit']}")
            print(f"  ASM:    row={asm['row']:2d} col={asm['col']:2d} bit={asm['bit']}")

            # Identify what's wrong
            issues = []
            if py['row'] != asm['row']:
                issues.append(f"row off by {asm['row'] - py['row']}")
            if py['col'] != asm['col']:
                issues.append(f"col off by {asm['col'] - py['col']}")
            if py['bit'] != asm['bit']:
                issues.append(f"bit differs ({py['bit']} vs {asm['bit']})")

            print(f"  Issue: {', '.join(issues)}")
            print()

        if len(mismatches) > 10:
            print(f"... and {len(mismatches) - 10} more mismatches")

        print()
        print("🔍 Diagnosis:")
        first_mismatch = mismatches[0]['index']
        print(f"   First mismatch at entry {first_mismatch}")

        if first_mismatch == 0:
            print("   → Bug at very first placement - check initialization")
        elif first_mismatch < 10:
            print("   → Bug in first column pair - check starting position")
        else:
            print("   → Bug appears after several placements - check direction flip or column advance")

        return 1

if __name__ == '__main__':
    sys.exit(main())
