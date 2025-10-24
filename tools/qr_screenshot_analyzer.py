#!/usr/bin/env python3
"""
QR Screenshot Visual Analyzer

Analyzes screenshots of QR code display to diagnose rendering issues:
- Detects vertical/horizontal stripe patterns (corruption indicator)
- Validates color palette (should be binary black/white only)
- Checks background is white
- Verifies QR code centering
- Detects finder patterns
- Generates diagnostic report with visual overlays

Usage:
    python3 tools/qr_screenshot_analyzer.py screenshot.png
    python3 tools/qr_screenshot_analyzer.py screenshot.png --save-annotated output.png
    python3 tools/qr_screenshot_analyzer.py screenshot.png --json report.json
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, Tuple, Optional, List

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("ERROR: PIL (Pillow) is required. Install with: pip install Pillow")
    sys.exit(1)

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False


class Colors:
    """ANSI color codes"""
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def print_success(msg: str):
    print(f"{Colors.OKGREEN}✅ {msg}{Colors.ENDC}")


def print_warning(msg: str):
    print(f"{Colors.WARNING}⚠️  {msg}{Colors.ENDC}")


def print_error(msg: str):
    print(f"{Colors.FAIL}❌ {msg}{Colors.ENDC}")


def analyze_screenshot(image_path: Path) -> Dict:
    """
    Analyze a QR code screenshot for rendering issues.

    Returns:
        Dictionary with analysis results
    """
    if not image_path.exists():
        return {"error": "file_not_found", "path": str(image_path)}

    try:
        img = Image.open(image_path)
    except Exception as e:
        return {"error": "failed_to_load", "reason": str(e)}

    # Game Boy screen is 160×144 pixels
    if img.size != (160, 144):
        return {
            "error": "wrong_dimensions",
            "expected": (160, 144),
            "actual": img.size
        }

    # Convert to RGB if needed
    if img.mode != 'RGB':
        img = img.convert('RGB')

    results = {
        "image_path": str(image_path),
        "dimensions": img.size,
        "checks": {}
    }

    # Run all diagnostic checks
    results["checks"]["stripe_pattern"] = detect_stripe_patterns(img)
    results["checks"]["color_palette"] = analyze_color_palette(img)
    results["checks"]["background"] = check_background_whiteness(img)
    results["checks"]["qr_centering"] = check_qr_centering(img)
    results["checks"]["finder_patterns"] = detect_finder_patterns(img)
    results["checks"]["contrast"] = check_contrast(img)

    # Calculate overall score
    results["score"] = calculate_score(results["checks"])
    results["passed"] = results["score"] >= 95.0

    return results


def detect_stripe_patterns(img: Image.Image) -> Dict:
    """
    Detect vertical or horizontal stripe patterns that indicate corruption.

    Vertical stripes are common in 2bpp rendering issues where one plane
    is not being written correctly.
    """
    width, height = img.size
    pixels = img.load()

    # Extract center QR region (approximately 32×32 pixels at center)
    # Center: (80, 72), QR size: 32×32
    qr_x = 80 - 16
    qr_y = 72 - 16
    qr_size = 32

    # Check for vertical stripes (every other column same color)
    vertical_stripe_score = 0.0
    vertical_samples = 0

    for col_offset in range(0, qr_size - 1, 2):
        col1 = qr_x + col_offset
        col2 = qr_x + col_offset + 1

        if col1 >= width or col2 >= width:
            continue

        same_count = 0
        total_count = 0

        for row in range(qr_y, min(qr_y + qr_size, height)):
            pixel1 = pixels[col1, row]
            pixel2 = pixels[col2, row]

            # Check if adjacent columns are suspiciously similar
            if pixel1 == pixel2:
                same_count += 1
            total_count += 1

        if total_count > 0:
            similarity = same_count / total_count
            vertical_stripe_score += similarity
            vertical_samples += 1

    vertical_stripe_score = (vertical_stripe_score / vertical_samples) if vertical_samples > 0 else 0.0

    # Check for horizontal stripes (every other row same color)
    horizontal_stripe_score = 0.0
    horizontal_samples = 0

    for row_offset in range(0, qr_size - 1, 2):
        row1 = qr_y + row_offset
        row2 = qr_y + row_offset + 1

        if row1 >= height or row2 >= height:
            continue

        same_count = 0
        total_count = 0

        for col in range(qr_x, min(qr_x + qr_size, width)):
            pixel1 = pixels[col, row1]
            pixel2 = pixels[col, row2]

            if pixel1 == pixel2:
                same_count += 1
            total_count += 1

        if total_count > 0:
            similarity = same_count / total_count
            horizontal_stripe_score += similarity
            horizontal_samples += 1

    horizontal_stripe_score = (horizontal_stripe_score / horizontal_samples) if horizontal_samples > 0 else 0.0

    # Stripes are problematic if score > 0.8 (80% similarity between adjacent lines)
    has_vertical_stripes = vertical_stripe_score > 0.8
    has_horizontal_stripes = horizontal_stripe_score > 0.8

    return {
        "vertical_stripe_score": round(vertical_stripe_score, 3),
        "horizontal_stripe_score": round(horizontal_stripe_score, 3),
        "has_vertical_stripes": has_vertical_stripes,
        "has_horizontal_stripes": has_horizontal_stripes,
        "passed": not (has_vertical_stripes or has_horizontal_stripes)
    }


def analyze_color_palette(img: Image.Image) -> Dict:
    """
    Analyze color palette in QR region.

    Should have exactly 2 distinct colors (black and white) for a proper QR code.
    """
    width, height = img.size
    pixels = img.load()

    # Extract center QR region
    qr_x = 80 - 16
    qr_y = 72 - 16
    qr_size = 32

    unique_colors = set()

    for y in range(qr_y, min(qr_y + qr_size, height)):
        for x in range(qr_x, min(qr_x + qr_size, width)):
            unique_colors.add(pixels[x, y])

    unique_colors = sorted(unique_colors)

    # Check if colors are binary (2 colors only)
    is_binary = len(unique_colors) == 2

    # Check if colors are grayscale (R=G=B for all colors)
    is_grayscale = all(r == g == b for r, g, b in unique_colors)

    # Identify darkest and lightest
    if unique_colors:
        lightness_values = [sum(rgb) / 3 for rgb in unique_colors]
        darkest_idx = lightness_values.index(min(lightness_values))
        lightest_idx = lightness_values.index(max(lightness_values))
        darkest_color = unique_colors[darkest_idx]
        lightest_color = unique_colors[lightest_idx]

        # Check contrast
        contrast = abs(lightness_values[lightest_idx] - lightness_values[darkest_idx])
        has_good_contrast = contrast > 100  # Need significant difference
    else:
        darkest_color = None
        lightest_color = None
        has_good_contrast = False

    # Check if using proper black/white
    # Game Boy white: (224, 248, 208) or similar greenish
    # Game Boy black: (15, 56, 15) or similar dark green
    # Or modern emulators might use (255, 255, 255) and (0, 0, 0)

    expected_binary = is_binary and has_good_contrast

    return {
        "unique_color_count": len(unique_colors),
        "colors": [f"RGB{rgb}" for rgb in unique_colors],
        "is_binary": is_binary,
        "is_grayscale": is_grayscale,
        "has_good_contrast": has_good_contrast,
        "darkest_color": f"RGB{darkest_color}" if darkest_color else None,
        "lightest_color": f"RGB{lightest_color}" if lightest_color else None,
        "passed": expected_binary
    }


def check_background_whiteness(img: Image.Image) -> Dict:
    """
    Check if background (outside QR region) is white.

    Background should be solid white/light color.
    """
    width, height = img.size
    pixels = img.load()

    # Define QR region (center 32×32)
    qr_x = 80 - 16
    qr_y = 72 - 16
    qr_size = 32

    # Sample background pixels (corners and edges)
    background_samples = []

    # Top edge
    for x in range(0, width, 4):
        for y in range(0, min(qr_y - 4, 20)):
            background_samples.append(pixels[x, y])

    # Bottom edge
    for x in range(0, width, 4):
        for y in range(max(qr_y + qr_size + 4, height - 20), height):
            if y < height:
                background_samples.append(pixels[x, y])

    # Left edge
    for y in range(0, height, 4):
        for x in range(0, min(qr_x - 4, 20)):
            background_samples.append(pixels[x, y])

    # Right edge
    for y in range(0, height, 4):
        for x in range(max(qr_x + qr_size + 4, width - 20), width):
            if x < width:
                background_samples.append(pixels[x, y])

    if not background_samples:
        return {"error": "no_background_samples", "passed": False}

    # Calculate average lightness
    lightness_values = [sum(rgb) / 3 for rgb in background_samples]
    avg_lightness = sum(lightness_values) / len(lightness_values)

    # Count how many are "white" (lightness > 200)
    white_count = sum(1 for l in lightness_values if l > 200)
    white_percentage = (white_count / len(background_samples)) * 100

    # Background is good if > 90% of pixels are white
    is_white = white_percentage > 90.0

    return {
        "avg_lightness": round(avg_lightness, 1),
        "white_percentage": round(white_percentage, 1),
        "sample_count": len(background_samples),
        "is_white": is_white,
        "passed": is_white
    }


def check_qr_centering(img: Image.Image) -> Dict:
    """
    Check if QR code appears centered on screen.

    Expected center: (80, 72) on 160×144 screen.
    """
    width, height = img.size
    pixels = img.load()

    expected_center_x = 80
    expected_center_y = 72

    # Find actual QR bounds by detecting dark pixels
    min_x, max_x = width, 0
    min_y, max_y = height, 0

    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y]
            lightness = (r + g + b) / 3

            # Dark pixel (likely QR code)
            if lightness < 100:
                min_x = min(min_x, x)
                max_x = max(max_x, x)
                min_y = min(min_y, y)
                max_y = max(max_y, y)

    if min_x == width or min_y == height:
        return {"error": "no_dark_pixels_found", "passed": False}

    actual_center_x = (min_x + max_x) // 2
    actual_center_y = (min_y + max_y) // 2

    offset_x = abs(actual_center_x - expected_center_x)
    offset_y = abs(actual_center_y - expected_center_y)

    # Centered if within 4 pixels of expected
    is_centered = offset_x <= 4 and offset_y <= 4

    qr_width = max_x - min_x
    qr_height = max_y - min_y

    return {
        "expected_center": (expected_center_x, expected_center_y),
        "actual_center": (actual_center_x, actual_center_y),
        "offset": (offset_x, offset_y),
        "qr_bounds": {
            "x": min_x,
            "y": min_y,
            "width": qr_width,
            "height": qr_height
        },
        "is_centered": is_centered,
        "passed": is_centered
    }


def detect_finder_patterns(img: Image.Image) -> Dict:
    """
    Detect QR finder patterns (three 7×7 squares in corners).

    This is a rough check - just looks for dark square regions.
    """
    width, height = img.size
    pixels = img.load()

    # Expected QR region center
    qr_x = 80 - 16
    qr_y = 72 - 16

    # Finder patterns should be at:
    # - Top-left: (qr_x + 4, qr_y + 4) approximately
    # - Top-right: (qr_x + 24, qr_y + 4) approximately
    # - Bottom-left: (qr_x + 4, qr_y + 24) approximately

    def check_dark_region(x, y, size=6):
        """Check if region has dark pixels (finder pattern indicator)"""
        dark_count = 0
        total_count = 0

        for dy in range(size):
            for dx in range(size):
                px = x + dx
                py = y + dy
                if 0 <= px < width and 0 <= py < height:
                    r, g, b = pixels[px, py]
                    if (r + g + b) / 3 < 100:
                        dark_count += 1
                    total_count += 1

        return (dark_count / total_count) > 0.3 if total_count > 0 else False

    top_left_found = check_dark_region(qr_x + 4, qr_y + 4)
    top_right_found = check_dark_region(qr_x + 24, qr_y + 4)
    bottom_left_found = check_dark_region(qr_x + 4, qr_y + 24)

    all_found = top_left_found and top_right_found and bottom_left_found

    return {
        "top_left": top_left_found,
        "top_right": top_right_found,
        "bottom_left": bottom_left_found,
        "all_found": all_found,
        "passed": all_found
    }


def check_contrast(img: Image.Image) -> Dict:
    """Check overall image contrast."""
    pixels = list(img.getdata())

    lightness_values = [sum(rgb) / 3 for rgb in pixels]
    min_light = min(lightness_values)
    max_light = max(lightness_values)
    contrast = max_light - min_light

    # Good contrast is > 150
    has_good_contrast = contrast > 150

    return {
        "min_lightness": round(min_light, 1),
        "max_lightness": round(max_light, 1),
        "contrast_range": round(contrast, 1),
        "has_good_contrast": has_good_contrast,
        "passed": has_good_contrast
    }


def calculate_score(checks: Dict) -> float:
    """
    Calculate overall score (0-100) based on all checks.
    """
    weights = {
        "stripe_pattern": 30,      # Critical: stripes prevent scanning
        "color_palette": 25,        # Critical: must be binary
        "background": 15,           # Important: clean display
        "qr_centering": 10,         # Nice to have: visual quality
        "finder_patterns": 15,      # Important: structure validation
        "contrast": 5               # Basic: must have contrast
    }

    score = 0.0
    total_weight = sum(weights.values())

    for check_name, weight in weights.items():
        if check_name in checks:
            check_result = checks[check_name]
            if check_result.get("passed", False):
                score += weight

    return (score / total_weight) * 100


def create_annotated_image(original_path: Path, results: Dict, output_path: Path):
    """
    Create annotated version of screenshot with diagnostic overlays.
    """
    img = Image.open(original_path)
    draw = ImageDraw.Draw(img)

    # Try to load a font
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Courier.dfont", 10)
    except:
        font = ImageFont.load_default()

    # Draw QR region box
    qr_x = 80 - 16
    qr_y = 72 - 16
    qr_size = 32

    # Draw expected QR region (green)
    draw.rectangle(
        [(qr_x, qr_y), (qr_x + qr_size, qr_y + qr_size)],
        outline=(0, 255, 0),
        width=1
    )

    # Draw actual QR center if found
    if "qr_centering" in results["checks"]:
        centering = results["checks"]["qr_centering"]
        if "actual_center" in centering:
            cx, cy = centering["actual_center"]
            # Draw crosshair at actual center
            draw.line([(cx - 5, cy), (cx + 5, cy)], fill=(255, 0, 0), width=1)
            draw.line([(cx, cy - 5), (cx, cy + 5)], fill=(255, 0, 0), width=1)

    # Add score text
    score = results.get("score", 0)
    score_color = (0, 255, 0) if score >= 95 else (255, 165, 0) if score >= 70 else (255, 0, 0)
    draw.text((5, 5), f"Score: {score:.1f}%", fill=score_color, font=font)

    # Save
    img.save(output_path)
    print_success(f"Annotated image saved: {output_path}")


def print_report(results: Dict):
    """Print human-readable diagnostic report."""
    print(f"\n{Colors.BOLD}{'='*70}")
    print("QR Screenshot Analysis Report")
    print(f"{'='*70}{Colors.ENDC}\n")

    print(f"Image: {results['image_path']}")
    print(f"Dimensions: {results['dimensions'][0]}×{results['dimensions'][1]}")

    score = results.get('score', 0)
    if score >= 95:
        print_success(f"Overall Score: {score:.1f}% - EXCELLENT")
    elif score >= 70:
        print_warning(f"Overall Score: {score:.1f}% - NEEDS IMPROVEMENT")
    else:
        print_error(f"Overall Score: {score:.1f}% - MAJOR ISSUES")

    print(f"\n{Colors.BOLD}Diagnostic Checks:{Colors.ENDC}\n")

    # Stripe pattern check
    stripe = results["checks"]["stripe_pattern"]
    if stripe["passed"]:
        print_success("Stripe Pattern: No stripes detected")
    else:
        print_error("Stripe Pattern: STRIPES DETECTED")
        if stripe["has_vertical_stripes"]:
            print(f"  - Vertical stripes: {stripe['vertical_stripe_score']:.1%} similarity")
        if stripe["has_horizontal_stripes"]:
            print(f"  - Horizontal stripes: {stripe['horizontal_stripe_score']:.1%} similarity")
        print(f"  ⚠️  This indicates 2bpp encoding or VRAM corruption issue")

    # Color palette check
    palette = results["checks"]["color_palette"]
    if palette["passed"]:
        print_success(f"Color Palette: Binary ({palette['unique_color_count']} colors)")
    else:
        print_error(f"Color Palette: NOT BINARY ({palette['unique_color_count']} colors)")
        print(f"  - Colors found: {', '.join(palette['colors'][:5])}")
        if not palette["is_binary"]:
            print(f"  ⚠️  Expected exactly 2 colors (black/white)")
        if not palette["has_good_contrast"]:
            print(f"  ⚠️  Insufficient contrast between colors")

    # Background check
    bg = results["checks"]["background"]
    if bg["passed"]:
        print_success(f"Background: White ({bg['white_percentage']:.1f}%)")
    else:
        print_error(f"Background: NOT WHITE ({bg['white_percentage']:.1f}%)")
        print(f"  - Average lightness: {bg['avg_lightness']:.1f}/255")
        print(f"  ⚠️  Background should be cleared to white before QR display")

    # Centering check
    center = results["checks"]["qr_centering"]
    if center["passed"]:
        print_success(f"Centering: Centered at {center['actual_center']}")
    else:
        print_warning(f"Centering: Off-center by {center['offset']} pixels")
        print(f"  - Expected: {center['expected_center']}")
        print(f"  - Actual: {center['actual_center']}")

    # Finder patterns check
    finder = results["checks"]["finder_patterns"]
    if finder["passed"]:
        print_success("Finder Patterns: All 3 detected")
    else:
        print_error("Finder Patterns: MISSING")
        print(f"  - Top-left: {'✓' if finder['top_left'] else '✗'}")
        print(f"  - Top-right: {'✓' if finder['top_right'] else '✗'}")
        print(f"  - Bottom-left: {'✓' if finder['bottom_left'] else '✗'}")

    # Contrast check
    contrast = results["checks"]["contrast"]
    if contrast["passed"]:
        print_success(f"Contrast: Good ({contrast['contrast_range']:.1f})")
    else:
        print_warning(f"Contrast: Low ({contrast['contrast_range']:.1f})")

    print(f"\n{Colors.BOLD}{'='*70}{Colors.ENDC}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Analyze QR code screenshots for rendering issues"
    )
    parser.add_argument(
        "screenshot",
        type=Path,
        help="Path to screenshot image (160×144 pixels)"
    )
    parser.add_argument(
        "--save-annotated",
        type=Path,
        help="Save annotated image with diagnostic overlays"
    )
    parser.add_argument(
        "--json",
        type=Path,
        help="Save analysis results as JSON"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress console output (use with --json)"
    )

    args = parser.parse_args()

    # Run analysis
    results = analyze_screenshot(args.screenshot)

    # Check for errors
    if "error" in results:
        print_error(f"Analysis failed: {results['error']}")
        if args.json:
            with open(args.json, 'w') as f:
                json.dump(results, f, indent=2)
        return 1

    # Print report
    if not args.quiet:
        print_report(results)

    # Save annotated image
    if args.save_annotated:
        create_annotated_image(args.screenshot, results, args.save_annotated)

    # Save JSON
    if args.json:
        with open(args.json, 'w') as f:
            json.dump(results, f, indent=2)
        if not args.quiet:
            print_success(f"Analysis saved: {args.json}")

    # Exit code: 0 if passed, 1 if failed
    return 0 if results.get("passed", False) else 1


if __name__ == "__main__":
    sys.exit(main())
