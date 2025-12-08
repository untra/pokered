"""
Test V5 QR Matrix Generation vs Python Reference
"""

import pytest
from pathlib import Path
import sys

# Add parent directory to path to import reference implementation
sys.path.insert(0, str(Path(__file__).parent))

try:
    from pyboy import PyBoy
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False

# V5 Test ROM
ROM_PATH = Path(__file__).parent.parent.parent / "qr_test_v5.gbc"
SYM_PATH = ROM_PATH.with_suffix('.sym')

class GameBoyTestHarness:
    def __init__(self, rom_path):
        self.pyboy = PyBoy(str(rom_path), window="null")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.pyboy.stop()

    def tick(self, frames=1):
        for _ in range(frames):
            self.pyboy.tick()

    def read_memory(self, address, count=1):
        return bytes(self.pyboy.memory[address + i] for i in range(count))

def generate_python_reference_v5():
    """Generate V5 matrix using Python reference."""
    # Import necessary modules
    from test_asm_matrix_generation import matrix_to_bytes
    from tests.qr.test_alphanumeric import AlphanumericEncoder
    from tests.qr.test_ecc import QRReedSolomon
    from tests.qr.test_matrix import QRMatrixGenerator
    from tools.qr_version_metadata import get_version
    
    version_id = 5
    version_meta = get_version(version_id)
    url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"

    # Encode URL
    encoder = AlphanumericEncoder(data_capacity=version_meta.data_codewords, version_id=version_id)
    data = encoder.encode(url)

    # Generate ECC
    rs = QRReedSolomon(ecc_symbols=version_meta.ecc_codewords, version_id=version_id)
    ecc = rs.generate_ecc(data)

    # Combine
    codewords = data + ecc

    # Generate matrix
    gen = QRMatrixGenerator(version_meta=version_meta)
    matrix = gen.generate(codewords)
        
    return matrix, codewords

@pytest.mark.skipif(not PYBOY_AVAILABLE, reason="PyBoy not installed")
def test_v5_matrix_comparison():
    """Compare V5 ASM matrix with Python reference."""
    if not ROM_PATH.exists():
        pytest.skip(f"ROM not found: {ROM_PATH}")

    python_matrix, python_codewords = generate_python_reference_v5()
    
    with GameBoyTestHarness(ROM_PATH) as harness:
        # Wait for matrix generation (V5 might take longer)
        harness.tick(frames=300) # Increased wait time for V5
        
        # Load symbol for wQRMatrix
        symbols = {}
        if SYM_PATH.exists():
            with open(SYM_PATH) as f:
                for line in f:
                    if ':' in line:
                        parts = line.strip().split()
                        if len(parts) >= 2:
                            addr_str = parts[0].split(':')[1]
                            symbol = parts[1]
                            symbols[symbol] = int(addr_str, 16)
                            
        matrix_addr = symbols.get('wQRMatrix', 0xC0CD)
        codewords_addr = symbols.get('wQRCodewords', 0xC000)
        
        # Verify Codewords first
        asm_codewords = harness.read_memory(codewords_addr, len(python_codewords))
        codeword_mismatches = []
        for i in range(len(python_codewords)):
            if python_codewords[i] != asm_codewords[i]:
                codeword_mismatches.append((i, python_codewords[i], asm_codewords[i]))
                
        if codeword_mismatches:
             print(f"\nV5 Codeword Mismatches: {len(codeword_mismatches)}/{len(python_codewords)}")
             for i, (idx, py, asm) in enumerate(codeword_mismatches[:10]):
                 print(f"CW {idx}: Py={py:02X} Asm={asm:02X}")
             pytest.fail(f"V5 Codeword mismatch: {len(codeword_mismatches)} bytes")

        # Verify Matrix
        # V5 is 37x37. packed into bytes.
        # Matrix size in bytes: ceil(37*37/8) = ceil(1369/8) = 172 bytes
        matrix_size_bytes = 172
        asm_matrix_bytes = harness.read_memory(matrix_addr, matrix_size_bytes)
        
        # Convert ASM bytes to matrix list
        asm_matrix = []
        bit_index = 0
        size = 37
        mismatches = []
        
        for row in range(size):
            asm_row = []
            for col in range(size):
                byte_idx = bit_index // 8
                bit_offset = 7 - (bit_index % 8)
                if byte_idx < len(asm_matrix_bytes):
                    val = (asm_matrix_bytes[byte_idx] >> bit_offset) & 1
                    asm_bit = bool(val)
                else:
                    asm_bit = False
                
                py_bit = python_matrix[row][col]
                
                if asm_bit != py_bit:
                    mismatches.append((row, col))
                
                asm_row.append(asm_bit)
                bit_index += 1
            asm_matrix.append(asm_row)
            
        if mismatches:
            print(f"\nV5 Matrix Mismatches: {len(mismatches)}")
            print(f"First 20 mismatches: {mismatches[:20]}")
            
            # Check Format Info Zones specifically
            # V5 Copy 2: Vertical (36,8)..(30,8) and Horizontal (8,29)..(8,36)
            format_errors = [m for m in mismatches if (m[1] == 8 and m[0] >= 30) or (m[0] == 8 and m[1] >= 29)]
            if format_errors:
                print(f"Format Info Copy 2 Errors: {format_errors}")
            
            pytest.fail(f"V5 Matrix mismatch: {len(mismatches)} modules")
            
        print("\n✅ V5 Matrix (Codewords + Modules) Verified Successfully!")
