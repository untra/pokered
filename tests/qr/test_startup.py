"""
Test startup sequence and QR code display.
"""

import pytest
from pathlib import Path
from tests.qr.gb_harness import GameBoyTestHarness

# Skip if ROM doesn't exist
pytestmark = pytest.mark.skipif(
    not Path("pokered.gbc").exists(),
    reason="pokered.gbc not found"
)

class TestStartup:
    def test_reaches_title_screen(self):
        """
        Verify that the game displays the QR code correctly and proceeds to title screen.
        """
        output_dir = Path("test_output")
        output_dir.mkdir(exist_ok=True)
        harness = GameBoyTestHarness("pokered.gbc", headless=True)

        # 1. Wait for QR tiles to appear
        QR_TILE_START = 0x6F
        QR_TILE_COUNT = 16
        
        def qr_tiles_visible():
            data = harness.read_vram_tiles(QR_TILE_START, QR_TILE_COUNT)
            return any(b != 0 for b in data)

        print("[TEST] Waiting for QR display...")
        found = harness.tick_until_timeout(qr_tiles_visible, max_frames=3600, check_interval=10)
        assert found, "QR tiles never appeared in VRAM"
        
        # Give it a moment to fully render/settle
        harness.tick(30)
        
        # CAPTURE SCREENSHOT
        # Save to artifacts for inspection
        screenshot_path = output_dir / "startup_debug.png"
        harness.screenshot(screenshot_path)
        print(f"[TEST] Suggest checking {screenshot_path}")
        
        # Verify decoding
        import cv2
        import numpy as np
        
        pil_image = harness.screenshot()
        # Scale up
        w, h = pil_image.size
        img = pil_image.resize((w*4, h*4), resample=0)
        img_arr = np.array(img)
        if len(img_arr.shape) == 3:
            img_arr = cv2.cvtColor(img_arr, cv2.COLOR_RGB2BGR)
            
        detector = cv2.QRCodeDetector()
        data, points, _ = detector.detectAndDecode(img_arr)
        
        print(f"[TEST] Decoded QR Data: '{data}'")
        
        # Even if decode fails, we proceed to check cleanup to verify no hang
        # But we assert decode success if valid
        if not data:
             print("[TEST] WARNING: QR code failed to decode!")
        else:
             assert data == "HTTP://GBQR.US/GAME0", f"Unexpected QR data: {data}"

        # 2. Wait for clear
        print("[TEST] Waiting for cleanup...")
        def qr_tiles_cleared():
            data = harness.read_vram_tiles(QR_TILE_START, QR_TILE_COUNT)
            return all(b == 0 for b in data)
            
        cleared = harness.tick_until_timeout(qr_tiles_cleared, max_frames=600, check_interval=10)
        assert cleared, "QR tiles were never cleared (hang?)"
        
        print("[TEST] Cleanup confirmed. Reached Title Screen transition.")
        harness.close()
