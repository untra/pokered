  QR Code Generation Pipeline - Step by Step

  Based on the code in /engine/qr/, here's the complete order of operations:

  Phase 1: URL Construction (qr_url.asm)

  1. Build URL from Pokédex data
    - Takes Pokédex number (1-151)
    - Takes Trainer ID (2 bytes / 4 hex chars)
    - Constructs URL like: "HTTP://GBQR.US/987601/ABCD/123456FDECBA"
    - Stores in wQRURLBuffer (47 bytes max for V3)

  Phase 2: Data Encoding (qr_encode.asm)

  2. Alphanumeric encoding
    - Converts URL characters to 11-bit alphanumeric codes
    - Packs character pairs into codewords
    - Adds mode indicator (0010 for alphanumeric)
    - Adds character count
    - Pads to fill data capacity (44 bytes for V3)
    - Stores in wQRCodewords buffer

  Phase 3: Error Correction (qr_ecc.asm)

  3. Generate Reed-Solomon ECC bytes
    - Uses GF(256) Galois Field arithmetic
    - Polynomial division using generator polynomial
    - Generates 26 ECC bytes for V3 Level L
    - Appends to wQRCodewords (now 44 data + 26 ECC = 70 total)

  Phase 4: Matrix Initialization (qr_matrix.asm - GenerateQRMatrix)

  4. Clear matrix to all light (0)
    - Initializes wQRMatrix (106 bytes = 29×29 bits packed)
    - All modules start as white/light
  5. Place finder patterns (3 corners)
    - Top-left: (0, 0)
    - Top-right: (0, 22) for V3
    - Bottom-left: (22, 0) for V3
    - Each is 7×7 modules with specific pattern
  6. Place separators (white borders around finders)
    - 1-module white border around each finder
    - Prevents finder patterns from touching data
  7. Place timing patterns
    - Horizontal: row 6, alternating dark/light
    - Vertical: column 6, alternating dark/light
    - Used by scanners for module positioning
  8. Place alignment pattern
    - V3: Single pattern at (20, 20)
    - 5×5 module pattern
    - V5/V11 have multiple alignment patterns

  Phase 5: Data Placement (qr_matrix_data.asm - PlaceDataModules)

  9. Zigzag data placement - THIS IS THE DIAGONAL ENCODING
    - Start: Bottom-right corner (28, 28) for V3
    - Pattern: 2-column vertical strips, alternating up/down
    - Direction:
        - First strip (columns 28-27): goes UP from bottom to top
      - Second strip (columns 26-25): goes DOWN from top to bottom
      - Continues alternating until column 1
    - Skip timing column: Jump from column 7 to column 5 (skip column 6)
    - Reserved module handling: Skip finders, separators, timing, alignment, format areas
    - Bit order: MSB first (bit 7 → bit 0) for each codeword byte
    - Places all 70 bytes (560 bits) into available modules

  Phase 6: Mask Application (qr_mask.asm - ApplyFixedMask)

  10. Apply bitmask pattern - THIS IS THE BITMASK PATTERN
    - Current implementation: Fixed mask 0 (checkerboard)
    - Mask 0 formula: (row + col) % 2 == 0
    - Application: XOR mask pattern with data modules only
    - Exempt from masking: Finders, separators, timing, alignment, format info
    - Purpose: Break up visual patterns, improve scanner readability

  Note: Full implementation would test all 8 masks and choose best penalty score, but current
  code uses fixed mask 0 for testing

  Phase 7: Format Information (qr_format.asm - WriteFormatInfo)

  11. Encode format bits
    - ECC Level: L (01 in binary)
    - Mask pattern: 0 (000 in binary)
    - Combined: 5 bits of format data
  12. Apply BCH error correction
    - Generates 10 BCH error correction bits
    - Total: 15-bit format code
  13. Apply format mask (0x5412)
    - XOR with fixed mask pattern for format info
    - Different from data mask pattern
  14. Write to two locations
    - Copy 1: Around top-left finder (split into two parts)
    - Copy 2: Top-right and bottom-left (redundant copy)
    - Redundancy helps if part of QR code is damaged

  Phase 8: Tile Conversion (qr_display.asm)

  15. Convert matrix to Game Boy tiles
    - QR matrix is bit-packed (8 modules per byte)
    - Game Boy uses 2bpp tiles (8×8 pixels, 16 bytes per tile)
    - Converts 29×29 matrix → 4×4 tile grid (16 tiles)
    - Streams tiles to VRAM at $8000
  16. Display on screen
    - Centers QR code on Game Boy screen (160×144 pixels)
    - Uses tilemap at $9800 to position tiles
    - Final visual output
