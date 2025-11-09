# Phase 5 – Updated Execution Plan (2025-10-24)

## Current Snapshot
- PyBoy dump confirms the startup harness never calls `LoadCurrentVersion`; both `wCurrentQRVersionPtr` and `wCurrentQRVersionBank` remain `00`, so descriptor lookups return garbage.
- The harness skips `GenerateQRMatrix` entirely and copies the pre-computed fixture; instrumentation byte `0xCC` never fires and ConvertToTiles streams blank tiles (VRAM all `00`).
- Tooling already regenerates fixtures/descriptor tables (`tools/qr_dev_loop.py` succeeds up to RAM dump); once the ROM switches to dynamic generation the rest of the pipeline should function.

> **Blocker:** Re-enable the dynamic generation path in `engine/qr/qr_startup_test.asm` before pursuing deeper Phase 5 mask/format work.

---

## Milestone 0 – Restore Dynamic Matrix Generation (critical)
1. **Call `LoadCurrentVersion` in `DisplayStartupQRTest`.**  
   - Guarantees descriptor pointers are live before any ECC/matrix routine touches them.
2. **Re-enable `GenerateECC` and `GenerateQRMatrix` in the harness.**  
   - Remove the temporary fixture copy, or gate it behind a debug define.  
   - Ensure the ECC result byte (`wQRTestResults+0`) transitions `DD → EE`, and matrix byte (`+1`) reaches `0xCC`.
3. **Verify VRAM/Tiles post-run.**  
   - Run `python3 tools/qr_dev_loop.py --version 3 --dump-ram --dump-frames 900`.  
   - Expect `wCurrentQRVersionPtr` to hold `QRVersionDescriptor_V3`, non-zero tiles in `vChars2`, and all visual tests to pass.

Deliverable: Dev loop completes without the “No QR code in VRAM” failure.

---

## Milestone 1 – Clean Instrumentation / Regression Tests in pipeline
1. Trim or guard instrumentation writes (`$c40x` scratch) once dynamic path is stable.  
2. Add an automated assertion in the harness (or PyBoy script) that `wCurrentQRVersionPtr != 0` after startup to catch regressions.  
3. Update `tools/qr_dev_loop.py` summary text once all pytest checks pass (remove stale “rendering mismatch” verbiage).
4. Define instrumentation to .github/workflows/qr-v3-test.yaml to test headless the v3 qr code test rom

---

## Milestone 2 – Resume Original Phase 5 Goals
*(Reordered from the older plan; tackle after Milestone 0 succeeds)*

1. **Descriptor-driven fixed/ reserved patterns**
   - Remove hard-coded finder/alignment coordinates; derive from descriptor tables.
   - Ensure `IsModuleReserved` uses alignment lists for V5/V11.
2. **Mask selection & penalty scoring**
   - Implement masks 1–7, full ISO penalty rules, and best-mask search.
   - Cross-check against `tests/qr/test_matrix.py`.
3. **Format information encoding**
   - Generate BCH format words for all masks and lay them out per spec.
4. **Validation harness**
   - Python ↔ ASM matrix comparisons via regenerated fixtures.
   - Extend startup ROM to dump mismatch info when assertions fail.

---

## Risks & Mitigations
- **Descriptor Regression:** Add CI-style check that `LoadCurrentVersion` executes before any mask/format routines (e.g., assert pointer non-zero).  
- **Timing:** Dynamic matrix + mask scoring may cost several VBlanks; document expected frame budget and profile once masks land.  
- **Tooling Drift:** Regenerate fixtures after mask/format work; keep `tools/qr_gen_matrix_test.py` guarded constants to avoid redefinition errors.

---

## Definition of Done
- Dev loop (`qr_dev_loop.py --version 3`) runs green end-to-end (ROM build, pytest, VRAM snapshot).  
- Startup ROM displays dynamically generated QR tile data; smartphone scan succeeds.  
- All Phase 5 tasks (mask, format info, reserved detection) validated against Python reference and integration harness.

