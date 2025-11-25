# QR Code Integration Plan: pokered.gbc Production Build

## Overview

Integrate the working V3 QR code generator into a production build of pokered.gbc with three use cases:
1. **Startup QR** - Display base URL QR code after intro movie
2. **Trainer Card QR** - QR code with op '0', trainer ID, and player name (ASCII-converted, hex-encoded)
3. **Pokédex QR** - QR code with op '8', trainer ID, and mon ID in hex

## Build Verification

**After EVERY change, verify all targets pass:**

```bash
make clean && make && make test-rom-v3 && python3 -m pytest tests/qr/ -v
```

---

## Phase 1: Reusable QR Infrastructure ✅ COMPLETE

Created modular QR infrastructure with farcall wrappers for ROM0 space efficiency.

**Files created:**
| File | Purpose |
|------|---------|
| `engine/qr/qr_show.asm` | `ShowQRCodeScreen` - display QR with B-button exit |
| `engine/qr/qr_char_convert.asm` | Pokemon→ASCII character conversion |
| `engine/qr/qr_trainer_card.asm` | `BuildTrainerCardQR` + `ShowTrainerCardQR` |
| `engine/qr/qr_pokedex.asm` | `BuildPokedexQR` + `ShowPokedexQR` |
| `engine/qr/qr_version_accessors.asm` | ROMX implementations for farcall pattern |

**Key technical decisions:**
- ROM0 thin stubs (~50 bytes) in `home/qr.asm` that `farcall` to ROMX
- WRAM symbols (`wCurrentQRVersionPtr`, `wCurrentQRVersionBank`, `wQRAlignmentTable`) defined in `ram/wram.asm`
- Debug conditionals use `IF QR_ENABLE_DEBUG_BUFFER` (not `IF DEF(...)`)

---

## Phase 2: Startup QR ✅ COMPLETE

**File:** `engine/movie/qr_intro.asm`
**Entry point:** `DisplayIntroQR` (called from `home/init.asm:110`)

**Behavior:**
- Displays `HTTP://GBQR.US/GAME0` QR code for 3 seconds after intro movie
- Uses runtime display config (VRAM $86F0, tile IDs $6F-$7E, row 6, col 8)
- Automatic cleanup before title screen

**Pipeline:**
```
LoadCurrentVersion → URL copy → EncodeAlphanumeric → GenerateECC
→ GenerateQRMatrix → ConvertToTiles → DisplayQRCode → 3s wait → cleanup
```

---

## Phase 3: Trainer Card QR Integration

### Task 3.1: Modify Trainer Card Button Handling

**File:** `engine/menus/start_sub_menus.asm` (lines 453-475)

Current flow in `StartMenu_TrainerInfo`:
1. `DrawTrainerInfo` - displays name, money, time
2. `DrawBadges` - displays badge grid
3. `WaitForTextScrollButtonPress` - waits for any button
4. Returns to start menu

**Modification:**
1. Replace `WaitForTextScrollButtonPress` with custom input loop
2. Display "A:QR  B:BACK" text at bottom of screen (row 17)
3. On A press → call `ShowTrainerCardQR`, then redraw trainer card
4. On B press → exit trainer card normally

### Task 3.2: Create ShowTrainerCardQR Function

```asm
ShowTrainerCardQR:
    ; 1. Convert wPlayerName to ASCII bytes in temp buffer
    ; 2. Call BuildQRURL with:
    ;    - b = '0' (operation: trainer profile)
    ;    - de = wPlayerID
    ;    - hl = converted name buffer
    ;    - c = name length
    ; 3. Call ShowQRCodeScreen
    ; 4. Return
```

URL format: `HTTP://GBQR.US/GAME00/{TRAINER_ID}/{NAME_ASCII_HEX}`
Example: `HTTP://GBQR.US/GAME00/ABC4/524544` (for player "RED" with ID $ABC4)

### Task 3.3: Integration Tests for Trainer Card QR

**Add to:** `tests/qr/test_pokered_integration.py`

