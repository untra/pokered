#!/usr/bin/env python3
"""
Generate GF(256) Tables for Reed-Solomon Error Correction

This script generates the Galois Field arithmetic tables required for QR code
Reed-Solomon error correction and emits versioned generator polynomials for
Level L targets (Versions 3, 5, and 11). The resulting assembly can be included
directly in the Game Boy build.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from qr_version_metadata import QRVersionMetadata, iter_versions


class GF256:
    """
    Galois Field GF(2^8) arithmetic using primitive polynomial 0x11D.

    QR codes operate in this field with generator element α = 2.
    """

    def __init__(self, prim_poly: int = 0x11D, generator: int = 2) -> None:
        self.prim_poly = prim_poly
        self.generator = generator

        # Generate log (base α) and extended antilog tables
        self.gf_log = [0] * 256
        self.gf_exp = [1] * 512  # Extended to avoid modulo during lookup

        x = 1
        for i in range(255):
            self.gf_exp[i] = x
            self.gf_log[x] = i
            x = self._gf_mult_simple(x, self.generator)

        for i in range(255, 512):
            self.gf_exp[i] = self.gf_exp[i - 255]

    def _gf_mult_simple(self, x: int, y: int) -> int:
        """Multiply two GF elements via shift/XOR (used for table setup)."""
        if x == 0 or y == 0:
            return 0

        result = 0
        while y:
            if y & 1:
                result ^= x
            x <<= 1
            if x & 0x100:
                x ^= self.prim_poly
            y >>= 1

        return result & 0xFF

    def gf_mult(self, x: int, y: int) -> int:
        """Multiply two GF elements using log/antilog tables."""
        if x == 0 or y == 0:
            return 0
        return self.gf_exp[self.gf_log[x] + self.gf_log[y]]

    def gf_poly_mult(self, p1: Sequence[int], p2: Sequence[int]) -> list[int]:
        """Multiply two polynomials over GF(256)."""
        result = [0] * (len(p1) + len(p2) - 1)

        for i, coef1 in enumerate(p1):
            for j, coef2 in enumerate(p2):
                result[i + j] ^= self.gf_mult(coef1, coef2)

        return result

    def generate_generator_polynomial(self, ecc_symbols: int) -> list[int]:
        """
        Generate the Reed-Solomon generator polynomial for nsym error symbols.

        g(x) = (x - α^0)(x - α^1)...(x - α^(nsym-1))
        """
        poly = [1]
        for i in range(ecc_symbols):
            factor = [1, self.gf_exp[i]]
            poly = self.gf_poly_mult(poly, factor)
        return poly


def format_asm_bytes(data: Sequence[int], bytes_per_line: int = 16, indent: str = "\t") -> str:
    """Format a byte array as RGBDS db statements with comments."""
    lines: list[str] = []
    for i in range(0, len(data), bytes_per_line):
        chunk = data[i:i + bytes_per_line]
        hex_bytes = ", ".join(f"${b:02X}" for b in chunk)
        start = i
        end = min(i + bytes_per_line - 1, len(data) - 1)
        lines.append(f"{indent}db {hex_bytes}  ; Bytes {start}-{end}")
    return "\n".join(lines)


@dataclass(frozen=True)
class GeneratorSpec:
    """Metadata describing a generator polynomial that should be emitted."""

    label: str
    version_label: str
    version: int
    error_level: str
    ecc_symbols: int
    comment: str
    block_count: int

    @property
    def length_label(self) -> str:
        return f"{self.label}Length"

    @property
    def end_label(self) -> str:
        return f"{self.label}End"


def build_generator_specs() -> tuple[GeneratorSpec, ...]:
    """Derive generator metadata from QR version descriptors."""

    specs: list[GeneratorSpec] = []
    for meta in iter_versions():
        if not meta.rs_blocks:
            raise ValueError(f"Version {meta.version_id} missing RS block data")

        first_block = meta.rs_blocks[0]
        # For now we assume uniform ECC per block (true for Level L targets here)
        if any(block.ecc_codewords != first_block.ecc_codewords for block in meta.rs_blocks):
            raise ValueError(
                f"Version {meta.version_id} has mixed ECC block sizes; "
                "generator emission needs explicit handling."
            )

        if meta.block_count == 1:
            comment = f"{first_block.data_codewords} data + {first_block.ecc_codewords} ECC (single block)"
        else:
            comment = (
                f"{meta.block_count} blocks × "
                f"({first_block.data_codewords} data + {first_block.ecc_codewords} ECC)"
            )

        specs.append(
            GeneratorSpec(
                label=f"QRGeneratorPoly_V{meta.version_id}_L",
                version_label=meta.version_label,
                version=meta.version_id,
                error_level="L",
                ecc_symbols=first_block.ecc_codewords,
                comment=comment,
                block_count=meta.block_count,
            )
        )

    # Ensure deterministic ordering (by version id)
    specs.sort(key=lambda spec: spec.version)
    return tuple(specs)


GENERATOR_SPECS: tuple[GeneratorSpec, ...] = build_generator_specs()


def render_generator_polynomials(gf: GF256) -> list[str]:
    """Render all generator polynomials and helper tables."""
    lines: list[str] = [
        "",
        "; ============================================================",
        "; Generator Polynomials (Versioned Level L)",
        "; ============================================================",
        f"; Entries generated: {len(GENERATOR_SPECS)} polynomials for versions: "
        + ", ".join(f"V{spec.version}" for spec in GENERATOR_SPECS),
        "",
    ]

    # Define version IDs if not already defined
    for spec in GENERATOR_SPECS:
        lines.extend([
            f"IF !DEF({spec.version_label})",
            f"    DEF {spec.version_label} EQU {GENERATOR_SPECS.index(spec)}",
            "ENDC",
        ])
    lines.append("")

    lines.append(f"DEF GeneratorPolynomialCount EQU {len(GENERATOR_SPECS)}")
    lines.append("")

    # Pointer table
    lines.append("; Pointer table (one entry per polynomial)")
    lines.append("GeneratorPolynomialPointers::")
    for spec in GENERATOR_SPECS:
        lines.append(f"    dw {spec.label}")
    lines.append("")

    # Length table
    lines.append("; Polynomial lengths (bytes)")
    lines.append("GeneratorPolynomialLengths::")
    for spec in GENERATOR_SPECS:
        lines.append(f"    db {spec.length_label}")
    lines.append("")

    # Version ID table
    lines.append("; Version identifiers (matches qr_versions.asm enum)")
    lines.append("GeneratorPolynomialVersionIds::")
    for spec in GENERATOR_SPECS:
        lines.append(f"    db {spec.version_label}")
    lines.append("")

    # Polynomial data
    for spec in GENERATOR_SPECS:
        lines.extend(render_single_generator(gf, spec))

    return lines


def render_single_generator(gf: GF256, spec: GeneratorSpec) -> list[str]:
    """Render a single generator polynomial block."""
    polynomial = gf.generate_generator_polynomial(spec.ecc_symbols)
    assert len(polynomial) == spec.ecc_symbols + 1

    lines = [
        f"; Generator polynomial for Version {spec.version} Level {spec.error_level}",
        f"; {spec.comment}",
        f"{spec.label}::",
        format_asm_bytes(polynomial),
        f"{spec.end_label}::",
        f"DEF {spec.length_label} EQU {spec.end_label} - {spec.label}",
        "",
    ]
    return lines


def render_verification_footer(gf: GF256) -> list[str]:
    """Render verification details useful for sanity checks."""
    return [
        "",
        "; ============================================================",
        "; Verification Data",
        "; ============================================================",
        f"; GF log table entries: {len(gf.gf_log)}",
        f"; GF exp table entries: {len(gf.gf_exp)}",
        "",
        "; Test vectors:",
        f";   gf_mult(2, 3) = {gf.gf_mult(2, 3)} (expected: 6)",
        f";   gf_mult(53, 185) = {gf.gf_mult(53, 185)} (expected: 234)",
        f";   gf_mult(1, x) = x for all x",
        f";   gf_mult(0, x) = 0 for all x",
        "",
    ]


def generate_asm_file(output_path: Path) -> None:
    """Generate the assembly include file with GF tables and polynomials."""
    gf = GF256(prim_poly=0x11D, generator=2)

    lines = [
        "; QR Code Reed-Solomon ECC Tables",
        "; Auto-generated by tools/qr_gen_gf256_tables.py",
        "; DO NOT EDIT MANUALLY",
        "",
        "; These tables are used for Reed-Solomon error correction across QR",
        "; versions (Level L). The implementation uses GF(256) arithmetic with",
        "; primitive polynomial 0x11D (x^8 + x^4 + x^3 + x^2 + 1).",
        "",
        "",
        "; ============================================================",
        "; GF(256) Logarithm Table",
        "; ============================================================",
        "; Returns the power p such that 2^p = x (in GF(256))",
        "; Used for GF multiplication: gf_mult(a,b) = gf_exp[gf_log[a] + gf_log[b]]",
        "; Note: gf_log[0] is undefined and set to 0 by convention",
        "",
        "GFLog::",
        format_asm_bytes(gf.gf_log),
        "",
        "",
        "; ============================================================",
        "; GF(256) Antilogarithm (Exponent) Table",
        "; ============================================================",
        "; Returns 2^x (in GF(256))",
        "; Table is extended to 512 bytes to avoid modulo operations:",
        "; gf_exp[i] = gf_exp[i + 255] for all i",
        "",
        "GFExp::",
        format_asm_bytes(gf.gf_exp[:256]),
        "",
        "\t; Extended portion (allows lookup without modulo)",
        format_asm_bytes(gf.gf_exp[256:512]),
    ]

    lines.extend(render_generator_polynomials(gf))
    lines.extend(render_verification_footer(gf))

    output_path.write_text("\n".join(lines) + "\n")

    print(f"Generated GF(256) tables: {output_path}")
    print(f"  - GF log table: {len(gf.gf_log)} bytes")
    print(f"  - GF exp table: {len(gf.gf_exp)} bytes")
    print(f"  - Generator polynomials emitted: {len(GENERATOR_SPECS)}")


def main() -> None:
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    output_path = project_root / "data" / "qr" / "qr_ecc_tables.asm"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    generate_asm_file(output_path)

    rel = output_path.relative_to(project_root)
    print()
    print("Include this file in your assembly code:")
    print(f'  INCLUDE "{rel}"')


if __name__ == "__main__":
    main()
