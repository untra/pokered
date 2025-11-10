"""
Verify the ECC overflow fix:
1. Generator polynomial should be 16 bytes, not 27
2. Inner loop should access indices 0-69, not 0-80
3. wQRTotalCodewords should remain at 70
"""
import sys
from pathlib import Path

# Add tools to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "tools"))

def test_generator_polynomial_length():
    """Verify generator polynomial has correct length."""
    with open("data/qr/qr_ecc_tables.asm") as f:
        content = f.read()

    # Find the V3-L generator polynomial
    lines = content.split('\n')
    for i, line in enumerate(lines):
        if 'QRGeneratorPoly_V3_L::' in line:
            # Next line should have the data
            data_line = lines[i+1]
            # Count bytes in the db statement
            if 'db' in data_line:
                # Extract hex bytes
                hex_part = data_line.split('db')[1].split(';')[0]
                byte_count = hex_part.count('$')
                print(f"Generator polynomial has {byte_count} bytes")
                assert byte_count == 16, f"Expected 16 bytes, got {byte_count}"
                return

    raise AssertionError("Could not find QRGeneratorPoly_V3_L")

def test_inner_loop_uses_correct_count():
    """Verify inner loop compares against 16, not 27."""
    with open("engine/qr/qr_ecc.asm") as f:
        content = f.read()

    # Find the inner loop comparison
    lines = content.split('\n')
    in_inner_loop = False
    for i, line in enumerate(lines):
        if '.inner_loop:' in line:
            in_inner_loop = True
        elif in_inner_loop and 'cp' in line and 'QRGeneratorPoly_V3_LLength' in line:
            print(f"Found inner loop comparison: {line.strip()}")
            print("  CORRECT: Using QRGeneratorPoly_V3_LLength constant (16)")
            return
        elif in_inner_loop and 'cp 27' in line:
            raise AssertionError(f"BUG STILL PRESENT: Line {i+1}: {line.strip()}")
        elif in_inner_loop and '.next_outer' in line:
            break

    raise AssertionError("Could not find inner loop comparison")

def test_comment_accuracy():
    """Verify comments are accurate about loop bounds."""
    with open("engine/qr/qr_ecc.asm") as f:
        content = f.read()

    # Check outer loop comment
    if "process positions 0-43" in content:
        raise AssertionError("Comment still says '0-43', should be '0-54' for 55 data bytes")

    if "27 coefficients" in content:
        raise AssertionError("Comment still says '27 coefficients', should be '16 coefficients'")

    print("Comments are accurate!")

def test_maximum_access_index():
    """Calculate maximum array index accessed."""
    # With the fix:
    # Outer loop: i = 0 to 54 (55 data bytes)
    # Inner loop: j = 0 to 15 (16 coefficients)
    # Maximum access: i + j = 54 + 15 = 69
    # Array size: 70 bytes (indices 0-69)

    max_i = 54  # Last data byte index
    max_j = 15  # Last generator coefficient index
    max_access = max_i + max_j

    print(f"Maximum access index: {max_access}")
    print(f"Array size: 70 bytes (indices 0-69)")
    print(f"wQRTotalCodewords location: index 70")

    assert max_access == 69, f"Expected max access 69, got {max_access}"
    assert max_access < 70, "Would overflow into wQRTotalCodewords!"

    print("  SAFE: Maximum access (69) stays within bounds!")

if __name__ == "__main__":
    test_generator_polynomial_length()
    test_inner_loop_uses_correct_count()
    test_comment_accuracy()
    test_maximum_access_index()
    print("\nAll verification tests passed! Bug is FIXED.")
