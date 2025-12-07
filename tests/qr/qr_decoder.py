"""
QR code decoding utilities for Game Boy screenshots.

Handles the specific characteristics of Game Boy LCD rendering:
- 160x144 resolution
- 4-color palette (white, light gray, dark gray, black)
- QR codes use 2bpp tiles (4 colors mapped to black/white)
"""
from pathlib import Path
from typing import Optional, Tuple
from PIL import Image
import numpy as np

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    from pyzbar.pyzbar import decode as pyzbar_decode
    from pyzbar.pyzbar import ZBarSymbol
    PYZBAR_AVAILABLE = True
except ImportError:
    PYZBAR_AVAILABLE = False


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
    if not CV2_AVAILABLE and not PYZBAR_AVAILABLE:
        raise ImportError("Either cv2 or pyzbar required for QR decoding")

    img = Image.open(screenshot_path)
    return decode_qr_from_image(img)


def decode_qr_cv2(img: Image.Image) -> Optional[str]:
    """Decode QR using OpenCV's QRCodeDetector"""
    if not CV2_AVAILABLE:
        return None

    # Convert PIL to OpenCV format
    img_array = np.array(img)
    if len(img_array.shape) == 3:
        img_array = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)

    detector = cv2.QRCodeDetector()
    data, points, _ = detector.detectAndDecode(img_array)

    return data if data else None


def decode_qr_pyzbar(img: Image.Image) -> Optional[str]:
    """Decode QR using pyzbar"""
    if not PYZBAR_AVAILABLE:
        return None

    decoded = pyzbar_decode(img, symbols=[ZBarSymbol.QRCODE])
    if decoded:
        return decoded[0].data.decode('utf-8')
    return None


def decode_qr_from_image(img: Image.Image, scale_factor: int = 4) -> Optional[str]:
    """
    Decode QR from PIL Image object.

    Tries multiple preprocessing strategies and both cv2 and pyzbar decoders.

    Args:
        img: PIL Image containing QR code
        scale_factor: Scale factor for upscaling (default 4x)

    Returns:
        Decoded QR data string, or None if no QR found
    """
    if not CV2_AVAILABLE and not PYZBAR_AVAILABLE:
        raise ImportError("Either cv2 or pyzbar required for QR decoding")

    images_to_try = []

    # 1. Preprocessed (threshold + scale)
    processed = preprocess_gameboy_screenshot(img)
    images_to_try.append(processed)

    # 2. Inverted preprocessed
    arr = np.array(processed)
    inverted = Image.fromarray(255 - arr)
    images_to_try.append(inverted)

    # 3. Simple scaled up (no threshold)
    width, height = img.size
    scaled = img.resize((width * scale_factor, height * scale_factor), Image.NEAREST)
    images_to_try.append(scaled)

    # Try each image with each decoder
    for test_img in images_to_try:
        # Try cv2 first (usually more reliable)
        result = decode_qr_cv2(test_img)
        if result:
            return result

        # Fall back to pyzbar
        result = decode_qr_pyzbar(test_img)
        if result:
            return result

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
