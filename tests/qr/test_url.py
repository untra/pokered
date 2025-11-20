"""
Tests for QR Code URL Builder

This module tests the URL building functionality for QR code generation.
The URL builder creates shareable URLs from Pokédex entries without requiring
actual QR code generation - it's pure string formatting and validation.

URL Format: HTTP://GBQR.US/[6HEX]/[2HEX]/[ADDITIONAL]
Example:    HTTP://GBQR.US/GAME01/ABC4/001C4E

Max Length: 47 characters (QR Version 3, Error Level L)

Test Strategy:
1. Unit tests for helper functions (ByteToHex, ByteToDec3)
2. Integration tests for BuildQRURL
3. Edge case tests (min/max values, length validation)
4. Game Boy harness tests (actual ROM execution)
5. Parameterized tests for V3
"""

import pytest
from pathlib import Path

from tools.qr_version_metadata import DEFAULT_VERSION_ID, get_version

DEFAULT_VERSION = get_version(DEFAULT_VERSION_ID)
MAX_CHARS = DEFAULT_VERSION.max_chars

# Version IDs for parameterized tests (V3 only)
V3_ONLY = [3]


class TestByteToHex:
    """
    Tests for ByteToHex function

    Converts a byte to 2-character hex string (e.g., 0xAB → "AB")
    """

    def test_zero(self):
        """Test conversion of 0x00 → "00" """
        # Expected: byte 0x00 converts to "00"
        assert self.byte_to_hex(0x00) == "00"

    def test_single_digit(self):
        """Test conversion of 0x0F → "0F" """
        assert self.byte_to_hex(0x0F) == "0F"

    def test_two_digits(self):
        """Test conversion of 0xAB → "AB" """
        assert self.byte_to_hex(0xAB) == "AB"

    def test_max_value(self):
        """Test conversion of 0xFF → "FF" """
        assert self.byte_to_hex(0xFF) == "FF"

    def test_lowercase_not_used(self):
        """Ensure hex uses uppercase (A-F, not a-f)"""
        result = self.byte_to_hex(0xAB)
        assert result == "AB", "Hex must be uppercase"
        assert result != "ab", "Lowercase hex not allowed"

    def test_trainer_id_examples(self):
        """Test with realistic trainer ID byte values"""
        assert self.byte_to_hex(0x12) == "12"
        assert self.byte_to_hex(0x34) == "34"
        assert self.byte_to_hex(0x42) == "42"
        assert self.byte_to_hex(0xC4) == "C4"

    @staticmethod
    def byte_to_hex(value: int) -> str:
        """
        Python reference implementation of ByteToHex

        This mirrors the expected behavior of the Z80 assembly version.

        Args:
            value: Byte value (0-255)

        Returns:
            2-character uppercase hex string
        """
        return f"{value:02X}"


class TestByteToDec3:
    """
    Tests for ByteToDec3 function

    Converts a byte to 3-digit decimal string (e.g., 1 → "001", 151 → "151")
    """

    def test_zero(self):
        """Test conversion of 0 → "000" """
        assert self.byte_to_dec3(0) == "000"

    def test_single_digit(self):
        """Test conversion of 1 → "001" """
        assert self.byte_to_dec3(1) == "001"

    def test_two_digits(self):
        """Test conversion of 25 → "025" """
        assert self.byte_to_dec3(25) == "025"

    def test_three_digits(self):
        """Test conversion of 151 → "151" """
        assert self.byte_to_dec3(151) == "151"

    def test_max_value(self):
        """Test conversion of 255 → "255" """
        assert self.byte_to_dec3(255) == "255"

    def test_pokemon_species_examples(self):
        """Test with realistic Pokémon species numbers"""
        # Bulbasaur
        assert self.byte_to_dec3(1) == "001"
        # Charmander
        assert self.byte_to_dec3(4) == "004"
        # Pikachu
        assert self.byte_to_dec3(25) == "025"
        # Mew
        assert self.byte_to_dec3(151) == "151"

    def test_zero_padding(self):
        """Ensure leading zeros are always present"""
        # Single digit should have 2 leading zeros
        assert self.byte_to_dec3(5) == "005"
        # Two digits should have 1 leading zero
        assert self.byte_to_dec3(42) == "042"
        # Three digits should have no leading zeros
        assert self.byte_to_dec3(100) == "100"

    @staticmethod
    def byte_to_dec3(value: int) -> str:
        """
        Python reference implementation of ByteToDec3

        Args:
            value: Byte value (0-255)

        Returns:
            3-character decimal string with leading zeros
        """
        return f"{value:03d}"


