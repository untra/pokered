# QR QR-CI Pipeline Plan

## Objectives
- Provide fast feedback for V3 QR work (Python + tooling).
- Build and smoke-test ROM artifacts periodically.
- Keep iteration lightweight for contributors while preparing for multi-version expansion.

## Proposed CI Stages

1. **Lint & Static Checks (fast)**
   - `python -m compileall tests/qr tools/qr_*.py`
   - Optional: `ruff`/`flake8` for style if we adopt it.

2. **Python Unit Suite**
   - `python3 -m pytest tests/qr -q`
   - Publish warnings (currently from `test_ecc_emulator.py`) so we can clean them later.
   - Cache `pip` dependencies to keep runtime low.

3. **Tooling Sanity**
   - Run `python3 tools/qr_gen_gf256_tables.py --check` (new flag) to diff against committed tables.
   - Regenerate fixtures via `python3 tools/qr_gen_fixtures.py --check`.

4. **ROM Build (optional nightly)**
   - `make qr_test.gbc` (ensures ECC ROM still builds).
   - `make pokered.gbc` gated behind `needs_rom` label or scheduled workflow due to runtime.
   - Upload ROM artifacts for debugging (nightly or manual dispatch).

5. **Emulator Smoke (future)**
   - Headless PyBoy run of QR test ROM to confirm assembly stubs execute.
   - Only run on main branch or nightly to keep PR jobs fast.

## GitHub Actions Layout

- Workflow `qr-ci.yml` triggered on:
  - Pull requests touching `tests/qr`, `tools/qr_*`, `engine/qr`, `data/qr`.
  - Manual dispatch (`workflow_dispatch`) for full ROM builds.
- Matrix:
  - Python 3.9 (current dev env). Add 3.11 later if desired.
  - macOS runner for SameBoy integration if we automate emulator tests; otherwise ubuntu-latest for Python jobs.
- Job order: lint → tests → tooling-check → (conditional) ROM.
- Use artifacts for pytest JUnit reports, ROM outputs.

## Developer Iteration Helper

- Add `make qr-dev` target (future) to run lint + pytest + tooling checks locally.
- Encourage using `python3 -m pytest tests/qr -k ...` for rapid iteration.

## Open Items

- Stabilise `test_ecc_emulator.py` (fix return None warning) before enforcing stricter CI gating.
- Decide when to automate SameBoy/PyBoy runs; currently manual.
- Document workflow in `AGENTS.md` once implemented.
