"""
Utilities for reading rgbds .sym files inside QR tests.

The QR test ROM frequently shuffles WRAM layout, so tests should
resolve addresses dynamically instead of hard-coding them.
"""
from functools import lru_cache
from pathlib import Path
from typing import Dict


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROM = REPO_ROOT / "qr_test_v3.gbc"


def _resolve_sym_path(rom_or_sym: Path) -> Path:
    """
    Normalize a ROM or .sym path to an absolute .sym file.
    """
    path = Path(rom_or_sym)
    if not path.is_absolute():
        path = REPO_ROOT / path
    if path.suffix.lower() != ".sym":
        path = path.with_suffix(".sym")
    return path


@lru_cache(maxsize=8)
def _load_symbol_table_cached(sym_path_str: str) -> Dict[str, int]:
    """
    Parse the given .sym file and cache the result.
    """
    sym_path = Path(sym_path_str)
    if not sym_path.exists():
        raise FileNotFoundError(f"Symbol file not found: {sym_path}")

    symbols: Dict[str, int] = {}
    with sym_path.open() as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith(";"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            addr_token, name = parts[0], parts[1]
            if ":" in addr_token:
                _, addr_token = addr_token.split(":", 1)
            try:
                symbols[name] = int(addr_token, 16)
            except ValueError:
                continue
    return symbols


def load_symbol_table(rom_path: Path = DEFAULT_ROM) -> Dict[str, int]:
    """
    Return a copy of the parsed symbol table for the given ROM or .sym file.
    """
    sym_path = _resolve_sym_path(rom_path)
    return dict(_load_symbol_table_cached(str(sym_path)))


def get_symbol_address(symbol_name: str, rom_path: Path = DEFAULT_ROM) -> int:
    """
    Look up a symbol address (bankless) from the QR test ROM symbols.
    """
    table = load_symbol_table(rom_path)
    try:
        return table[symbol_name]
    except KeyError as exc:
        raise KeyError(f"Symbol '{symbol_name}' not found in {rom_path}") from exc