class TestBuildQRURL:
    """
    Tests for BuildQRURL function

    Builds complete QR code URL from game data:
    - wPokedexNum: Pokémon species (1-151)
    - wPlayerID: Trainer ID (2 bytes)

    Output format: HTTP://GBQR.US/GAME01/{playerID}/{species:03d}{tid_low:02X}E
    Example: HTTP://GBQR.US/GAME01/ABC4/001C4E (33 chars)
    """

    def test_bulbasaur_example(self):
        """
        Test Case 1 from qr_url.asm documentation

        Input:  wPokedexNum = 1, wPlayerID = 0xABC4
        Output: "HTTP://GBQR.US/GAME01/ABC4/001C4E"
        Length: 33
        """
        url = self.build_qr_url(species=1, trainer_id=0xABC4)
        assert url == "HTTP://GBQR.US/GAME01/ABC4/001C4E"
        assert len(url) == 33

    def test_mew_example(self):
        """
        Test Case 2 from qr_url.asm documentation

        Input:  wPokedexNum = 151, wPlayerID = 0x4242
        Output: "HTTP://GBQR.US/GAME01/4242/15142E"
        Length: 33
        """
        url = self.build_qr_url(species=151, trainer_id=0x4242)
        assert url == "HTTP://GBQR.US/GAME01/4242/15142E"
        assert len(url) == 33

    def test_charmander_example(self):
        """
        Test Case 3 from qr_url.asm documentation

        Input:  wPokedexNum = 4, wPlayerID = 0x0096
        Output: "HTTP://GBQR.US/GAME01/0096/00496E"
        Length: 33
        """
        url = self.build_qr_url(species=4, trainer_id=0x0096)
        assert url == "HTTP://GBQR.US/GAME01/0096/00496E"
        assert len(url) == 33

    def test_pikachu_example(self):
        """
        Test Pikachu (#25) with Trainer ID 0x1234

        Input:  wPokedexNum = 25, wPlayerID = 0x1234
        Output: "HTTP://GBQR.US/GAME01/1234/02534E"
        Length: 33
        """
        url = self.build_qr_url(species=25, trainer_id=0x1234)
        assert url == "HTTP://GBQR.US/GAME01/1234/02534E"
        assert len(url) == 33

    def test_min_values(self):
        """Test with minimum valid values"""
        # Species 0 (MissingNo, technically), Trainer ID 0x0000
        url = self.build_qr_url(species=0, trainer_id=0x0000)
        assert url == "HTTP://GBQR.US/GAME01/0000/00000E"
        assert len(url) == 33

    def test_max_values(self):
        """Test with maximum valid values"""
        # Species 255 (max byte), Trainer ID 0xFFFF
        url = self.build_qr_url(species=255, trainer_id=0xFFFF)
        assert url == "HTTP://GBQR.US/GAME01/FFFF/255FFE"
        assert len(url) == 33

    def test_url_components(self):
        """Verify each component is in the correct position"""
        url = self.build_qr_url(species=1, trainer_id=0xABC4)

        # Break down the URL
        # HTTP://GBQR.US/GAME01/ABC4/001C4E
        # 0-19: HTTP://GBQR.US/GAME0
        # 20: 1 (operation)
        # 21: /
        # 22-25: ABC4 (full trainer ID)
        # 26: /
        # 27-29: 001 (species as 3-digit decimal)
        # 30-31: C4 (TID low byte)
        # 32: E (suffix)

        assert url[0:20] == "HTTP://GBQR.US/GAME0"
        assert url[20] == "1"  # Operation
        assert url[21] == "/"
        assert url[22:26] == "ABC4"  # Full trainer ID
        assert url[26] == "/"
        assert url[27:30] == "001"  # Species (1)
        assert url[30:32] == "C4"  # Trainer ID low byte (0xC4)
        assert url[32] == "E"  # Suffix

    @pytest.mark.parametrize("version_id", V3_ONLY)
    def test_length_under_limit(self, version_id):
        """Ensure all generated URLs are under version-specific character limit"""
        version = get_version(version_id)
        max_chars = version.max_chars

        # Test a variety of values
        test_cases = [
            (1, 0xABC4),
            (151, 0x4242),
            (25, 0x1234),
            (0, 0x0000),
            (255, 0xFFFF),
            (100, 0x5555),
        ]

        for species, trainer_id in test_cases:
            url = self.build_qr_url(species, trainer_id)
            assert len(url) <= max_chars, (
                f"V{version_id}: URL too long: {len(url)} chars (max {max_chars}) "
                f"for species={species}, tid={trainer_id:04X}"
            )

    def test_all_pokemon_species(self):
        """Test all valid Pokémon species (1-151) with random trainer IDs"""
        # Use a fixed trainer ID for deterministic testing
        trainer_id = 0x1234

        for species in range(1, 152):  # 1 to 151 inclusive
            url = self.build_qr_url(species, trainer_id)

            # Verify URL format
            assert url.startswith("HTTP://GBQR.US/GAME01/1234/")
            assert url.endswith("E")
            assert len(url) == 33

    def test_url_is_alphanumeric_compatible(self):
        """Ensure URL only contains QR alphanumeric mode characters"""
        # QR Alphanumeric mode supports: 0-9, A-Z, space, $%*+-./:
        # Our URLs should only use: 0-9, A-Z, /, :, .

        url = self.build_qr_url(species=1, trainer_id=0xABC4)

        allowed_chars = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $/+-.:")
        for char in url:
            assert char in allowed_chars, f"Character '{char}' not in QR alphanumeric set"

    @staticmethod
    def build_qr_url(species: int, trainer_id: int) -> str:
        """
        Python reference implementation of BuildQRURL

        This mirrors the expected behavior of the Z80 assembly version.

        URL Format: {QR_BASE_URL}{op}/{playerID_hex}/{payload_hex}
        Example: HTTP://GBQR.US/GAME01/ABC4/001C4E

        Args:
            species: Pokémon species number (0-255)
            trainer_id: Trainer ID as 16-bit value (0x0000-0xFFFF)

        Returns:
            Complete URL string (33 chars for standard Pokemon URL)
        """
        # Base URL (20 chars) + operation
        base_url = "HTTP://GBQR.US/GAME0"
        operation = "1"  # Default operation for Pokemon sharing

        # Player ID as 4 hex digits
        player_id_hex = f"{trainer_id:04X}"

        # Payload format: {species:03d}{tid_low:02X}E
        # - species as 3-digit decimal (001, 151, etc.)
        # - trainer ID low byte as 2-char hex
        # - 'E' suffix
        tid_low = trainer_id & 0xFF
        payload = f"{species:03d}{tid_low:02X}E"

        # Concatenate URL
        url = f"{base_url}{operation}/{player_id_hex}/{payload}"

        return url


