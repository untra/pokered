# Pokemon Red Debugging Tools

This directory contains debugging and diagnostic tools specific to the Pokemon Red disassembly project.

## Tools

### `diagnose_qr_startup.py`

Diagnoses startup crashes in pokered.gbc related to QR code generation.

**Features:**
- Parses pokered.sym to verify all QR function symbols are exported
- Checks for unresolved symbols that would cause crashes
- Steps through ROM startup with PyBoy emulator
- Monitors CPU registers and memory during execution
- Detects common crash patterns (infinite loops, invalid jumps, stack corruption)
- Generates timestamped diagnostic reports

**Usage:**
```bash
# Basic usage
python3 tools/pokered/diagnose_qr_startup.py

# With options
python3 tools/pokered/diagnose_qr_startup.py --verbose --steps 200000

# Save report to specific file
python3 tools/pokered/diagnose_qr_startup.py --output my_diagnostic.log
```

**Options:**
- `--verbose`: Enable detailed logging (shows register states every 10000 steps)
- `--steps N`: Maximum instruction steps before timeout (default: 100000)
- `--output FILE`: Save diagnostic report to FILE (default: auto-generated timestamped file)
- `--rom PATH`: Path to ROM file (default: pokered.gbc)
- `--sym PATH`: Path to symbol file (default: pokered.sym)

**Requirements:**
```bash
pip3 install pyboy
```

**Common Issues Detected:**

1. **Missing EXPORT declarations**
   - Symptom: Jump to $0000 or garbage address
   - Fix: Add `EXPORT FunctionName` after `SECTION` declaration

2. **Stack overflow**
   - Symptom: SP register corrupted
   - Fix: Reduce function call depth or increase stack size

3. **Bank switching errors**
   - Symptom: Jumps to wrong code in different bank
   - Fix: Verify `farcall` usage and bank restoration

4. **Invalid memory access**
   - Symptom: PC in VRAM range or other invalid areas
   - Fix: Check pointer arithmetic and bounds

**Example Output:**
```
[17:40:52.525] [INFO] Checking critical QR symbols...
[17:40:52.525] [INFO]   ✓ DisplayIntroQR: Bank $05, Address $7F5F
[17:40:52.525] [INFO]   ✓ LoadCurrentVersion: Bank $01, Address $7F0D
[17:40:52.525] [INFO]   ✓ EncodeAlphanumeric: Bank $04, Address $7E7A
[17:40:52.525] [INFO]   ✓ GenerateECC: Bank $04, Address $7DB4
[17:40:52.525] [INFO]   ✓ GenerateQRMatrix: Bank $03, Address $7C4A
[17:40:52.525] [INFO] All critical symbols resolved ✓
```

## Adding New Tools

To add a new debugging tool:

1. Create your script in `tools/pokered/`
2. Make it executable: `chmod +x tools/pokered/your_tool.py`
3. Add documentation to this README
4. Import it in `__init__.py` if it's a Python module

## Development

This is a Python package. You can import tools programmatically:

```python
from tools.pokered.diagnose_qr_startup import PokedRedDiagnostic

diag = PokedRedDiagnostic(rom_path="pokered.gbc", verbose=True)
success = diag.run_diagnostic(max_steps=50000)
```

## History

- **2025-11-09**: Created `diagnose_qr_startup.py` to diagnose QR code startup crashes
  - Fixed critical bug: Added missing `EXPORT DisplayIntroQR` declaration
  - This was causing farcall to jump to garbage address, crashing the ROM immediately

## License

Same as the main pokered project.
