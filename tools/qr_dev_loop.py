#!/usr/bin/env python3
"""
QR Developer Iteration Loop

This script automates the developer workflow for QR code testing:
1. Regenerates test fixtures for specified version
2. Rebuilds descriptor tables if metadata changed
3. Assembles test ROM
4. Runs Python test suite
5. Launches SameBoy emulator for manual ROM testing

Usage:
    python3 tools/qr_dev_loop.py --version 3
    python3 tools/qr_dev_loop.py --version 5 --no-emulator
    python3 tools/qr_dev_loop.py --version 11 --skip-fixtures

Arguments:
    --version {3,5,11}    QR version to test (default: 3)
    --skip-fixtures       Skip fixture regeneration
    --skip-tests          Skip Python test suite
    --no-emulator         Don't launch SameBoy
    --emulator PATH       Path to emulator (default: /Applications/SameBoy.app/Contents/MacOS/SameBoy)
"""

import argparse
import subprocess
import sys
import json
from pathlib import Path
from typing import Optional

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tools.qr_version_metadata import QR_VERSION_METADATA, DEFAULT_VERSION_ID, get_version


class Colors:
    """ANSI color codes for terminal output"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def print_step(msg: str):
    """Print a step header"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}▶ {msg}{Colors.ENDC}")


def print_success(msg: str):
    """Print a success message"""
    print(f"{Colors.OKGREEN}✅ {msg}{Colors.ENDC}")


def print_error(msg: str):
    """Print an error message"""
    print(f"{Colors.FAIL}❌ {msg}{Colors.ENDC}")


def print_warning(msg: str):
    """Print a warning message"""
    print(f"{Colors.WARNING}⚠️  {msg}{Colors.ENDC}")


def run_command(cmd: list[str], description: str, cwd: Optional[Path] = None) -> bool:
    """
    Run a shell command and return success status

    Args:
        cmd: Command and arguments as list
        description: Human-readable description
        cwd: Working directory (default: project root)

    Returns:
        True if command succeeded, False otherwise
    """
    if cwd is None:
        cwd = project_root

    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False
        )

        if result.returncode == 0:
            return True
        else:
            print_error(f"{description} failed with exit code {result.returncode}")
            if result.stderr:
                print(f"\n{result.stderr}")
            return False

    except FileNotFoundError:
        print_error(f"Command not found: {cmd[0]}")
        return False
    except Exception as e:
        print_error(f"{description} failed: {e}")
        return False


def regenerate_fixtures(version_id: int) -> bool:
    """Regenerate test fixtures for specified version"""
    print_step(f"Regenerating test fixtures for V{version_id}")

    cmd = ["python3", "tools/qr_gen_fixtures.py", "--version", str(version_id)]
    success = run_command(cmd, "Fixture generation")

    if success:
        print_success(f"Fixtures generated for V{version_id}")

    return success


def rebuild_descriptors() -> bool:
    """Rebuild QR version descriptor tables"""
    print_step("Rebuilding QR version descriptor tables")

    cmd = ["make", "gen-qr-tables"]
    success = run_command(cmd, "Descriptor generation")

    if success:
        print_success("Descriptors updated")

    return success


def build_test_rom(version_id: int) -> bool:
    """Build test ROM for specified version"""
    print_step(f"Building test ROM for V{version_id}")

    cmd = ["make", f"test-rom-v{version_id}"]
    success = run_command(cmd, "ROM assembly")

    if success:
        rom_path = project_root / f"qr_test_v{version_id}.gbc"
        size_kb = rom_path.stat().st_size // 1024
        print_success(f"ROM built: qr_test_v{version_id}.gbc ({size_kb}KB)")

    return success


def resolve_path(path_str: str) -> Path:
    """Resolve path relative to project root when not absolute."""
    path = Path(path_str)
    if not path.is_absolute():
        path = project_root / path
    return path


