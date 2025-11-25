# CLAUDE.md

Pokemon Red disassembly fork with embedded V3 QR code generation for DMG hardware. QR code engine is in `engine/qr/`.

## Quick Reference

| Task | Command |
|------|---------|
| Build main ROM | `make` |
| Build QR test ROM | `make test-rom-v3` |
| Run QR tests | `make test-qr` |
| Run test ROM visually | `make run-test-rom` |
| Regenerate QR tables | `make gen-qr-tables` |
| Regenerate fixtures | `make gen-qr-fixtures-all` |
| Clean + rebuild QR | `make clean && make test-rom-v3` |
| Debug build | `make DEBUG=1` |

**After any change to `/engine/qr/`:** `make clean && make test-rom-v3`

## Code Architecture

### Memory Layout
- **ROM0** ($0000-$3FFF): Fixed bank, home functions
- **ROMX Banks**: Switchable 16KB banks (QR code in dedicated bank)
- **WRAM** ($C000-$DFFF): 8KB working RAM
- **VRAM** ($8000-$9FFF): Tiles and tilemaps

### QR Pipeline (`engine/qr/`)
- `qr_url.asm` - URL builder (HTTP://GBQR.US/...)
- `qr_encode.asm` - Alphanumeric encoding
- `qr_ecc.asm` - Reed-Solomon ECC (GF(256))
- `qr_matrix.asm` - QR matrix generation, masking, format info
- `qr_display.asm` - Matrix → 2bpp tiles → VRAM
- `qr_version.asm` - Version descriptor helpers
- `qr_main.asm` - Pipeline orchestration

### QR Memory (300 bytes, overlays `wTileMapBackup`)
- URL buffer: 64 bytes
- Codewords: 70 bytes (55 data + 15 ECC)
- Matrix: 106 bytes (29×29 packed)
- Row/tile buffers: 48 bytes

### Data Files (`data/qr/`)
- `qr_config.asm` - Configuration constants
- `qr_versions.asm` - **GENERATED** from `tools/qr_version_metadata.py`
- `qr_ecc_tables.asm` - GF(256) log/antilog tables

### Bank Switching
- `farcall` - Call function in another ROM bank
- `homecall` - Call home bank from banked code

## Development Workflow

### Modifying QR Version Metadata
1. Edit `tools/qr_version_metadata.py` (source of truth)
2. `make gen-qr-tables`
3. `make clean && make`
4. `make test-qr`

**Never edit `data/qr/qr_versions.asm` directly** - it's auto-generated.

### Adding QR Features
1. Write Python reference in `tests/qr/test_*.py`
2. Generate fixtures: `tools/qr_gen_fixtures.py --version 3`
3. Implement ASM in `engine/qr/qr_*.asm`
4. `make test-rom-v3`
5. `make test-qr` or `make run-test-rom`

## Technical Notes

### RGBDS
- **Version 0.9.3** required (see `.rgbds-version`)
- RGBDS syntax: `DEF`/`EQU` for constants, lowercase symbols

### VRAM Access
Always wait for VBlank or disable LCD before writing VRAM.

### Debugging (SameBoy)
1. `make DEBUG=1`
2. `/Applications/SameBoy.app/Contents/MacOS/SameBoy pokered.gbc`
3. Cmd+D for debugger, use `.sym` file for symbols

## Common Pitfalls

1. **Generated files** - Don't edit `data/qr/qr_versions.asm` or `test_fixtures_*.asm`
2. **Bank switching** - Use `farcall` for cross-bank calls
3. **VRAM timing** - Wait for VBlank before VRAM writes
4. **QR buffer aliasing** - QR overlays `wTileMapBackup`
5. **Fixture drift** - Regenerate with `make gen-qr-fixtures-all` after logic changes

## File Organization

```
engine/qr/     - QR code generator (main implementation)
data/qr/       - QR tables, fixtures, config
tests/qr/      - Python test suite
tools/         - Build tools, Python generators
home/          - Non-banked code (ROM0)
ram/           - WRAM/HRAM definitions
constants/     - Assembly constants
```

## QR Generation Pipeline

```asm
ShowQRCode::
    call LoadCurrentVersion     ; Init V3 descriptor
    call BuildQRURL             ; URL → wQRURLBuffer
    call EncodeAlphanumeric     ; URL → data codewords
    call GenerateECC            ; Add 15 ECC bytes
    call GenerateQRMatrix       ; Create 29×29 matrix
    call ConvertToTiles         ; Matrix → VRAM tiles
    call DisplayQRCode          ; Write tilemap
    ret
```

## URL Format

`HTTP://GBQR.US/GAME0{op}/{player_hex}/{payload_hex}`

Example: `HTTP://GBQR.US/GAME00/ABC4/524544` (trainer card for player "RED")

**Limits:** 63 chars max (64-byte buffer), ~17 bytes payload with 21-char base URL

## Resources

- RGBDS: https://rgbds.gbdev.io/
- Pan Docs: https://gbdev.io/pandocs/
- QR Spec: https://www.thonky.com/qr-code-tutorial/
- Project Wiki: https://github.com/pret/pokered/wiki