#!/usr/bin/env python3
"""
QR Zigzag Bug Analyzer

Analyzes the zigzag traversal bug by parsing test output and identifying
exactly where BC register corruption occurs.

Usage:
    python3 tools/qr_zigzag_analyzer.py
"""

import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple, Optional

project_root = Path(__file__).parent.parent


class Colors:
    """ANSI color codes"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def print_section(title: str):
    """Print section header"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*80}")
    print(f"{title}")
    print(f"{'='*80}{Colors.ENDC}\n")


def parse_test_output() -> Dict:
    """Parse the test output from recent run"""
    # Try to run the test and capture output
    import subprocess

    result = subprocess.run(
        ["python3", "-m", "pytest",
         "tests/qr/test_debug_trace.py::test_zigzag_debug_trace",
         "-v", "-s"],
        cwd=project_root,
        capture_output=True,
        text=True
    )

    output = result.stdout + "\n" + result.stderr

    data = {
        "python_placements": [],
        "asm_placements": [],
        "bc_timeline": [],
        "is_reserved_calls": [],
        "debug_values": {},
    }

    # Parse sections
    lines = output.split('\n')

    # Find Python reference placements
    py_start = None
    for i, line in enumerate(lines):
        if "=== Python Reference" in line:
            py_start = i + 1
            break

    if py_start:
        for i in range(py_start, min(py_start + 30, len(lines))):
            line = lines[i]
            if line.startswith("==="):
                break
            match = re.match(r'\s*(\d+):\s*\((\d+),\s*(\d+)\)', line)
            if match:
                idx, row, col = map(int, match.groups())
                data["python_placements"].append((idx, row, col))

    # Find ASM actual placements
    asm_start = None
    for i, line in enumerate(lines):
        if "=== ASM Actual" in line:
            asm_start = i + 1
            break

    if asm_start:
        for i in range(asm_start, min(asm_start + 30, len(lines))):
            line = lines[i]
            if line.startswith("==="):
                break
            match = re.match(r'\s*(\d+):\s*\(\s*(\d+),\s*(\d+)\)', line)
            if match:
                idx, row, col = map(int, match.groups())
                data["asm_placements"].append((idx, row, col))

    # Find BC register tracking
    bc_section_start = None
    for i, line in enumerate(lines):
        if "=== BC Register Debugging ===" in line:
            bc_section_start = i + 1
            break

    if bc_section_start:
        for i in range(bc_section_start, min(bc_section_start + 50, len(lines))):
            line = lines[i]
            if line.startswith("==="):
                break
            if "BC at" in line or "BC before" in line or "BC after" in line or "BC immediately" in line or "BC in" in line:
                # Extract location and coordinates
                parts = line.split(":")
                if len(parts) >= 2:
                    location = parts[0].strip()
                    value_part = parts[1].strip()

                    # Extract (row, col) pattern
                    match = re.search(r'\((\d+),\s*(\d+)\)', value_part)
                    if match:
                        row, col = map(int, match.groups())
                        data["bc_timeline"].append((location, row, col))

    # Find IsModuleReserved calls
    is_reserved_start = None
    for i, line in enumerate(lines):
        if "=== First 10 IsModuleReserved" in line:
            is_reserved_start = i + 2  # Skip header line
            break

    if is_reserved_start:
        for i in range(is_reserved_start, min(is_reserved_start + 15, len(lines))):
            line = lines[i]
            if line.startswith("==="):
                break
            # Format: "Call 0: (102,67) → FREE"
            match = re.match(r'Call\s+(\d+):\s*\((\d+),\s*(\d+)\)\s*→\s*(\w+)', line)
            if match:
                call_idx, row, col, result = match.groups()
                data["is_reserved_calls"].append((int(call_idx), int(row), int(col), result == "FREE"))

    # Extract debug values
    for line in lines:
        # Initial column
        match = re.search(r'Initial column \(c\):\s*(\d+)', line)
        if match:
            data["debug_values"]["initial_column"] = int(match.group(1))

        # Initial direction
        match = re.search(r'Initial direction flag:\s*(\d+)', line)
        if match:
            data["debug_values"]["initial_direction"] = int(match.group(1))

        # wQRPairCount
        match = re.search(r'wQRPairCount.*:\s*(\d+)', line)
        if match:
            data["debug_values"]["pair_count"] = int(match.group(1))

    return data


