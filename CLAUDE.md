# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

This repo is a fork of a Pokemon Red disassembly. The goal of this project is to embed v3 QR codes into gameboy .dmg, and eventually v5 and v11 in a different codebase. /engine/qr is where most code relating to qr code generation at runtime.

## Project Overview

This is a **disassembly of Pokémon Red and Blue** for the Game Boy, written in Game Boy assembly (RGBASM). The project builds the original ROMs from source and includes an **ongoing QR code generator implementation** that allows the game to generate scannable QR codes for each of the 151 Pokémon on DMG (original Game Boy) hardware.

## Build Commands

remember to `make clean` and rebuild test roms after making any changes to /engine/qr code.

### Building the ROMs

```bash
# Build all ROMs (pokered.gbc, pokeblue.gbc, pokeblue_debug.gbc)
make

# Build specific ROM
make red          # Build pokered.gbc
make blue         # Build pokeblue.gbc
make blue_debug   # Build pokeblue_debug.gbc

# Clean build artifacts
make clean        # Remove all generated files including graphics
make tidy         # Remove ROMs and object files only
```

### QR Code Test ROMs

The project has specialized minimal test ROMs for QR code validation:

```bash
# Build and run QR test ROMs
make test-rom           # Build qr_test.gbc
make run-test-rom       # Build and launch qr_test.gbc in SameBoy
make test-rom-v3        # Build qr_test_v3.gbc (Version 3 specific)
make test-rom-v5        # Build qr_test_v5.gbc (Version 5 specific)
make test-rom-v11       # Build qr_test_v11.gbc (Version 11 specific)
make test-rom-matrix    # Build qr_test_matrix.gbc (matrix generation test)
make test-rom-all       # Build all test ROMs
```

### Testing

```bash
# Run full QR code test suite (Python)
make test-qr
# Equivalent to: python3 -m pytest tests/qr/ -v --tb=short

# Run assembly matrix integration test
make test-matrix-asm
# Equivalent to: python3 -m pytest tests/qr/test_asm_matrix_generation.py -v -s

# Run all QR tests (Python + Assembly)
make test-qr-full

# Run single test file
python3 -m pytest tests/qr/test_ecc.py -v
python3 -m pytest tests/qr/test_url.py -v
```

### QR Code Generation Tools

```bash
# Generate test fixtures for specific QR versions
make gen-qr-fixtures-v3    # Generate Version 3 fixtures
make gen-qr-fixtures-v5    # Generate Version 5 fixtures
make gen-qr-fixtures-v11   # Generate Version 11 fixtures
make gen-qr-fixtures-all   # Generate all fixtures

# Generate QR version descriptor tables (from Python metadata)
make gen-qr-tables
# Runs: python3 tools/qr_gen_descriptors.py

# Generate matrix test fixtures
make gen-matrix-fixtures
# Runs: python3 tools/qr_gen_matrix_test.py
```

## Code Architecture

### Overall Structure

The codebase uses a **bank-switched ROM layout** (see `layout.link`):
- **ROM0** ($0000-$3FFF): Fixed bank with interrupt vectors, header, and home functions
- **ROMX Banks $01-$2C**: Switchable 16KB banks containing game logic, data, graphics, audio
- **WRAM** ($C000-$DFFF): 8KB working RAM
- **VRAM** ($8000-$9FFF): Video RAM for tiles and tilemaps
- **SRAM**: Battery-backed save data and sprite buffers

The main assembly entry points are in `home.asm`, with game logic distributed across banked ROM sections. The linker layout in `layout.link` shows the memory organization.

### QR Code Implementation (Custom Addition)

The QR code system is a **descriptor-driven, multi-version architecture** designed to support QR Code Versions 3, 5, and 11 with minimal code duplication. Currently, only **Version 3 (29x29 modules)** is implemented for DMG.

**Key Components:**

1. **Version Descriptors** (`data/qr/qr_versions.asm`, `tools/qr_version_metadata.py`)
   - 34-byte metadata structures describing each QR version
   - Python metadata is the **source of truth**; ASM tables are generated via `tools/qr_gen_descriptors.py`
   - Contains: module count, capacity, character limits, alignment patterns, tile dimensions, etc.
   - Runtime code loads descriptor fields dynamically instead of using hard-coded constants