class TestURLConfiguration:
    """
    Tests for configurable URL builder

    These tests verify that the URL builder can be customized for different
    use cases (different game versions, extra data, etc.)
    """

    def test_custom_game_constant(self):
        """Test building URL with custom game version identifier"""
        # Instead of "GAME0", use "BLUE0" for Pokémon Blue
        url = self.build_qr_url_custom(
            species=1,
            trainer_id=0xABC4,
            base_url="HTTP://GBQR.US/BLUE0"
        )
        assert "BLUE0" in url
        assert len(url) == 33

    def test_custom_extra_suffix(self):
        """Test building URL with different operation"""
        # Operation '2' instead of '1'
        url = self.build_qr_url_custom(
            species=1,
            trainer_id=0xABC4,
            operation="2"
        )
        assert "/GAME02/" in url
        assert len(url) == 33

    def test_different_game_versions(self):
        """Test URLs for different Pokémon versions"""
        base_urls = [
            "HTTP://GBQR.US/RED00",
            "HTTP://GBQR.US/BLUE0",
            "HTTP://GBQR.US/YELW0"
        ]

        for base_url in base_urls:
            url = self.build_qr_url_custom(
                species=25,
                trainer_id=0x1234,
                base_url=base_url
            )
            assert base_url[15:20] in url  # Check game ID portion
            assert len(url) == 33

    @staticmethod
    def build_qr_url_custom(
        species: int,
        trainer_id: int,
        base_url: str = "HTTP://GBQR.US/GAME0",
        operation: str = "1"
    ) -> str:
        """
        Configurable URL builder for testing customization

        Args:
            species: Pokémon species number
            trainer_id: Trainer ID (16-bit)
            base_url: Base URL including game ID (20 chars)
            operation: Operation character (1 char)

        Returns:
            Complete URL string (33 chars)
        """
        assert len(base_url) == 20, f"Base URL must be 20 characters, got {len(base_url)}"
        assert len(operation) == 1, "Operation must be 1 character"

        tid_low = trainer_id & 0xFF
        player_id_hex = f"{trainer_id:04X}"
        payload = f"{species:03d}{tid_low:02X}E"

        url = f"{base_url}{operation}/{player_id_hex}/{payload}"

        return url