def analyze_bc_corruption(data: Dict):
    """Analyze where BC corruption occurs"""
    print_section("BC Register Corruption Timeline")

    timeline = data.get("bc_timeline", [])

    if not timeline:
        print(f"{Colors.FAIL}No BC timeline data found{Colors.ENDC}")
        return

    print(f"{'Location':<55} {'B (row)':<10} {'C (col)':<10} {'Status'}")
    print("-" * 85)

    expected_bc = (28, 28)
    corruption_point = None
    last_good = None

    for location, row, col in timeline:
        is_correct = (row, col) == expected_bc
        status_icon = f"{Colors.OKGREEN}✓{Colors.ENDC}" if is_correct else f"{Colors.FAIL}✗{Colors.ENDC}"

        print(f"{location:<55} {row:<10} {col:<10} {status_icon}")

        if is_correct:
            last_good = location
        elif corruption_point is None:
            corruption_point = location

    print()

    if corruption_point:
        print(f"{Colors.FAIL}{Colors.BOLD}CORRUPTION DETECTED!{Colors.ENDC}\n")
        print(f"Last good checkpoint: {Colors.OKGREEN}{last_good or 'NONE'}{Colors.ENDC}")
        print(f"First corruption at:  {Colors.FAIL}{corruption_point}{Colors.ENDC}")

        # Determine where the bug is
        if "entry (callee)" in corruption_point:
            print(f"\n{Colors.BOLD}DIAGNOSIS: Bug is in the CALLER{Colors.ENDC}")
            print("BC is already corrupted when try_place_bit is called.")
            print("The bug is in qr_matrix_data.asm, BEFORE the call to try_place_bit.")
            print()
            print("Likely locations:")
            print("  • Initial row calculation (lines ~250-280)")
            print("  • Register loading before try_place_bit call (lines ~300-400)")
        else:
            print(f"\n{Colors.BOLD}DIAGNOSIS: Bug is INSIDE try_place_bit{Colors.ENDC}")
            print("BC was correct at entry but corrupted during execution.")
            print()
            print("Check for:")
            print("  • Stack imbalance")
            print("  • Register spills to BC")
            print("  • Corrupted push/pop sequences")
    else:
        print(f"{Colors.OKGREEN}No BC corruption detected (all values correct){Colors.ENDC}")


def analyze_is_reserved_calls(data: Dict):
    """Analyze IsModuleReserved call pattern"""
    print_section("IsModuleReserved Call Pattern")

    calls = data.get("is_reserved_calls", [])

    if not calls:
        print(f"{Colors.FAIL}No IsModuleReserved call data found{Colors.ENDC}")
        return

    print(f"{'Call':<6} {'Row':<6} {'Col':<6} {'Valid?':<10} {'Result'}")
    print("-" * 50)

    invalid_count = 0
    for call_idx, row, col, is_free in calls[:10]:
        is_valid = row <= 28 and col <= 28
        valid_icon = f"{Colors.OKGREEN}✓{Colors.ENDC}" if is_valid else f"{Colors.FAIL}✗{Colors.ENDC}"
        result = "FREE" if is_free else "RESERVED"

        print(f"{call_idx:<6} {row:<6} {col:<6} {valid_icon:<20} {result}")

        if not is_valid:
            invalid_count += 1

    print()

    if invalid_count > 0:
        print(f"{Colors.FAIL}{Colors.BOLD}INVALID COORDINATES: {invalid_count}/10 calls have out-of-bounds coords{Colors.ENDC}")
        print()
        print("This proves BC is corrupted BEFORE IsModuleReserved is called.")
        print("The bug is NOT in IsModuleReserved itself.")
    else:
        print(f"{Colors.OKGREEN}All coordinates are valid (0-28){Colors.ENDC}")


def analyze_placement_offset(data: Dict):
    """Analyze the offset pattern in placements"""
    print_section("Placement Offset Analysis")

    python = data.get("python_placements", [])
    asm = data.get("asm_placements", [])

    if not python or not asm:
        print(f"{Colors.FAIL}Incomplete placement data{Colors.ENDC}")
        return

    # Analyze first placement offset
    p_first = python[0]
    a_first = asm[0]

    row_offset = a_first[1] - p_first[1]
    col_offset = a_first[2] - p_first[2]

    print(f"Expected first placement: ({p_first[1]}, {p_first[2]})")
    print(f"Actual first placement:   ({a_first[1]}, {a_first[2]})")
    print()
    print(f"Row offset: {Colors.FAIL}{row_offset:+d}{Colors.ENDC} (ASM is {abs(row_offset)} rows {'above' if row_offset < 0 else 'below'} expected)")
    print(f"Col offset: {Colors.FAIL}{col_offset:+d}{Colors.ENDC} (ASM is {abs(col_offset)} columns {'left' if col_offset < 0 else 'right'} of expected)")
    print()

    # Check if offset is consistent
    consistent = True
    inconsistent_at = None

    for i in range(1, min(10, len(python), len(asm))):
        p = python[i]
        a = asm[i]

        if (a[1] - p[1]) != row_offset or (a[2] - p[2]) != col_offset:
            consistent = False
            inconsistent_at = i
            break

    if consistent:
        print(f"{Colors.OKGREEN}✓ Offset is CONSISTENT across first 10 placements{Colors.ENDC}")
        print()
        print("Diagnosis: This suggests a CONSTANT ERROR in the initial position calculation,")
        print("NOT ongoing corruption during traversal.")
        print()
        print("The bug is likely in:")
        print("  • Initial row calculation from column")
        print("  • Loading initial B/C registers")
        print("  • Off-by-one error in starting position")
    else:
        print(f"{Colors.FAIL}✗ Offset is INCONSISTENT (varies at index {inconsistent_at}){Colors.ENDC}")
        print()
        print("Diagnosis: This suggests ONGOING CORRUPTION during the zigzag traversal,")
        print("NOT just an initial calculation error.")