2. **QR Pipeline** (all in `engine/qr/`):
   - `qr_url.asm` - Builds URLs from Pokédex number + Trainer ID (e.g., "HTTP://GBQR.US/001-12345")
   - `qr_encode.asm` - Alphanumeric encoding (URL → data codewords)
   - `qr_ecc.asm` - Reed-Solomon error correction using GF(256) log/antilog tables
   - `qr_matrix.asm` - QR matrix generation (data placement, masking, format info)
   - `qr_display.asm` - Converts matrix to Game Boy 2bpp tiles and displays on screen
   - `qr_version.asm` - Descriptor accessor helpers (e.g., `LoadCurrentVersion`, `GetVersionField`)
   - `qr_main.asm` - Orchestrates the full pipeline

3. **Memory Layout** (`ram/wram.asm`, `engine/qr/dmg/memory.asm`)
   - QR buffers use a **UNION overlay** with `wTileMapBackup` (480-byte budget)
   - Version 3 footprint: 243 bytes (51% of budget)
   - Tile converter uses a **16-byte staging buffer** for streaming (1 tile at a time)
   - Budget assertions enforce DMG constraints

4. **ECC Tables** (`data/qr/qr_ecc_tables.asm`)
   - GF(256) log/antilog tables: 768 bytes total
   - Generator polynomials for V3/V5/V11: 75 bytes
   - Generated by `tools/qr_gen_gf256_tables.py` (log/antilog method, not shift-and-XOR)

5. **Test Infrastructure**
   - **Python reference implementations** (`tests/qr/test_*.py`) - Define expected outputs
   - **Test fixtures** (`data/qr/test_fixtures_*.asm`) - Generated from Python via `tools/qr_gen_fixtures.py`
   - **Minimal test ROMs** (`qr_test_rom*.asm`) - Boot directly to QR tests, no game initialization
   - **Sameboy integration tests** (`tests/qr/test_asm_matrix_generation.py`) - Validate ASM output in emulator

### Bank Switching

The project uses RGBDS's `SECTION` directive to organize code into banks. Cross-bank calls use:
- `farcall` macro - Call function in another ROM bank
- `homecall` macro - Call home bank function from banked code

QR code functions reside in a dedicated bank (defined in `main.asm` includes) and are called via these macros. No custom bank-switching infrastructure was needed.

### Graphics Pipeline

Game Boy graphics use **2bpp tile format** (2 bits per pixel, 4 colors):
- Source: PNG files in `gfx/`
- Conversion: `rgbgfx` tool (part of RGBDS)
- Compression: `tools/pkmncompress` for Pokémon sprites
- VRAM: Tiles stored in $8000-$97FF, tilemaps in $9800-$9FFF

QR code rendering converts the 29x29 bit matrix into 4x4 Game Boy tiles (16 tiles total, each 8x8 pixels) using a custom streaming converter that writes directly to VRAM.

## Development Workflow

### When Modifying QR Version Metadata

**IMPORTANT:** QR version metadata lives in Python and is code-generated to ASM.

1. Edit `tools/qr_version_metadata.py` (the source of truth)
2. Regenerate ASM tables: `make gen-qr-tables`
3. Rebuild: `make clean && make`
4. Run tests: `make test-qr`

Do **not** manually edit `data/qr/qr_versions.asm` - it will be overwritten.

### When Adding New QR Features

1. Write Python reference implementation in `tests/qr/test_*.py`
2. Generate test fixtures via `tools/qr_gen_fixtures.py --version 3`
3. Implement ASM version in `engine/qr/qr_*.asm`
4. Build test ROM: `make test-rom-v3`
5. Validate with `make test-qr` and/or `make run-test-rom` (visual inspection)

### Testing Against Real Hardware

The project supports emulator and real Game Boy testing:
- **SameBoy** (preferred emulator, macOS: `/Applications/SameBoy.app/Contents/MacOS/SameBoy`)
- **PyBoy** (Python emulator used by integration tests)
- **BGB** (Windows debugger)
- **Real hardware** (flash cart required)

QR codes can be scanned with smartphone apps to validate end-to-end correctness.

## QR Implementation Status (as of 2025-11-06)

See `qr-overall-TODO.md` for the full plan and `CURRENT_STATUS.md` for latest debugging status.

**Current Phase:** Phase 5: QR matrix generation (70% - debugging data corruption, 60.4% bytes wrong)

**Completed:**
- ✅ Phase 0-1: Foundation, descriptors, ECC tables (100%)
- ✅ Phase 2: Memory architecture, bank audit (100%)
- ✅ Phase 3: URL builder (100%)
- ✅ Phase 4: Reed-Solomon ECC (100%)