```python
class TestTrainerCardQR:
    """Test QR code on trainer card screen"""

    @pytest.fixture
    def harness_in_game(self):
        """Harness with a started game (past intro/title)"""
        harness = GameBoyTestHarness("pokered.gbc", headless=True)
        # Either:
        # 1. Load a pre-made save state: harness.load_state("fixtures/in_game.state")
        # 2. Or navigate through new game (slow but thorough)
        # For now, use save state approach
        state_path = Path("tests/qr/fixtures/in_game.state")
        if state_path.exists():
            harness.load_state(state_path)
        else:
            pytest.skip("Save state fixture not found")
        yield harness
        harness.close()

    def test_trainer_card_shows_qr_prompt(self, harness_in_game):
        """Trainer card displays 'A:QR B:BACK' text"""
        # Navigate: START -> select player name -> trainer card
        harness_in_game.press_button('start', frames=10)
        harness_in_game.tick(frames=30)
        # Navigate to player name in menu (position depends on pokedex ownership)
        harness_in_game.press_button('down', frames=5)
        harness_in_game.press_button('down', frames=5)
        harness_in_game.press_button('down', frames=5)
        harness_in_game.press_button('a', frames=10)
        harness_in_game.tick(frames=60)  # Wait for trainer card to draw

        # Take screenshot to verify UI
        screenshot = harness_in_game.screenshot("test_output/trainer_card.png")
        # Visual inspection or OCR check for "A:QR"

    def test_trainer_card_a_button_shows_qr(self, harness_in_game):
        """Pressing A on trainer card shows QR code"""
        # ... navigate to trainer card ...
        harness_in_game.press_button('a', frames=10)  # Should trigger QR
        harness_in_game.tick(frames=300)  # Wait for QR generation

        # Check QR tiles in VRAM
        tiles = harness_in_game.read_memory(0x8000, 256)
        assert any(b != 0 for b in tiles), "QR tiles should be generated"

    def test_trainer_card_qr_contains_player_name(self, harness_in_game):
        """QR URL contains player name in hex"""
        # ... show QR ...
        # Read wQRURLBuffer and verify it contains name
        # wQRURLBuffer address from symbol file
        url_buffer = harness_in_game.read_memory(0xC0A3, 64)
        url = bytes(url_buffer).split(b'\x00')[0].decode('ascii')
        assert "/0/" in url, "Should have op code '0' for trainer card"
```

**Fixture creation task:** Create `tests/qr/fixtures/in_game.state` save state:
1. Boot pokered.gbc in emulator
2. Start new game, name player "RED"
3. Get to overworld (past Oak intro)
4. Save emulator state

---

## Phase 4: Pokédex QR Integration

### Task 4.1: Add QR Menu Option

**File:** `engine/menus/pokedex.asm`

**Current menu text (lines 371-375):**
```asm
PokedexMenuItemsText:
    db   "DATA"
    next "CRY"
    next "AREA"
    next "QUIT@"
```

**Changes:**
1. Update menu text:
```asm
PokedexMenuItemsText:
    db   "DATA"
    next "CRY"
    next "AREA"
    next "QR"
    next "QUIT@"
```

2. Change `max menu item ID` from 3 to 4 (line 89):
```asm
    ld a, 4              ; was: ld a, 3
    ld [hli], a
```

3. Add handler in `HandlePokedexSideMenu` (after `.choseArea`, before `.choseQuit`):
```asm
    dec a
    jr z, .choseQR
.choseQuit
    ...

.choseQR
    call ShowPokedexQR
    ld b, 0
    jr .exitSideMenu
```

### Task 4.2: Create ShowPokedexQR Function

```asm
ShowPokedexQR:
    ; 1. Load wPokedexNum (1 byte)
    ; 2. Call BuildQRURL with:
    ;    - b = '8' (operation: Pokédex entry)
    ;    - de = wPlayerID
    ;    - hl = pointer to mon ID byte
    ;    - c = 1 (payload length)
    ; 3. Call ShowQRCodeScreen
    ; 4. Return
```

URL format: `HTTP://GBQR.US/GAME08/{TRAINER_ID}/{MON_ID}`
Example: `HTTP://GBQR.US/GAME08/ABC4/01` (Bulbasaur viewed by player $ABC4)

### Task 4.3: Integration Tests for Pokédex QR

**Add to:** `tests/qr/test_pokered_integration.py`

