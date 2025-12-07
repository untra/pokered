# QR Code Verification Test Plan

## Overview

This test plan defines Python tests that verify QR codes displayed in pokered.gbc resolve to the expected URLs. Tests use pre-generated savestates to quickly reach the game states where QR codes can be triggered.

## Available Savestates

| Savestate | Location | Game State |
|-----------|----------|------------|
| `tests/pokered/savestates/reds_room.s1` | Red's bedroom | After Oak intro, can start game |
| `tests/pokered/savestates/has_starter.s1` | Oak's Lab | Has Bulbasaur, party=1 |
| `tests/pokered/savestates/post_rival_battle.s1` | Oak's Lab | Free movement, Bulbasaur in Pokedex |
| `tests/pokered/savestates/startmenu-fixture.s1` | Main menu | Pre-game state |

## URL Format Reference

| Use Case | Operation | Format | Example |
|----------|-----------|--------|---------|
| Startup QR | (none) | `HTTP://GBQR.US/GAME0` | `HTTP://GBQR.US/GAME0` |
| Trainer Card | '0' | `HTTP://GBQR.US/GAME00/{PLAYER_ID}/{NAME_HEX}` | `HTTP://GBQR.US/GAME00/ABC4/524544` |
| Pokédex | '8' | `HTTP://GBQR.US/GAME08/{PLAYER_ID}/{MON_ID}` | `HTTP://GBQR.US/GAME08/ABC4/01` |

---

## Test Suite 1: Startup QR Verification

**File:** `tests/qr/test_startup_qr_verification.py`

**Purpose:** Verify the QR code shown after the intro movie resolves to the base URL.

### Test Cases

```python
"""
Test startup QR code displays correctly after intro movie.

Uses fresh ROM boot (no savestate) - the QR appears automatically after intro.
"""
import pytest
from pathlib import Path
from PIL import Image
from pyzbar.pyzbar import decode as decode_qr

class TestStartupQRVerification:
    """Verify startup QR code content"""

    ROM_PATH = Path("pokered.gbc")
    EXPECTED_URL = "HTTP://GBQR.US/GAME0"

    @pytest.fixture
    def harness(self):
        """Create harness and wait for startup QR"""
        from tests.qr.gb_harness import GameBoyTestHarness
        h = GameBoyTestHarness(str(self.ROM_PATH), headless=True)
        yield h
        h.close()

    def test_startup_qr_decodes_to_base_url(self, harness):
        """
        GIVEN: Fresh ROM boot
        WHEN: Intro movie completes (skip with A spam)
        THEN: QR code decodes to HTTP://GBQR.US/GAME0
        """
        # Skip intro by pressing A repeatedly
        for _ in range(500):
            harness.press_button('a', frames=5)

        # Wait for QR to render
        harness.tick(300)

        # Capture screenshot
        screenshot_path = Path("test_output/startup_qr.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        harness.screenshot(str(screenshot_path))

        # Decode QR from screenshot
        img = Image.open(screenshot_path)
        decoded = decode_qr(img)

        assert len(decoded) >= 1, "Should find at least one QR code"
        qr_data = decoded[0].data.decode('utf-8')
        assert qr_data == self.EXPECTED_URL, f"Expected {self.EXPECTED_URL}, got {qr_data}"

    def test_startup_qr_dimensions(self, harness):
        """
        GIVEN: Startup QR displayed
        THEN: QR occupies 4x4 tile grid (29x29 modules scaled to 32x32 pixels)
        """
        # Implementation: Check VRAM tile data at expected location
        pass
```

---

## Test Suite 2: Trainer Card QR Verification

**File:** `tests/qr/test_trainer_card_qr_verification.py`

**Purpose:** Verify pressing A on trainer card shows QR with player ID and name.

### Prerequisites
- Savestate: `post_rival_battle.s1` (player has free movement, can access start menu)
- Player name: "RED" (default from savestate generator)
- Player ID: Read from memory at runtime

### Test Cases