class TestURLLengthValidation:
    """
    Tests for URL length validation (V3 only).

    QR V3 alphanumeric payload limit: 47 characters.
    """

    @pytest.mark.parametrize("version_id", V3_ONLY)
    def test_standard_url_within_limit(self, version_id):
        """Standard URLs should be well under version-specific character limit"""
        version = get_version(version_id)
        url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"
        assert len(url) == 33
        assert len(url) <= version.max_chars, (
            f"V{version_id}: URL length {len(url)} exceeds max {version.max_chars}"
        )

    @pytest.mark.parametrize("version_id", V3_ONLY)
    def test_max_length_url(self, version_id):
        """Test with maximum length values to ensure still under limit"""
        version = get_version(version_id)
        # Species 255 = 3 digits, Trainer ID 0xFFFF = 4 hex chars
        url = "HTTP://GBQR.US/GAME01/FFFF/255FFE"
        assert len(url) == 33
        assert len(url) <= version.max_chars

    @pytest.mark.parametrize("version_id", V3_ONLY)
    def test_url_length_budget(self, version_id):
        """Verify character budget breakdown for each version"""
        version = get_version(version_id)
        url = "HTTP://GBQR.US/GAME01/ABC4/001C4E"

        # Character budget from spec:
        # HTTP://GBQR.US/GAME0 = 20 chars (base URL)
        # 1                    =  1 char  (operation)
        # /                    =  1 char
        # ABC4                 =  4 chars (player ID)
        # /                    =  1 char
        # 001C4E               =  6 chars (payload)
        # Total: 33 chars

        assert url[:20] == "HTTP://GBQR.US/GAME0"
        assert len("ABC4") == 4  # Player ID
        assert len("001C4E") == 6  # Payload
        assert len(url) == 33

        # Verify we have room for expansion (version-dependent)
        remaining = version.max_chars - len(url)
        # V3-L can hold 77 alphanumeric chars, we use 33, leaving 44
        expected_remaining = 44
        assert remaining == expected_remaining, (
            f"V{version_id}: Expected {expected_remaining} chars remaining, got {remaining}"
        )


# Integration tests with Game Boy harness will be added separately
# in test_assembly_integration.py once the assembly implementation is complete


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