**In Progress:**
- 🔄 Phase 4.5: Startup QR test display (90% - code complete but has runtime bugs)
- 🔄 Phase 5: QR matrix generation (70% - data corruption prevents scanning, ASM output differs from Python)

**Pending:**
- ⏳ Phase 6: Tile converter (50% - streaming implemented)
- ⏳ Phase 7: Alphanumeric encoder (50% - Python reference exists)
- ⏳ Phase 8: Pokédex integration
- ⏳ Phase 9: Testing & optimization

**Current Issues:** Matrix generation produces corrupted output (60.4% bytes wrong) despite both Python and ASM using fixed mask 0. Likely bug in data placement or register corruption. See `KNOWN_ISSUES.md` for details.

See `qr-overall-TODO.md` for detailed roadmap and task breakdown.

## Important Technical Notes

### RGBDS Version

This project requires **RGBDS 0.9.3** (stored in `.rgbds-version`). Other versions may not work correctly. The build system automatically checks version compatibility via `rgbdscheck.asm`.

### Assembly Syntax

- Uses **RGBDS syntax** (not other assemblers like WLA-DX)
- Symbols start with lowercase (e.g., `wPlayerID`, `ClearScreen`)
- Constants use `DEF` or `EQU`
- Macros defined in `macros/*.asm` and used via `INCLUDE`

### Memory-Mapped I/O

Hardware registers are defined in `constants/hardware_constants.asm`:
- `rLCDC` ($FF40) - LCD control
- `rSTAT` ($FF41) - LCD status
- `rSCY`, `rSCX` ($FF42-$FF43) - Scroll registers
- `rBGP` ($FF47) - Background palette
- etc.

Always check LCD status before writing to VRAM (wait for VBlank or LCD off).

### Debugging

To debug with SameBoy:
1. Build with debug symbols: `make DEBUG=1`
2. Open ROM: `/Applications/SameBoy.app/Contents/MacOS/SameBoy pokered.gbc`
3. Open debugger: `Cmd+D` (macOS) or `Ctrl+D` (Windows/Linux)
4. Use `.sym` file for symbol names (e.g., `break GenerateECC`)

## File Organization

- `audio/` - Music and sound effect data
- `constants/` - Assembly constant definitions
- `data/` - Game data tables, text, and QR code tables/fixtures
- `engine/` - Core game logic (battle, menus, events, **QR code generator**)
- `gfx/` - Graphics source files (PNG)
- `home/` - Non-banked code (always accessible)
- `macros/` - Assembly macros
- `maps/` - Map layouts and scripts
- `ram/` - WRAM, HRAM, SRAM structure definitions
- `text/` - Game text and dialogue
- `tools/` - Build tools and QR code generators (Python)
- `tests/` - Python test suite (primarily QR code tests)

## Common Pitfalls

1. **Don't modify generated files** - Files like `data/qr/qr_versions.asm` and `data/qr/test_fixtures_*.asm` are auto-generated. Edit the Python source and regenerate.

2. **Bank switching gotchas** - When calling across banks, use `farcall`. Direct `call` only works within the same bank or to ROM0.

3. **VRAM access timing** - Writing to VRAM while LCD is active causes corruption. Always wait for VBlank or disable LCD first.

4. **QR buffer aliasing** - QR buffers overlay `wTileMapBackup`. Don't use tilemap backup features during QR generation.

5. **Test fixture drift** - If you modify QR logic, regenerate fixtures with `make gen-qr-fixtures-all` before running tests.

6. **Assembly include order** - QR constants include chain: `qr_constants.asm` → `qr_version_constants.asm`. Respect this hierarchy.

## Resources

- **RGBDS Documentation**: https://rgbds.gbdev.io/
- **Pan Docs** (Game Boy hardware): https://gbdev.io/pandocs/
- **GB ASM Tutorial**: https://gbdev.io/gb-asm-tutorial/
- **QR Code Spec**: ISO/IEC 18004:2015, https://www.thonky.com/qr-code-tutorial/
- **Project Wiki**: https://github.com/pret/pokered/wiki
- **Discord**: pret #pokered channel

## Quick Reference: Common Tasks

| Task | Command |
|------|---------|
| Build main ROM | `make` |
| Run QR tests | `make test-qr` |
| Build QR test ROM | `make test-rom-v3` |
| Run test ROM visually | `make run-test-rom` |
| Regenerate QR tables | `make gen-qr-tables` |
| Regenerate fixtures | `make gen-qr-fixtures-all` |
| Clean build | `make clean` |
| Debug build | `make DEBUG=1` |