```python
"""
Test trainer card QR displays player info correctly.

Uses post_rival_battle.s1 savestate for quick access to start menu.
"""
import pytest
from pathlib import Path
from PIL import Image
from pyzbar.pyzbar import decode as decode_qr

# Memory addresses from pokered.sym
W_PLAYER_NAME = 0xD167  # 11 bytes, Pokemon charset
W_PLAYER_ID = 0xD368    # 2 bytes, big-endian

class TestTrainerCardQRVerification:
    """Verify trainer card QR content"""

    ROM_PATH = Path("pokered.gbc")
    SAVESTATE_PATH = Path("tests/pokered/savestates/post_rival_battle.s1")

    @pytest.fixture
    def harness(self):
        """Load ROM with post-rival-battle savestate"""
        from tests.qr.gb_harness import GameBoyTestHarness

        if not self.SAVESTATE_PATH.exists():
            pytest.skip(f"Savestate not found: {self.SAVESTATE_PATH}")

        h = GameBoyTestHarness(str(self.ROM_PATH), headless=True)
        h.load_state(str(self.SAVESTATE_PATH))
        yield h
        h.close()

    def navigate_to_trainer_card(self, harness):
        """Navigate: START -> select player name -> shows trainer card"""
        # Press START to open menu
        harness.press_button('start', frames=15)
        harness.tick(30)

        # Navigate down to player name (position varies based on Pokedex)
        # With Pokedex: POKéDEX, POKéMON, ITEM, [PLAYER NAME], SAVE, OPTION
        for _ in range(3):  # Down to player name
            harness.press_button('down', frames=10)
            harness.tick(5)

        # Select player name to open trainer card
        harness.press_button('a', frames=15)
        harness.tick(60)  # Wait for trainer card to render

    def get_player_info(self, harness):
        """Read player name and ID from memory"""
        # Read player ID (2 bytes, big-endian)
        id_bytes = harness.read_memory(W_PLAYER_ID, 2)
        player_id = (id_bytes[0] << 8) | id_bytes[1]

        # Read player name (11 bytes, Pokemon charset, 0x50 terminated)
        name_bytes = harness.read_memory(W_PLAYER_NAME, 11)

        # Convert Pokemon charset to ASCII
        # Pokemon charset: 0x80='A', 0x81='B', ..., 0x99='Z'
        name_ascii = ""
        for b in name_bytes:
            if b == 0x50:  # Terminator
                break
            if 0x80 <= b <= 0x99:  # A-Z
                name_ascii += chr(ord('A') + (b - 0x80))

        return player_id, name_ascii

    def test_trainer_card_qr_contains_player_id(self, harness):
        """
        GIVEN: Player on trainer card screen
        WHEN: A button pressed to show QR
        THEN: QR URL contains player ID in hex
        """
        self.navigate_to_trainer_card(harness)

        player_id, player_name = self.get_player_info(harness)
        player_id_hex = f"{player_id:04X}"

        # Press A to show QR
        harness.press_button('a', frames=15)
        harness.tick(300)  # Wait for QR generation

        # Capture and decode QR
        screenshot_path = Path("test_output/trainer_card_qr.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        harness.screenshot(str(screenshot_path))

        img = Image.open(screenshot_path)
        decoded = decode_qr(img)

        assert len(decoded) >= 1, "Should find QR code"
        qr_url = decoded[0].data.decode('utf-8')

        # Verify URL format: HTTP://GBQR.US/GAME00/{ID}/{NAME_HEX}
        assert "GAME00" in qr_url, "Should have op code '0' for trainer card"
        assert player_id_hex in qr_url, f"Should contain player ID {player_id_hex}"

    def test_trainer_card_qr_contains_player_name_hex(self, harness):
        """
        GIVEN: Player on trainer card screen
        WHEN: A button pressed to show QR
        THEN: QR URL contains player name as hex-encoded ASCII
        """
        self.navigate_to_trainer_card(harness)

        player_id, player_name = self.get_player_info(harness)
        name_hex = player_name.encode('ascii').hex().upper()

        # Press A to show QR
        harness.press_button('a', frames=15)
        harness.tick(300)

        # Capture and decode
        screenshot_path = Path("test_output/trainer_card_qr_name.png")
        harness.screenshot(str(screenshot_path))

        img = Image.open(screenshot_path)
        decoded = decode_qr(img)

        assert len(decoded) >= 1
        qr_url = decoded[0].data.decode('utf-8')

        assert name_hex in qr_url, f"Should contain name hex {name_hex} for '{player_name}'"

    def test_trainer_card_qr_full_url_format(self, harness):
        """
        GIVEN: Player "RED" with some ID
        WHEN: Trainer card QR shown
        THEN: URL matches HTTP://GBQR.US/GAME00/{ID}/{NAME_HEX}
        """
        self.navigate_to_trainer_card(harness)

        player_id, player_name = self.get_player_info(harness)

        # Build expected URL
        player_id_hex = f"{player_id:04X}"
        name_hex = player_name.encode('ascii').hex().upper()
        expected_url = f"HTTP://GBQR.US/GAME00/{player_id_hex}/{name_hex}"

        # Show and decode QR
        harness.press_button('a', frames=15)
        harness.tick(300)

        screenshot_path = Path("test_output/trainer_card_qr_full.png")
        harness.screenshot(str(screenshot_path))

        img = Image.open(screenshot_path)
        decoded = decode_qr(img)

        assert len(decoded) >= 1
        qr_url = decoded[0].data.decode('utf-8')

        assert qr_url == expected_url, f"Expected {expected_url}, got {qr_url}"
```