def load_symbol_addresses(sym_path: Path, labels: dict[str, int]) -> Optional[dict[str, int]]:
    """Load addresses for given labels from RGBDS .sym file."""
    if not sym_path.exists():
        print_error(f"Symbol file not found: {sym_path}")
        return None

    remaining = set(labels.keys())
    addresses: dict[str, int] = {}

    try:
        with sym_path.open("r") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line or line.startswith(";"):
                    continue
                parts = line.split()
                if len(parts) < 2:
                    continue
                location, label = parts[0], parts[1]
                if label not in remaining:
                    continue
                if ":" not in location:
                    continue
                _, addr_hex = location.split(":", 1)
                try:
                    address = int(addr_hex, 16)
                except ValueError:
                    continue
                addresses[label] = address
                remaining.remove(label)
                if not remaining:
                    break
    except OSError as exc:
        print_error(f"Failed to read symbol file {sym_path}: {exc}")
        return None

    if remaining:
        missing = ", ".join(sorted(remaining))
        print_error(f"Missing symbols in {sym_path}: {missing}")
        return None

    return addresses


def dump_ram_snapshot(
    rom_path: Path,
    sym_path: Path,
    frames: int,
    output_base: Path,
) -> bool:
    """Run ROM in PyBoy and dump QR-related RAM buffers."""
    try:
        from pyboy import PyBoy
    except ImportError:
        print_warning("PyBoy not installed - cannot dump RAM state")
        print("Install with: pip install pyboy")
        return False

    if not rom_path.exists():
        print_error(f"ROM not found: {rom_path}")
        return False

    print_step(f"Dumping RAM snapshot (frames={frames})")

    required_symbols = {
        "wQRURLBuffer": 47,
        "wQRCodewords": 70,
        "wQRMatrix": 106,
        "wQRTileBuffer": 16,
        "wCurrentQRVersionPtr": 2,
    }

    addresses = load_symbol_addresses(sym_path, required_symbols)
    if addresses is None:
        return False

    try:
        pyboy = PyBoy(str(rom_path), window="null", sound=False)
    except Exception as exc:
        print_error(f"Failed to start PyBoy: {exc}")
        return False

    try:
        # Tick with periodic Ctrl+C checks (every 30 frames = 0.5 seconds)
        frames_remaining = max(frames, 0)
        frame_count = 0

        try:
            while frame_count < frames_remaining:
                # Tick in small batches to allow KeyboardInterrupt
                batch_size = min(30, frames_remaining - frame_count)
                for _ in range(batch_size):
                    pyboy.tick()
                    frame_count += 1

                # Print progress every 120 frames (2 seconds)
                if frame_count % 120 == 0 and frame_count > 0:
                    print(f"  ... progressed to frame {frame_count}/{frames_remaining}")

        except KeyboardInterrupt:
            print_warning(f"\nInterrupted at frame {frame_count}/{frames_remaining}")
            print("Capturing partial snapshot...")

        sections: dict[str, list[int]] = {}
        for label, length in required_symbols.items():
            base_addr = addresses[label]
            data = [pyboy.memory[base_addr + offset] for offset in range(length)]
            sections[label] = data

        # Include some derived fields for convenience
        snapshot = {
            "rom": str(rom_path),
            "symbols": str(sym_path),
            "frames": frame_count,
            "frames_requested": frames,
            "interrupted": frame_count < frames_remaining,
            "sections": {
                label: [f"{byte:02X}" for byte in data]
                for label, data in sections.items()
            },
        }
    finally:
        pyboy.stop()

    output_base = output_base
    if output_base.suffix:
        txt_path = output_base
        json_path = output_base.with_suffix(".json")
    else:
        txt_path = output_base.with_suffix(".txt")
        json_path = output_base.with_suffix(".json")

    txt_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with txt_path.open("w") as txt_file:
            for label in required_symbols:
                hex_line = " ".join(snapshot["sections"][label])
                txt_file.write(f"{label}: {hex_line}\n")
            txt_file.write(f"frames: {frames}\n")
            txt_file.write(f"rom: {rom_path}\n")
            txt_file.write(f"symbols: {sym_path}\n")

        with json_path.open("w") as json_file:
            json.dump(snapshot, json_file, indent=2)
    except OSError as exc:
        print_error(f"Failed to write RAM snapshot: {exc}")
        return False

    print_success(f"RAM snapshot saved to {txt_path} and {json_path}")
    return True