def generate_fix_recommendations(data: Dict):
    """Generate specific fix recommendations"""
    print_section("Fix Recommendations")

    timeline = data.get("bc_timeline", [])

    # Determine corruption point
    corruption_at_entry = False
    for location, row, col in timeline:
        if "entry (callee)" in location:
            if (row, col) != (28, 28):
                corruption_at_entry = True
            break

    if corruption_at_entry:
        print(f"{Colors.BOLD}1. Add instrumentation BEFORE try_place_bit call{Colors.ENDC}\n")
        print("Location: engine/qr/qr_matrix_data.asm")
        print("Add immediately before 'call try_place_bit':")
        print()
        print(f"{Colors.OKCYAN}")
        print("    ; DEBUG: Capture BC before try_place_bit")
        print("    ld a, b")
        print("    ld [wQRDebugBuffer + 0], a")
        print("    ld a, c")
        print("    ld [wQRDebugBuffer + 1], a")
        print(f"{Colors.ENDC}")
        print()
        print(f"{Colors.BOLD}2. Trace backwards to initial row calculation{Colors.ENDC}\n")
        print("Check these sections in qr_matrix_data.asm:")
        print("  • Line ~260: Initial row calculation from wQRPairCount")
        print("  • Line ~280: Loading B register with calculated row")
        print("  • Line ~300: .row_calculated section")
        print()
        print("Look for:")
        print("  • Incorrect subtraction (e.g., sub vs dec)")
        print("  • Off-by-one errors")
        print("  • Register confusion (using wrong register)")
        print()
        print(f"{Colors.BOLD}3. Check direction flag initialization{Colors.ENDC}\n")

        direction = data.get("debug_values", {}).get("initial_direction")
        if direction is not None:
            if direction == 0:
                print(f"  Direction flag: {Colors.FAIL}{direction} (should be 255 = ZIGZAG_UP){Colors.ENDC}")
                print("  BUG: Direction flag is 0 instead of 255!")
                print("  Fix: Check initialization in qr_matrix_data.asm")
            else:
                print(f"  Direction flag: {Colors.OKGREEN}{direction} (correct){Colors.ENDC}")
    else:
        print(f"{Colors.BOLD}1. Add instrumentation INSIDE try_place_bit{Colors.ENDC}\n")
        print("BC is correct at entry but corrupted during execution.")
        print("Add debug output at suspicious locations.")

    print()
    print(f"{Colors.BOLD}4. Review initial position formula{Colors.ENDC}\n")
    print("According to QR spec, zigzag should start at:")
    print("  • Column: size - 1 = 28")
    print("  • Row: size - 1 = 28 (for upward direction)")
    print()
    print("Check the formula used in ASM matches this.")


def main():
    print_section("QR Zigzag Bug Analyzer")

    print("Parsing test output...")
    data = parse_test_output()

    if not data.get("python_placements") and not data.get("asm_placements"):
        print(f"{Colors.FAIL}Failed to parse test output{Colors.ENDC}")
        print("Run: python3 -m pytest tests/qr/test_debug_trace.py::test_zigzag_debug_trace -v -s")
        return 1

    print(f"Parsed {len(data.get('python_placements', []))} Python placements")
    print(f"Parsed {len(data.get('asm_placements', []))} ASM placements")
    print(f"Parsed {len(data.get('bc_timeline', []))} BC tracking points")
    print(f"Parsed {len(data.get('is_reserved_calls', []))} IsModuleReserved calls")

    # Run analyses
    analyze_bc_corruption(data)
    analyze_is_reserved_calls(data)
    analyze_placement_offset(data)
    generate_fix_recommendations(data)

    print_section("Analysis Complete")

    print("Next steps:")
    print("1. Review the fix recommendations above")
    print("2. Add instrumentation to pinpoint exact location")
    print("3. Fix the bug in qr_matrix_data.asm")
    print("4. Re-run: make clean && make test-rom-v3 && python3 tools/qr_zigzag_analyzer.py")

    return 0


if __name__ == "__main__":
    sys.exit(main())
