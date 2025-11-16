# Repository Guidelines

## Project Structure & Module Organization
The Game Boy assembly sources live in `home/`, `engine/`, `data/`, `macros/`, `constants/`, and `text/`, orchestrated by `main.asm` and linked via `layout.link`. Graphics assets sit in `gfx/` with generated `*.2bpp` and `*.pic` files; audio code resides in `audio/` alongside binary builds like `audio_red.o`. Test-specific assembly and harness pieces live in `qr_test_rom.asm` and `engine/qr/`. Python tooling and helper scripts live under `tools/` and `tests/qr/`, while reusable automation is surfaced via the top-level `Makefile`.

Most code to focus on in `/engine/qr` and most tasks will be focused around code changes in this directory.

## Build, Test, and Development Commands
- `make` – assemble `pokered.gbc`, `pokeblue.gbc`, and the debug ROM with rgbds 0.9.3.
- `make clean` / `make tidy` – purge generated objects, maps, and graphics before a fresh build.
- `make compare` – rebuild and verify ROM hashes against `roms.sha1`; run after ROM-impacting changes.
- `python3 -m pytest tests/qr/ -v` or `make test` – execute the QR suite; install deps with `pip install -r tests/requirements.txt`.
- `make gen-qr-fixtures` – regenerate QR fixtures after updating reference logic; commit the resulting assets.

## Coding Style & Naming Conventions
Assembly files use tabs for indentation, uppercase opcodes, and `.label` syntax for local jumps. Keep banked code within the existing subsystem directory (e.g., `engine/overworld/`) and name new files after the feature (`feature_name.asm`). Shared constants belong in `constants/` or `macros/` with ALL_CAPS identifiers. Python tests follow PEP 8: snake_case modules, explicit fixtures, and concise docstrings. Generated assets (`*.2bpp`, `*.pic`) are produced by the build; edit the source PNGs instead of hand-tweaking binaries.

## no git tools
You are not allowed to use any git commands in this project.

## Testing Guidelines
Primary coverage comes from the `pytest` suite in `tests/qr`, which exercises reference encoders, ECC, and emulator integration. Add new cases as `test_<feature>.py` and keep reusable data in `tests/qr/fixtures/`. Run `make test` (or `pytest`) before opening a PR and whenever fixtures are regenerated via `make gen-qr-fixtures`. For ROM-level changes, rebuild with `make` and consider validating behavior in the QR test ROM (`make test-rom`) before submission.

## Commit & Pull Request Guidelines
Recent commits favor short, descriptive subjects (`phase 2 complete; qr code generation`) in the present tense; mirror that style and keep bodies focused on rationale. Split unrelated work into separate commits so ROM diffs remain reviewable. Pull requests should outline gameplay or tooling impact, reference related issues, and note how ROMs or QR fixtures were validated (tests run, emulator screenshots, SHA-1 checks). Ensure automated builds stay green and flag any follow-up tasks when touching build tooling.