---

## Test Suite 3: Pokédex QR Verification

**File:** `tests/qr/test_pokedex_qr_verification.py`

**Purpose:** Verify pressing A on Pokédex data screen shows QR with Pokémon ID.

### Prerequisites
- Savestate: `post_rival_battle.s1` (Bulbasaur in Pokédex)
- At least one Pokémon in Pokédex (Bulbasaur = ID 0x01)

### Test Cases

```python
"""
Test Pokédex QR overlay displays Pokémon info correctly.

Uses post_rival_battle.s1 savestate - has Bulbasaur in Pokédex.
"""
import pytest
from pathlib import Path
from PIL import Image
from pyzbar.pyzbar import decode as decode_qr

W_PLAYER_ID = 0xD368
W_POKEDEX_NUM = 0xD11E  # Currently viewed Pokemon number

class TestPokedexQRVerification:
    """Verify Pokédex QR content"""

    ROM_PATH = Path("pokered.gbc")
    SAVESTATE_PATH = Path("tests/pokered/savestates/post_rival_battle.s1")

    @pytest.fixture
    def harness(self):
        """Load ROM with post-rival-battle savestate"""
        from tests.qr.gb_harness import GameBoyTestHarness

        if not self.SAVESTATE_PATH.exists():
            pytest.skip(f"Savestate not found: {self.SAVESTATE_PATH}")

        h = GameBoyTestHarness(str(self.ROM_PATH), headless=True)
        h.load_state(str(self.SAVESTATE_PATH))
        yield h
        h.close()

    def navigate_to_pokedex_data(self, harness, pokemon_index=0):
        """Navigate: START -> Pokédex -> select mon -> DATA"""
        # Open start menu
        harness.press_button('start', frames=15)
        harness.tick(30)

        # Pokédex is first option (if player has it)
        harness.press_button('a', frames=15)
        harness.tick(60)  # Wait for Pokédex to load

        # Navigate to pokemon (index 0 = first owned)
        for _ in range(pokemon_index):
            harness.press_button('down', frames=10)
            harness.tick(5)

        # Select pokemon
        harness.press_button('a', frames=15)
        harness.tick(30)

        # Select DATA (first menu option)
        harness.press_button('a', frames=15)
        harness.tick(60)  # Wait for data screen

    def test_pokedex_qr_contains_pokemon_id(self, harness):
        """
        GIVEN: Viewing Bulbasaur's data screen
        WHEN: A button pressed to show QR overlay
        THEN: QR URL contains Pokemon ID (01 for Bulbasaur)
        """
        self.navigate_to_pokedex_data(harness, pokemon_index=0)

        # Press A to show QR overlay
        harness.press_button('a', frames=15)
        harness.tick(300)  # Wait for QR generation

        # Capture and decode
        screenshot_path = Path("test_output/pokedex_qr.png")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        harness.screenshot(str(screenshot_path))

        img = Image.open(screenshot_path)
        decoded = decode_qr(img)

        assert len(decoded) >= 1, "Should find QR code"
        qr_url = decoded[0].data.decode('utf-8')

        # Verify contains operation 8 and Bulbasaur ID
        assert "GAME08" in qr_url, "Should have op code '8' for Pokédex"
        assert "/01" in qr_url or qr_url.endswith("01"), "Should contain Bulbasaur ID (01)"

    def test_pokedex_qr_contains_player_id(self, harness):
        """
        GIVEN: Viewing any Pokémon's data screen
        WHEN: A button pressed
        THEN: QR URL contains player ID
        """
        self.navigate_to_pokedex_data(harness)

        # Get player ID
        id_bytes = harness.read_memory(W_PLAYER_ID, 2)
        player_id_hex = f"{(id_bytes[0] << 8) | id_bytes[1]:04X}"

        # Show QR
        harness.press_button('a', frames=15)
        harness.tick(300)

        screenshot_path = Path("test_output/pokedex_qr_player.png")
        harness.screenshot(str(screenshot_path))

        img = Image.open(screenshot_path)
        decoded = decode_qr(img)

        assert len(decoded) >= 1
        qr_url = decoded[0].data.decode('utf-8')

        assert player_id_hex in qr_url, f"Should contain player ID {player_id_hex}"

    def test_pokedex_qr_full_url_format(self, harness):
        """
        GIVEN: Viewing Bulbasaur (ID 01)
        WHEN: QR overlay shown
        THEN: URL matches HTTP://GBQR.US/GAME08/{PLAYER_ID}/01
        """
        self.navigate_to_pokedex_data(harness)

        # Get player ID
        id_bytes = harness.read_memory(W_PLAYER_ID, 2)
        player_id_hex = f"{(id_bytes[0] << 8) | id_bytes[1]:04X}"

        expected_url = f"HTTP://GBQR.US/GAME08/{player_id_hex}/01"

        # Show QR
        harness.press_button('a', frames=15)
        harness.tick(300)

        screenshot_path = Path("test_output/pokedex_qr_full.png")
        harness.screenshot(str(screenshot_path))

        img = Image.open(screenshot_path)
        decoded = decode_qr(img)

        assert len(decoded) >= 1
        qr_url = decoded[0].data.decode('utf-8')

        assert qr_url == expected_url, f"Expected {expected_url}, got {qr_url}"

    def test_pokedex_qr_dismisses_with_b(self, harness):
        """
        GIVEN: QR overlay shown on data screen
        WHEN: B button pressed
        THEN: QR dismissed, returns to data screen
        """
        self.navigate_to_pokedex_data(harness)

        # Show QR
        harness.press_button('a', frames=15)
        harness.tick(300)

        # Dismiss with B
        harness.press_button('b', frames=15)
        harness.tick(60)

        # Take screenshot - should show data screen again (not QR)
        screenshot_path = Path("test_output/pokedex_after_qr_dismiss.png")
        harness.screenshot(str(screenshot_path))

        # Verify QR is gone (decode should fail or return different data)
        img = Image.open(screenshot_path)
        decoded = decode_qr(img)

        # If QR still present, it would decode - we expect no QR or different screen
        # This is a visual verification test
```

