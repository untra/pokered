# GEMINI.md

This file provides a comprehensive overview of the `pokered` project, serving as instructional context for future interactions with the Gemini CLI agent.

## Project Overview

This repository contains a **disassembly of Pokémon Red and Blue** for the Nintendo Game Boy. The project's primary goal is to provide a complete, buildable source code for the original games written in Game Boy assembly (RGBASM). The significant ongoing effort within this fork is the integration of a **portable QR code generation library** capable of generating scannable QR codes at runtime on original Game Boy (DMG) hardware. This library aims to support QR Code Versions 3, 5, and 11, with Version 3 being currently implemented.

## Critical to Remember Build Commands

remember to `make clean && make test-rom-v3` clean and rebuild test roms after making any changes to /engine/qr code.

### Key Technologies

*   **Assembly Language:** Game Boy Z80-like assembly, using the RGBDS toolchain.
*   **Build System:** `make` for orchestrating the build process, utilizing `rgbasm`, `rgblink`, and `rgbfix`.
*   **QR Code Library:** A custom-built, highly portable library for generating QR codes dynamically on Game Boy hardware.
*   **Python:** Used extensively for test suites, generating fixtures, and managing QR code version metadata.

### Architecture Highlights

*   **Bank-Switched ROM Layout:** The codebase uses RGBDS's `SECTION` directive for organizing code into ROM banks (ROM0 and switchable ROMX banks).
*   **Descriptor-Driven QR System:** The QR code implementation is designed for multi-version support (V3, V5, V11) using dynamically loaded version descriptors, ensuring minimal code duplication.
*   **Memory Overlay Strategy:** The QR code library is optimized to overlay its RAM buffers with existing game buffers (e.g., `wTileMapBackup`) to minimize additional memory footprint.
*   **Graphics Pipeline:** PNG assets are converted to Game Boy's 2bpp tile format using `rgbgfx`, and the QR code rendering streams directly to VRAM.

## Build Commands

Dependencies (`make`, `git`, `rgbds >= 0.9.3`, `python3`) must be installed. Refer to `INSTALL.md` for detailed setup instructions.

### Building the Main ROMs

```bash
# Build all ROMs (pokered.gbc, pokeblue.gbc, pokeblue_debug.gbc)
make

# Build specific ROMs
make red          # Builds pokered.gbc
make blue         # Builds pokeblue.gbc
make blue_debug   # Builds pokeblue_debug.gbc

# Clean build artifacts
make clean        # Removes all generated files, including graphics
make tidy         # Removes ROMs and object files only
```

### QR Code Test ROMs

The project includes specialized minimal test ROMs for validating the QR code library.

```bash
# Build specific QR test ROMs
make test-rom           # Builds qr_test.gbc
make test-rom-v3        # Builds qr_test_v3.gbc (Version 3 specific)
make test-rom-matrix    # Builds qr_test_matrix.gbc (matrix generation test)
make test-rom-all       # Builds all QR test ROMs

# Run a QR test ROM in the SameBoy emulator
make run-test-rom       # Builds and launches qr_test.gbc in SameBoy
```

### Testing

```bash
# Run the full QR code test suite (Python-based)
make test-qr
# Equivalent to: python3 -m pytest tests/qr/ -v --tb=short

# Run the assembly matrix integration test (uses PyBoy)
make test-matrix-asm
# Equivalent to: python3 -m pytest tests/qr/test_asm_matrix_generation.py -v -s

# Run all QR-related tests (Python + Assembly)
make test-qr-full

# Example: Run a single Python test file
python3 -m pytest tests/qr/test_ecc.py -v
```

### QR Code Generation Tools

```bash
# Generate test fixtures for specific QR versions
make gen-qr-fixtures-v3    # Generates Version 3 fixtures
make gen-qr-fixtures-all   # Generates all fixtures

# Generate QR version descriptor tables from Python metadata
make gen-qr-tables
# Runs: python3 tools/qr_gen_descriptors.py

# Generate matrix test fixtures
make gen-matrix-fixtures
# Runs: python3 tools/qr_gen_matrix_test.py
```

## Code Architecture

### Overall Structure

The codebase is organized into logical directories, with assembly files (`.asm`) forming the core of the project. The linker script `layout.link` defines the memory map and bank organization.

