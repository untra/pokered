"""
Pytest configuration and shared fixtures for QR code tests
"""
import pytest
from pathlib import Path

from tools.qr_version_metadata import DEFAULT_VERSION_ID, get_version


@pytest.fixture
def fixtures_dir():
    """Return path to test fixtures directory"""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_urls():
    """Sample test URLs for QR code generation"""
    return [
        "HTTP://GBQR.US/GAME01/ABC4/001C4E",  # Bulbasaur, TID 0xABC4, payload $00,$1C,$4E
        "HTTP://GBQR.US/GAME01/0096/00600E",  # Charmander, TID 0x0096
        "HTTP://GBQR.US/GAME01/FF7F/007FFE",  # Squirtle, TID 0xFF7F
        "HTTP://GBQR.US/GAME01/1234/09534E",  # Pikachu, TID 0x1234
    ]


@pytest.fixture
def qr_metadata():
    """
    Factory fixture that returns QR metadata for a specific version

    Usage:
        def test_example(qr_metadata):
            meta = qr_metadata(3)  # Get V3 metadata
            assert meta.version_id == 3
    """
    def _get_metadata(version_id: int):
        return get_version(version_id)
    return _get_metadata


@pytest.fixture
def qr_constants():
    """QR Code V3-L specifications (backward compatibility)"""
    meta = get_version(DEFAULT_VERSION_ID)
    return {
        "version": meta.version_id,
        "size": meta.module_count,  # modules per side
        "error_level": "L",
        "data_capacity": meta.data_codewords,  # bytes
        "ecc_codewords": meta.ecc_codewords,  # bytes
        "total_codewords": meta.total_codewords,
        "blocks": meta.block_count,
        "alignment_centers": meta.alignment_centers,
        "tile_width": meta.tile_width,
        "tile_height": meta.tile_height,
    }


@pytest.fixture
def alphanumeric_table():
    """
    Alphanumeric encoding table for QR codes
    Maps characters to their alphanumeric mode values (0-44)
    """
    # 0-9 -> 0-9
    # A-Z -> 10-35
    # Space -> 36
    # $ % * + - . / : -> 37-44
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
    return {char: idx for idx, char in enumerate(chars)}