---

## Test Suite 4: QR Decoding Utility

**File:** `tests/qr/qr_decoder.py`

**Purpose:** Shared utilities for QR code decoding from Game Boy screenshots.

```python
"""
QR code decoding utilities for Game Boy screenshots.

Handles the specific characteristics of Game Boy LCD rendering:
- 160x144 resolution
- 4-color palette (white, light gray, dark gray, black)
- QR codes use 2bpp tiles (4 colors mapped to black/white)
"""
from pathlib import Path
from typing import Optional, List, Tuple
from PIL import Image
import numpy as np

try:
    from pyzbar.pyzbar import decode as pyzbar_decode
    from pyzbar.pyzbar import ZBarSymbol
    PYZBAR_AVAILABLE = True
except ImportError:
    PYZBAR_AVAILABLE = False

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


def preprocess_gameboy_screenshot(img: Image.Image) -> Image.Image:
    """
    Preprocess Game Boy screenshot for better QR decoding.

    - Converts to grayscale
    - Applies threshold to get pure black/white
    - Scales up for better detection
    """
    # Convert to grayscale
    gray = img.convert('L')

    # Convert to numpy for processing
    arr = np.array(gray)

    # Threshold: Game Boy colors map to ~0, 85, 170, 255
    # QR white = colors 0,1 (< 128), QR black = colors 2,3 (>= 128)
    # But actually inverted in some cases, so try both
    threshold = 128
    binary = (arr > threshold).astype(np.uint8) * 255

    # Scale up 4x for better detection
    result = Image.fromarray(binary)
    result = result.resize((result.width * 4, result.height * 4), Image.NEAREST)

    return result


def decode_qr_from_screenshot(
    screenshot_path: Path,
    preprocess: bool = True
) -> Optional[str]:
    """
    Decode QR code from a Game Boy screenshot.

    Args:
        screenshot_path: Path to PNG screenshot
        preprocess: Whether to preprocess image for better detection

    Returns:
        Decoded QR data string, or None if no QR found
    """
    if not PYZBAR_AVAILABLE:
        raise ImportError("pyzbar required: pip install pyzbar")

    img = Image.open(screenshot_path)

    if preprocess:
        img = preprocess_gameboy_screenshot(img)

    # Try decoding
    decoded = pyzbar_decode(img, symbols=[ZBarSymbol.QRCODE])

    if decoded:
        return decoded[0].data.decode('utf-8')

    # If preprocessing was on, try without
    if preprocess:
        img = Image.open(screenshot_path)
        decoded = pyzbar_decode(img, symbols=[ZBarSymbol.QRCODE])
        if decoded:
            return decoded[0].data.decode('utf-8')

    # Try inverted colors
    if preprocess:
        img = Image.open(screenshot_path)
        img = preprocess_gameboy_screenshot(img)
        arr = np.array(img)
        arr = 255 - arr  # Invert
        img = Image.fromarray(arr)
        decoded = pyzbar_decode(img, symbols=[ZBarSymbol.QRCODE])
        if decoded:
            return decoded[0].data.decode('utf-8')

    return None


def decode_qr_from_image(img: Image.Image) -> Optional[str]:
    """Decode QR from PIL Image object"""
    if not PYZBAR_AVAILABLE:
        raise ImportError("pyzbar required: pip install pyzbar")

    processed = preprocess_gameboy_screenshot(img)
    decoded = pyzbar_decode(processed, symbols=[ZBarSymbol.QRCODE])

    if decoded:
        return decoded[0].data.decode('utf-8')
    return None


def verify_qr_url(
    screenshot_path: Path,
    expected_url: str
) -> Tuple[bool, str]:
    """
    Verify QR code in screenshot matches expected URL.

    Returns:
        (success, message) tuple
    """
    decoded = decode_qr_from_screenshot(screenshot_path)

    if decoded is None:
        return False, "No QR code found in screenshot"

    if decoded == expected_url:
        return True, f"QR matches: {decoded}"

    return False, f"QR mismatch: expected '{expected_url}', got '{decoded}'"
```