*   `audio/`: Music and sound effect data and engine.
*   `constants/`: Assembly constant definitions for hardware, game entities, etc.
*   `data/`: Game data tables, text, and QR code tables/fixtures.
*   `engine/`: Core game logic modules, including battle, menus, events, and the **QR code generator**.
*   `gfx/`: Source PNGs and converted graphics data.
*   `home/`: Contains non-banked code that is always accessible (ROM0).
*   `macros/`: Reusable assembly macros.
*   `maps/`: Map layouts and associated scripts.
*   `ram/`: Definitions for WRAM, HRAM, and SRAM structures.
*   `text/`: Game dialogue and other textual assets.
*   `tools/`: Python scripts for build processes, fixture generation, and other utilities.
*   `tests/`: Python test suite, primarily for the QR code library.

### QR Code Implementation Details

The QR code system is a custom addition, designed for portability and multi-version support.

1.  **Version Descriptors:** QR version metadata (e.g., module count, capacity) is defined in `tools/qr_version_metadata.py` and generated into `data/qr/qr_versions.asm`. Runtime code dynamically loads these descriptors.
2.  **QR Pipeline (`engine/qr/`):** Modules handle URL building (`qr_url.asm`), alphanumeric encoding (`qr_encode.asm`), Reed-Solomon error correction (`qr_ecc.asm`), matrix generation (`qr_matrix.asm`), and conversion to Game Boy tiles for display (`qr_display.asm`). `qr_main.asm` orchestrates the entire process.
3.  **Memory Layout:** QR buffers are allocated in WRAM and are designed to `UNION` overlay with existing game buffers (e.g., `wTileMapBackup`) to minimize additional RAM usage (300 bytes standard config).
4.  **ECC Tables:** GF(256) log/antilog tables and generator polynomials are located in `data/qr/qr_ecc_tables.asm`, generated by Python scripts.

## Development Workflow

### When Modifying QR Version Metadata

Always edit the Python source of truth and regenerate:

1.  Edit `tools/qr_version_metadata.py`.
2.  Run `make gen-qr-tables`.
3.  Rebuild the project: `make clean && make`.
4.  Run tests: `make test-qr`.

*Do not* manually edit `data/qr/qr_versions.asm`.

### When Adding New QR Features

1.  Implement a Python reference in `tests/qr/test_*.py`.
2.  Generate test fixtures: `python3 tools/qr_gen_fixtures.py --version 3`.
3.  Implement the assembly code in `engine/qr/qr_*.asm`.
4.  Build the test ROM: `make test-rom-v3`.
5.  Validate with `make test-qr` and/or visual inspection via `make run-test-rom`.

## Important Technical Notes

*   **RGBDS Version:** The project explicitly requires `rgbds 0.9.3`. Ensure this version is installed to avoid build issues.
*   **Assembly Syntax:** RGBDS syntax is used throughout the project.
*   **Memory-Mapped I/O:** Hardware registers are defined in `constants/hardware_constants.asm`. Always manage VRAM access carefully (e.g., waiting for VBlank).
*   **Debugging:** Debug builds can be generated with `make DEBUG=1`, and symbol files (`.sym`) are available for use with emulators like SameBoy.

## Common Pitfalls

1.  **Modifying Generated Files:** Files in `data/qr/` are often auto-generated. Changes should be made to their Python source (`tools/`) and then regenerated.
2.  **Bank Switching:** Use `farcall` for calls across ROM banks; direct `call` is only for within the same bank or to ROM0.
3.  **VRAM Access:** Avoid writing to VRAM while the LCD is active without proper timing (wait for VBlank or disable LCD).
4.  **QR Buffer Aliasing:** Be aware that QR buffers might overlay other game buffers. Avoid using the overlaid buffer during QR generation.
5.  **Test Fixture Drift:** Always regenerate test fixtures (`make gen-qr-fixtures-all`) after modifying QR logic to ensure tests are running against current expected outputs.

## Resources

*   **RGBDS Documentation:** <https://rgbds.gbdev.io/>
*   **Pan Docs (Game Boy Hardware):** <https://gbdev.io/pandocs/>
*   **QR Code Specification:** <https://www.thonky.com/qr-code-tutorial/>
*   **Project Repository:** <https://github.com/pret/pokered>
*   **QR Library Integration Guide:** `docs/QR_LIBRARY_INTEGRATION.md`