```python
class TestPokedexQR:
    """Test QR code in Pokédex menu"""

    @pytest.fixture
    def harness_with_pokedex(self):
        """Harness with pokedex available (has seen at least 1 pokemon)"""
        harness = GameBoyTestHarness("pokered.gbc", headless=True)
        state_path = Path("tests/qr/fixtures/has_pokedex.state")
        if state_path.exists():
            harness.load_state(state_path)
        else:
            pytest.skip("Save state fixture not found")
        yield harness
        harness.close()

    def test_pokedex_menu_has_qr_option(self, harness_with_pokedex):
        """Pokédex side menu shows QR option"""
        # Navigate: START -> POKEDEX -> select mon -> side menu
        harness_with_pokedex.press_button('start', frames=10)
        harness_with_pokedex.tick(frames=30)
        harness_with_pokedex.press_button('a', frames=10)  # Select POKEDEX
        harness_with_pokedex.tick(frames=60)
        harness_with_pokedex.press_button('a', frames=10)  # Select first pokemon

        screenshot = harness_with_pokedex.screenshot("test_output/pokedex_menu.png")
        # Verify "QR" appears in menu (visual or tilemap check)

    def test_pokedex_qr_shows_correct_mon(self, harness_with_pokedex):
        """Selecting QR generates code with correct mon ID"""
        # ... navigate to pokemon, select QR option ...
        # Navigate down to QR option (DATA=0, CRY=1, AREA=2, QR=3)
        harness_with_pokedex.press_button('down', frames=5)
        harness_with_pokedex.press_button('down', frames=5)
        harness_with_pokedex.press_button('down', frames=5)
        harness_with_pokedex.press_button('a', frames=10)
        harness_with_pokedex.tick(frames=300)

        # Check wQRURLBuffer contains expected mon ID
        url_buffer = harness_with_pokedex.read_memory(0xC0A3, 64)
        url = bytes(url_buffer).split(b'\x00')[0].decode('ascii')
        assert "/8/" in url, "Should have op code '8' for pokedex"

    def test_pokedex_qr_b_button_exits(self, harness_with_pokedex):
        """Pressing B on QR screen returns to pokedex"""
        # ... show QR ...
        harness_with_pokedex.press_button('b', frames=10)
        harness_with_pokedex.tick(frames=60)

        # Should be back at pokedex (check tilemap or screenshot)
        screenshot = harness_with_pokedex.screenshot("test_output/pokedex_after_qr.png")
```

**Fixture creation task:** Create `tests/qr/fixtures/has_pokedex.state` save state:
1. Boot pokered.gbc, start new game
2. Get starter pokemon (unlocks pokedex)
3. Catch or see a few pokemon
4. Save emulator state in overworld

---

## Phase 5: Testing & Documentation

### Task 5.1: Test All Three QR Uses
1. Boot game → intro movie → QR displays base URL ✓
2. Start game → trainer card → press A → QR with trainer info
3. Pokédex → select mon → select QR → QR with mon ID

### Task 5.2: Archive Old TODO & Create New
- Move `qr-overall-TODO.md` to `docs/archive/qr-overall-TODO-v3-complete.md`
- Create `qr-treeshaking.md` documenting production integration status

---

## Critical Files to Modify

| File | Change |
|------|--------|
| `engine/qr/qr_show.asm` | **NEW** - Reusable QR display function |
| `engine/qr/qr_wrappers.asm` | **NEW** - URL builder wrappers + char conversion |
| `engine/menus/start_sub_menus.asm` | Add A:QR/B:BACK to trainer card |
| `engine/menus/pokedex.asm` | Add QR menu item and handler |
| `data/qr/qr_config.asm` | Add compile-time bounds validation |
| `ram/qr_wram.inc` | (Optional) Add runtime position override vars |
| `tests/qr/test_pokered_integration.py` | **NEW** - Game feature integration tests |
| `tests/qr/test_display_config.py` | **NEW** - Display configuration tests |
| `tests/qr/fixtures/in_game.state` | **NEW** - Save state for trainer card tests |
| `tests/qr/fixtures/has_pokedex.state` | **NEW** - Save state for pokedex tests |
| `main.asm` | Include new QR files |
| `qr-overall-TODO.md` | Move to docs/archive/ |
| `qr-treeshaking.md` | **NEW** - Production integration TODO |

---

## URL Format Summary