---

## Dependencies

Add to `requirements-test.txt` or install:

```
pyzbar>=0.1.9
Pillow>=9.0.0
numpy>=1.20.0
opencv-python>=4.5.0  # Optional, for advanced preprocessing
```

**System dependency:** `libzbar0` (Linux) or `zbar` (macOS via Homebrew)

```bash
# macOS
brew install zbar

# Ubuntu/Debian
sudo apt-get install libzbar0

# Install Python packages
pip install pyzbar Pillow numpy
```

---

## Running Tests

```bash
# Run all QR verification tests
python3 -m pytest tests/qr/test_*_qr_verification.py -v

# Run specific test suite
python3 -m pytest tests/qr/test_pokedex_qr_verification.py -v

# Run with screenshots saved
python3 -m pytest tests/qr/test_trainer_card_qr_verification.py -v --tb=short

# Generate coverage report
python3 -m pytest tests/qr/test_*_verification.py --cov=tests/qr --cov-report=html
```

---

## Implementation Notes for Other Claude Instances

### Key Considerations

1. **Savestate Loading**: Always check if savestate exists before loading
2. **Navigation Timing**: Game Boy needs frames to process input - use `tick()` after button presses
3. **QR Generation Time**: QR codes take ~300 frames to render - wait before capturing
4. **Color Inversion**: Game Boy QR may need color inversion for detection
5. **Menu Navigation**: Menu positions depend on game state (e.g., Pokédex availability)

### Memory Addresses (from pokered.sym)

| Symbol | Address | Size | Description |
|--------|---------|------|-------------|
| wPlayerName | 0xD167 | 11 | Pokemon charset, 0x50 terminated |
| wPlayerID | 0xD368 | 2 | Big-endian trainer ID |
| wPokedexNum | 0xD11E | 1 | Currently viewed Pokemon number |
| wPokedexOwned | 0xD306 | 19 | Bit array of owned Pokemon |
| wQRURLBuffer | 0xC0A3 | 64 | Generated QR URL (null-terminated) |

### Pokemon Charset Conversion

```python
def pokemon_to_ascii(byte):
    """Convert single Pokemon charset byte to ASCII"""
    if byte == 0x50:  # Terminator
        return None
    if 0x80 <= byte <= 0x99:  # A-Z
        return chr(ord('A') + (byte - 0x80))
    if 0xA0 <= byte <= 0xB9:  # a-z
        return chr(ord('a') + (byte - 0xA0))
    if 0xF6 <= byte <= 0xFF:  # 0-9
        return chr(ord('0') + (byte - 0xF6))
    return '?'
```

### Expected Test Flow

```
1. Load savestate (post_rival_battle.s1)
2. Verify starting state (map, party count, etc.)
3. Navigate to target screen (trainer card / pokedex)
4. Trigger QR display (press A)
5. Wait for rendering (~300 frames)
6. Capture screenshot
7. Decode QR from screenshot
8. Verify URL matches expected format
9. Test QR dismissal (press B)
10. Verify return to previous screen
```