def run_python_tests() -> bool:
    """Run Python QR test suite"""
    print_step("Running Python test suite")

    cmd = ["python3", "-m", "pytest", "tests/qr/", "-v", "--tb=short"]

    try:
        result = subprocess.run(
            cmd,
            cwd=project_root,
            capture_output=False,  # Show test output directly
            check=False
        )

        if result.returncode == 0:
            print_success("All Python tests passed")
            return True
        else:
            print_error(f"Tests failed with exit code {result.returncode}")
            return False

    except Exception as e:
        print_error(f"Test execution failed: {e}")
        return False


def launch_emulator(version_id: int, emulator_path: str) -> bool:
    """Launch emulator with test ROM"""
    print_step(f"Launching SameBoy with V{version_id} test ROM")

    rom_path = project_root / f"qr_test_v{version_id}.gbc"
    screenshot_dir = project_root / "test_output" / "screenshots"

    if not rom_path.exists():
        print_error(f"ROM not found: {rom_path}")
        return False

    emulator = Path(emulator_path)
    if not emulator.exists():
        print_warning(f"Emulator not found at: {emulator_path}")
        print("You can manually run:")
        print(f"  {rom_path}")
        return False

    # Ensure SameBoy drops screenshots into the shared output directory
    screenshot_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Launch emulator in background
        subprocess.Popen(
            [str(emulator), str(rom_path), "--skip-bootstrap"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=screenshot_dir
        )
        print_success(f"SameBoy launched with {rom_path.name}")
        print(f"Screenshots will save to: {screenshot_dir}")
        return True

    except Exception as e:
        print_error(f"Failed to launch emulator: {e}")
        return False


def print_iteration_instructions(version_id: int):
    """Print instructions for next iteration"""
    print(f"\n{Colors.OKCYAN}{Colors.BOLD}{'='*70}{Colors.ENDC}")
    print(f"{Colors.OKCYAN}{Colors.BOLD}Next Steps for Iteration:{Colors.ENDC}")
    print(f"{Colors.OKCYAN}{'='*70}{Colors.ENDC}")
    print()
    print("1. Test the ROM manually in SameBoy")
    print("   - Verify ECC tests pass (should show 'ALL TESTS PASS!')")
    print("   - Check for visual artifacts or errors")
    print()
    print("2. Make code changes as needed:")
    print("   - Edit engine/qr/*.asm for assembly changes")
    print("   - Edit tests/qr/*.py for reference implementation changes")
    print("   - Edit tools/qr_version_metadata.py for version metadata changes")
    print()
    print("3. Re-run this script to iterate:")
    print(f"   python3 tools/qr_dev_loop.py --version {version_id}")
    print()
    print("Or run individual steps:")
    print(f"   make gen-qr-fixtures-v{version_id}   # Regenerate fixtures")
    print(f"   make test-rom-v{version_id}          # Rebuild ROM")
    print(f"   pytest tests/qr/ -v                  # Run tests")
    print()
    print(f"{Colors.OKCYAN}{'='*70}{Colors.ENDC}\n")


def main():
    parser = argparse.ArgumentParser(
        description="QR developer iteration loop - regenerate, build, test, and run"
    )
    parser.add_argument(
        "--version",
        type=int,
        choices=list(QR_VERSION_METADATA.keys()),
        default=DEFAULT_VERSION_ID,
        help=f"QR version to test (default: {DEFAULT_VERSION_ID})"
    )
    parser.add_argument(
        "--skip-fixtures",
        action="store_true",
        help="Skip fixture regeneration"
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Skip Python test suite"
    )
    parser.add_argument(
        "--no-emulator",
        action="store_true",
        help="Don't launch SameBoy emulator"
    )
    parser.add_argument(
        "--emulator",
        type=str,
        default="/Applications/SameBoy.app/Contents/MacOS/SameBoy",
        help="Path to emulator executable"
    )
    parser.add_argument(
        "--dump-ram",
        action="store_true",
        help="Run PyBoy headless and dump QR-related RAM buffers"
    )
    parser.add_argument(
        "--dump-rom",
        type=str,
        help="ROM path to use for RAM dump (default: built test ROM)"
    )
    parser.add_argument(
        "--dump-sym",
        type=str,
        help="Symbol file for RAM dump (default: built test ROM symbol map)"
    )
    parser.add_argument(
        "--dump-frames",
        type=int,
        default=900,
        help="Frames to run before capturing RAM snapshot (default: 900)"
    )
    parser.add_argument(
        "--dump-output",
        type=str,
        default="dump",
        help="Output base path for RAM snapshot (default: ./dump)"
    )

    args = parser.parse_args()
    version_id = args.version
    version_meta = get_version(version_id)

    # Print header
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
    print(f"QR Developer Iteration Loop - Version {version_id}")
    print(f"{'='*70}{Colors.ENDC}\n")

    print(f"Version: {version_id}")
    print(f"Module count: {version_meta.module_count}x{version_meta.module_count}")
    print(f"Data capacity: {version_meta.data_codewords} bytes")
    print(f"ECC codewords: {version_meta.ecc_codewords} bytes")
    print(f"Total codewords: {version_meta.total_codewords} bytes")

    # Track overall success
    all_success = True

    # Step 1: Regenerate fixtures
    if not args.skip_fixtures:
        if not regenerate_fixtures(version_id):
            all_success = False
    else:
        print_warning("Skipping fixture regeneration (--skip-fixtures)")

    # Step 2: Rebuild descriptors (always do this, it's fast)
    if not rebuild_descriptors():
        print_warning("Descriptor rebuild failed, but continuing...")

    # Step 3: Build test ROM
    if not build_test_rom(version_id):
        all_success = False
        print_error("ROM build failed - cannot continue")
        sys.exit(1)

    # Step 4: Run Python tests
    if not args.skip_tests:
        if not run_python_tests():
            all_success = False
            print_warning("Some tests failed, but ROM was built successfully")
    else:
        print_warning("Skipping Python tests (--skip-tests)")

    # Step 5: Launch emulator
    if not args.no_emulator:
        launch_emulator(version_id, args.emulator)
    else:
        print_warning("Skipping emulator launch (--no-emulator)")
        print(f"You can manually run: qr_test_v{version_id}.gbc")

    # Optional PyBoy RAM snapshot
    if args.dump_ram:
        if args.dump_rom:
            rom_path = resolve_path(args.dump_rom)
        else:
            rom_path = project_root / f"qr_test_v{version_id}.gbc"

        if args.dump_sym:
            sym_path = resolve_path(args.dump_sym)
        else:
            sym_path = project_root / f"qr_test_v{version_id}.sym"

        output_base = resolve_path(args.dump_output)
        if not dump_ram_snapshot(rom_path, sym_path, args.dump_frames, output_base):
            all_success = False

    # Print summary
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
    if all_success:
        print(f"{Colors.OKGREEN}✅ Iteration Complete - All steps successful{Colors.ENDC}")
    else:
        print(f"{Colors.WARNING}⚠️  Iteration Complete - Some steps had issues{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*70}{Colors.ENDC}\n")

    # Print next steps
    print_iteration_instructions(version_id)


if __name__ == "__main__":
    main()
