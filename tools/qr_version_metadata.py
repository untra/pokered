"""
Shared QR version metadata consumed by tooling and tests.

This module mirrors the data embedded in data/qr/qr_versions.asm. Keeping a
single Python source of truth avoids hard-coding Version 3 assumptions in
fixtures or generators while Phase 1 transitions to descriptor-driven logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Tuple


@dataclass(frozen=True)
class RSBlock:
    """Descriptor for a Reed-Solomon block layout (data + ECC codewords)."""

    data_codewords: int
    ecc_codewords: int


@dataclass(frozen=True)
class QRVersionMetadata:
    """Aggregated metadata for a QR version at Level L."""

    version_id: int
    version_label: str
    module_count: int
    quiet_zone_modules: int
    matrix_bytes: int
    data_codewords: int
    ecc_codewords: int
    total_codewords: int
    charcount_bits: int
    max_chars: int
    tile_width: int
    tile_height: int
    tile_buffer_bytes: int
    rs_blocks: Tuple[RSBlock, ...]
    alignment_centers: Tuple[int, ...]
    flags: Tuple[str, ...]

    @property
    def block_count(self) -> int:
        return len(self.rs_blocks)


DEFAULT_VERSION_ID = 3

QR_VERSION_METADATA: Dict[int, QRVersionMetadata] = {
    3: QRVersionMetadata(
        version_id=3,
        version_label="QR_VERSION_ID_V3",
        module_count=29,
        quiet_zone_modules=4,
        matrix_bytes=106,
        data_codewords=44,
        ecc_codewords=26,
        total_codewords=70,
        charcount_bits=9,
        max_chars=47,
        tile_width=4,
        tile_height=4,
        tile_buffer_bytes=256,
        rs_blocks=(RSBlock(44, 26),),
        alignment_centers=(20,),  # Single alignment pattern at center
        flags=("runtime", "dmg"),
    ),
}


def iter_versions() -> Iterable[QRVersionMetadata]:
    """Return metadata for all defined QR versions."""
    return QR_VERSION_METADATA.values()


def get_version(version_id: int) -> QRVersionMetadata:
    """Look up metadata for a specific QR version."""
    return QR_VERSION_METADATA[version_id]