| Use Case | Operation | Player ID | Payload | Example URL |
|----------|-----------|-----------|---------|-------------|
| Startup | (none) | (none) | (none) | `HTTP://GBQR.US/GAME0` |
| Trainer Card | '0' | wPlayerID | wPlayerName (ASCII hex) | `HTTP://GBQR.US/GAME00/ABC4/524544` |
| Pokédex | '8' | wPlayerID | wPokedexNum (hex) | `HTTP://GBQR.US/GAME08/ABC4/01` |

---

## Phase 6: Test Suite for Display Configuration

### Task 6.1: Create Display Configuration Tests

**New test file:** `tests/qr/test_display_config.py`

Tests to verify display configuration flexibility:

```python
class TestDisplayPosition:
    """Test QR code positioning on screen"""

    def test_default_centered_position(self, harness):
        """QR appears at row 6, col 8 (default config)"""
        # Check tilemap at $9800 + (6*32) + 8 = $98C8
        pass

    def test_top_left_position(self, harness):
        """QR at row 0, col 0"""
        # Requires recompile with QR_DISPLAY_ROW=0, QR_DISPLAY_COL=0
        pass

    def test_bottom_right_position(self, harness):
        """QR at row 14, col 16 (max valid)"""
        pass

class TestVRAMConfiguration:
    """Test VRAM tile/tilemap base address options"""

    def test_vchars0_base(self, harness):
        """Tiles written to $8000 (vChars0)"""
        tiles = harness.read_memory(0x8000, 256)
        assert any(b != 0 for b in tiles)

    def test_vchars1_base(self, harness):
        """Tiles written to $8800 (vChars1)"""
        pass

    def test_vchars2_base(self, harness):
        """Tiles written to $9000 (vChars2)"""
        pass

    def test_bgmap0_tilemap(self, harness):
        """Tilemap refs in $9800 (vBGMap0)"""
        pass

    def test_bgmap1_tilemap(self, harness):
        """Tilemap refs in $9C00 (vBGMap1)"""
        pass
```

### Task 6.2: Create Visual Verification Tests

**Extend existing** `tests/qr/test_assembly_integration.py`:

```python
class TestQRVisualOutput:
    """Visual verification of QR code display"""

    def test_qr_scannable_at_default_position(self, harness):
        """QR code at default position scans correctly"""
        harness.tick(frames=300)  # Wait for QR generation
        screenshot = harness.screenshot("qr_default_pos.png")
        # Use pyzbar to decode QR from screenshot
        decoded = decode_qr_from_image(screenshot)
        assert decoded == "HTTP://GBQR.US/GAME0"

    def test_qr_correct_tile_count(self, harness):
        """Exactly 16 tiles written (4x4 grid)"""
        # Count non-zero tiles in VRAM region
        pass

    def test_tilemap_references_sequential(self, harness):
        """Tilemap contains tile indices 0-15 in 4x4 grid"""
        pass
```

### Task 6.3: Create Parameterized Config Tests

**Test multiple configurations without recompiling:**

Use Python to modify config constants in ROM binary or use test ROM variants:

```python
@pytest.fixture(params=[
    {"row": 0, "col": 0, "name": "top_left"},
    {"row": 6, "col": 8, "name": "centered"},
    {"row": 14, "col": 16, "name": "bottom_right"},
])
def position_config(request):
    return request.param

def test_qr_at_various_positions(harness, position_config):
    """Verify QR renders correctly at different positions"""
    # Build test ROM with specific config
    # Or use runtime override if implemented
    pass
```

### Task 6.4: Add Config Validation Assertions

**In `data/qr/qr_config.asm`**, add compile-time bounds checking:

```asm
; Validate position bounds at compile time
IF QR_DISPLAY_ROW > 14
    FAIL "QR_DISPLAY_ROW must be 0-14 (4 tile height)"
ENDC
IF QR_DISPLAY_COL > 16
    FAIL "QR_DISPLAY_COL must be 0-16 (4 tile width)"
ENDC
```

---

## Implementation Order

1. **Phase 1** - Create shared infrastructure (qr_show.asm, qr_wrappers.asm)
2. **Phase 2** - Show QR code baseurl after intro movie
3. **Phase 3** - Trainer Card integration (most complex, requires char conversion)
4. **Phase 4** - Pokédex integration (simpler, just mon ID)
5. **Phase 5** - Testing and documentation cleanup
6. **Phase 6** - Add display configuration test suite
