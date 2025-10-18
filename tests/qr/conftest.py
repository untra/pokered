"""
Pytest configuration and shared fixtures for QR code tests
"""
import pytest
from pathlib import Path


@pytest.fixture
def fixtures_dir():
    """Return path to test fixtures directory"""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_urls():
    """Sample test URLs for QR code generation"""
    return [
        "HTTP://GBQR.CO/GAME01/AB/001C4EX",  # Bulbasaur, TID 0xABC4
        "HTTP://GBQR.CO/GAME01/00/09600EX",  # Charmander, TID 0x0096
        "HTTP://GBQR.CO/GAME01/FF/007FFEX",  # Squirtle, TID 0xFF7F
        "HTTP://GBQR.CO/GAME01/12/09534EX",  # Pikachu, TID 0x1234
    ]


@pytest.fixture
def qr_constants():
    """QR Code V3-L specifications"""
    return {
        "version": 3,
        "size": 29,  # 29x29 modules
        "error_level": "L",
        "data_capacity": 44,  # bytes
        "ecc_codewords": 26,  # bytes
        "total_codewords": 70,  # 44 + 26
        "blocks": 1,
        "alignment_position": (20, 20),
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
