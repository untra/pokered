# Phase 0 Research – QR Version Expansion

## 1. QR Specification Snapshot (Error Level L)

| Version | Modules (side) | Total codewords | Data codewords | ECC codewords | RS block layout | Alignment centers |
|---------|----------------|-----------------|----------------|---------------|-----------------|-------------------|
| V3-L    | 29             | 70              | 55             | 15            | 1 block x (55 data + 15 ECC) | [6, 22] |
| V5-L    | 37             | 134             | 108            | 26            | 1 block x (108 data + 26 ECC) | [6, 30] |
| V11-L   | 61             | 404             | 324            | 80            | 4 blocks x (81 data + 20 ECC) | [6, 30, 54] |

Notes:
- Quiet zone is 4 modules on each edge (standard QR requirement).
- Alphanumeric capacity: V3 ≈ 47 characters, V5 ≈ 81, V11 ≈ 162 at Level L.
- Alignment pattern grid uses the Cartesian product of alignment centers excluding finder overlaps.

## 2. Memory Footprint Estimates

Two display targets are relevant: the QR-spec quiet zone (1 px/module) and the project’s tooling targets (32/40/128 px canvases).

### 2.1 Spec-aligned canvas (modules + 4-module quiet zone)

| Version | Pixel span | Tile grid (8x8) | Tile bytes | Packed matrix bytes |
|---------|------------|-----------------|------------|---------------------|
| V3-L    | 37 px      | 5x5 (25 tiles)  | 400 B      | 106 B               |
| V5-L    | 45 px      | 6x6 (36 tiles)  | 576 B      | 172 B               |
| V11-L   | 69 px      | 9x9 (81 tiles)  | 1,296 B    | 466 B               |

### 2.2 Tooling target canvas (per requirements)

| Version | Target pixels | Tile grid | Tile bytes | Packed matrix bytes |
|---------|---------------|-----------|------------|---------------------|
| V3-L    | 32 px         | 4x4       | 256 B      | 106 B               |
| V5-L    | 40 px         | 5x5       | 400 B      | 172 B               |
| V11-L   | 128 px        | 16x16     | 4,096 B    | 466 B               |

Additional working storage: URL buffer (≤ 81 chars for V5, ≤ 162 for V11), encoder scratch space (bit writers, pair counters), ECC buffers (per-block accumulators), and interleaving workspace. Expect ≥ 32 B extra for encoder state and ≥ 2xmax block size (≈ 202 B) when interleaving V11 blocks unless streaming directly from ROM.

## 3. Game Boy Memory Constraints

### 3.1 Game Boy (DMG)
- WRAM0: 8 KB fixed; current QR overlay reuses `wTileMapBackup` (480 B).
- No banked WRAM; any buffer > ~480 B displaces existing systems.
- VRAM: 8 KB, but tile uploads must occur during VBlank (~1.1 ms) unless using HDMA (CGB only).
- Cartridge ROM: 16 KB fixed bank + switchable 16 KB banks (MBC3 in pokered).
- Cartridge RAM: up to 8 KB (battery-backed); using it for transient buffers requires careful save-time coordination.

### 3.2 Game Boy Color (CGB)
- Additional 3 switchable WRAM banks (32 KB total), selected via `rSVBK`.
- Two VRAM banks (16 KB total), selected via `rVBK`.
- Can leverage banked WRAM for large temporary buffers (e.g., V11 tiles) without disturbing base game, but still only one bank accessible at a time.

### 3.3 Implications
- **V3-L** fits comfortably in existing 480 B overlay (codewords 70 B + matrix 106 B + tiles 256 B + misc ≈ ≤ 450 B).
- **V5-L** requires ≥ 70 + 172 + 400 = 642 B (without URL buffer). DMG path must either (a) stream tiles directly into VRAM to avoid full buffer, or (b) temporarily repurpose a larger WRAM area (e.g., `wOverworldMap`). CGB banking can dedicate an extra page.
- **V11-L** needs ≥ 404 B codewords + 466 B matrix + 4,096 B tiles + workspace ≈ 5 KB. DMG WRAM cannot host this; options:
  - Treat V11 as tooling-only (host-side generation, not on-device).
  - Require CGB-only mode using banked WRAM and progressive VRAM upload.
  - Stream generation (produce row strips → tiles → immediate VRAM copy), eliminating most intermediate buffers but increasing complexity and cycle cost.

## 4. Derived Requirements

1. **Descriptor-driven pipeline**: table-driven version metadata (module count, codeword counts, block layouts, alignment positions) to drive common routines.
2. **Level L tables**: regenerate GF(256) tables and generator polynomials for (15, 26, 20) byte ECC counts.
3. **Adaptive buffers**:
   - Dynamic URL buffer sizes (≥ 162 chars) and codeword arrays (≤ 404 B).
   - Conditional assembly or banked WRAM usage for larger versions.
   - Streaming or VRAM-direct tile conversion to reduce WRAM footprint, especially for V5/V11.
4. **Tooling separation**: distinguish runtime-supported versions (V3 mandatory, V5 optional) from tooling-only (V11) with appropriate build flags and harnesses.
5. **Test coverage**: expand Python/unit fixtures, PyBoy tests, and dedicated ROM harnesses for each version and ECC layout.
6. **Documentation**: update contributor guidance (AGENTS.md/README) with version selection instructions and resource considerations.

## 5. Confirmed Decisions & Open Items

- **Quiet zone**: Existing 3-pixel border in tile output is acceptable; rendering layer may add additional quiet zone if needed.
- **Platform support**: V5 and V11 paths will be treated as CGB-only and tooling stubs for now; DMG runtime focuses on V3.
- **Latency targets**: V5 generation should complete within ~3 s, V11 within ~6 s. Future implementations must budget cycles accordingly.
- **Persistence strategy**: Storage approach for high-capacity payloads (e.g., Hall of Fame exports) remains under research.
