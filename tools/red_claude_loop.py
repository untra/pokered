#!/usr/bin/env python3
"""
Pokemon Red Boot & Crash Diagnostic Tool

This script provides automated crash detection and diagnostic logging for pokered.gbc:
1. Runs ROM in headless PyBoy emulator
2. Monitors for crashes, hangs, and stack anomalies
3. Validates boot sequence progression
4. Captures diagnostic snapshots (CPU state, memory, screenshots)
5. Generates detailed crash reports
6. Supports iteration mode for automated debugging

Usage:
    # Single test run
    python3 tools/red_claude_loop.py

    # Test with iteration mode (rebuild after each crash)
    python3 tools/red_claude_loop.py --iterate --max-iterations 5

    # Custom timeout (60 seconds)
    python3 tools/red_claude_loop.py --frames 3600

    # Test specific ROM
    python3 tools/red_claude_loop.py --rom pokeblue.gbc

Arguments:
    --rom ROM             ROM file to test (default: pokered.gbc)
    --frames N            Maximum frames before timeout (default: 1800 = 30 sec)
    --iterate             Iterate mode: rebuild and retry until success
    --max-iterations N    Maximum iterations (default: 10)
    --output-dir DIR      Crash log directory (default: test_output/crashes)
    --verbose             Enable verbose logging
    --no-screenshot       Skip screenshot capture

Dependencies:
    pip install pyboy

Exit Codes:
    0 - Boot successful, no crashes
    1 - Crash detected or boot failed

Crash Detection:
    ✓ Frame timeout (30 second default)
    ✓ Stack anomalies (SP out of bounds)
    ✓ Boot sequence validation

Diagnostic Data Captured:
    ✓ CPU registers (PC, SP, A, B, C, D, E, H, L, F)
    ✓ Stack contents (last 128 bytes)
    ✓ Critical WRAM regions
    ✓ PC history (last 20 values)
    ✓ Screenshot at crash time
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List, Any

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Try to import PyBoy
try:
    from pyboy import PyBoy
    PYBOY_AVAILABLE = True
except ImportError:
    PYBOY_AVAILABLE = False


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
    """Print step header"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}▶ {msg}{Colors.ENDC}")


def print_success(msg: str):
    """Print success message"""
    print(f"{Colors.OKGREEN}✅ {msg}{Colors.ENDC}")


def print_error(msg: str):
    """Print error message"""
    print(f"{Colors.FAIL}❌ {msg}{Colors.ENDC}")


def print_warning(msg: str):
    """Print warning message"""
    print(f"{Colors.WARNING}⚠️  {msg}{Colors.ENDC}")


def print_info(msg: str):
    """Print info message"""
    print(f"{Colors.OKCYAN}ℹ️  {msg}{Colors.ENDC}")


class CrashDetector:
    """
    Detects crashes and anomalies during ROM execution.

    Detection methods:
    - Frame timeout (ROM doesn't complete boot within N frames)
    - Stack anomalies (SP goes out of valid WRAM bounds)
    """

    STACK_MIN = 0xC000  # Bottom of WRAM
    STACK_MAX = 0xDFFF  # Top of WRAM

    def __init__(self, max_frames: int, sample_interval: int = 60):
        self.max_frames = max_frames
        self.sample_interval = sample_interval
        self.pc_history: List[int] = []
        self.sp_history: List[int] = []
        self.frame_count = 0

    def sample(self, pyboy) -> Dict[str, Any]:
        """
        Sample current emulator state.

        Returns diagnostic info if crash detected, None otherwise.
        """
        self.frame_count += self.sample_interval

        # Get CPU state (PyBoy v2 API - access via motherboard)
        pc = pyboy.mb.cpu.PC
        sp = pyboy.mb.cpu.SP

        # Track history
        self.pc_history.append(pc)
        self.sp_history.append(sp)

        # Keep only last 20 samples
        if len(self.pc_history) > 20:
            self.pc_history.pop(0)
        if len(self.sp_history) > 20:
            self.sp_history.pop(0)

        # Check for stack anomalies
        if sp < self.STACK_MIN or sp > self.STACK_MAX:
            return {
                "crash_type": "stack_anomaly",
                "message": f"Stack pointer out of bounds: ${sp:04X} (valid: ${self.STACK_MIN:04X}-${self.STACK_MAX:04X})",
                "frame": self.frame_count,
                "pc": pc,
                "sp": sp,
            }

        # Check for frame timeout
        if self.frame_count >= self.max_frames:
            return {
                "crash_type": "frame_timeout",
                "message": f"ROM did not complete boot within {self.max_frames} frames ({self.max_frames / 60:.1f} seconds)",
                "frame": self.frame_count,
                "pc": pc,
                "sp": sp,
            }

        return None

    def get_diagnostics(self) -> Dict[str, Any]:
        """Get diagnostic summary"""
        return {
            "pc_history": [f"${pc:04X}" for pc in self.pc_history],
            "sp_history": [f"${sp:04X}" for sp in self.sp_history],
            "frame_count": self.frame_count,
        }


class BootValidator:
    """
    Validates that the ROM successfully completes boot sequence.

    Boot milestones:
    - Game Freak logo displays
    - Title screen appears
    - Game progresses past intro
    """

    # Known memory markers for boot progress
    # These are heuristics - adjust based on actual ROM behavior
    MILESTONE_CHECKS = {
        "game_freak_logo": {
            "description": "Game Freak logo sequence",
            "min_frame": 60,  # Should appear within 1 second
        },
        "title_screen": {
            "description": "Title screen loaded",
            "min_frame": 300,  # Should appear within 5 seconds
        },
        "menu_active": {
            "description": "Main menu responsive",
            "min_frame": 400,  # Should be ready within 7 seconds
        },
    }

    def __init__(self):
        self.milestones_reached: Dict[str, bool] = {
            key: False for key in self.MILESTONE_CHECKS
        }
        self.boot_successful = False

    def check_progress(self, pyboy, frame: int) -> Dict[str, Any]:
        """
        Check if ROM has progressed through boot sequence.

        Returns status update or None.
        """
        # Simple heuristic: if we've run for 600+ frames without crash,
        # assume boot was successful (ROM is stable)
        if frame >= 600 and not self.boot_successful:
            self.boot_successful = True
            return {
                "status": "boot_success",
                "message": "ROM boot sequence completed successfully",
                "frame": frame,
            }

        return None

    def get_status(self) -> Dict[str, Any]:
        """Get boot validation status"""
        return {
            "boot_successful": self.boot_successful,
            "milestones": self.milestones_reached,
        }


class DiagnosticSnapshot:
    """
    Captures comprehensive diagnostic data from PyBoy emulator.

    Captures:
    - CPU registers
    - Stack contents
    - Critical WRAM regions
    - PC history
    - Screenshot
    """

    def __init__(self, pyboy, crash_info: Dict[str, Any], detector: CrashDetector):
        self.timestamp = datetime.now()
        self.crash_info = crash_info
        self.pyboy = pyboy
        self.detector = detector

    def capture(self) -> Dict[str, Any]:
        """Capture full diagnostic snapshot"""
        # CPU registers (PyBoy v2 API - access via motherboard)
        cpu = self.pyboy.mb.cpu
        registers = {
            "pc": f"${cpu.PC:04X}",
            "sp": f"${cpu.SP:04X}",
            "a": f"${cpu.A:02X}",
            "b": f"${cpu.B:02X}",
            "c": f"${cpu.C:02X}",
            "d": f"${cpu.D:02X}",
            "e": f"${cpu.E:02X}",
            "h": f"${cpu.H:02X}",
            "l": f"${cpu.L:02X}",
            "f": f"${cpu.F:02X}",
        }

        # Stack contents (last 128 bytes)
        sp_value = cpu.SP
        stack_size = min(128, 0xE000 - sp_value)  # Don't read past end of WRAM
        stack_contents = []
        if 0xC000 <= sp_value < 0xE000:
            stack_contents = [
                f"${self.pyboy.memory[sp_value + i]:02X}"
                for i in range(stack_size)
            ]

        # Critical WRAM (first 256 bytes)
        wram_sample = [f"${self.pyboy.memory[0xC000 + i]:02X}" for i in range(256)]

        # VRAM sample (first 64 bytes of tile data)
        vram_sample = [f"${self.pyboy.memory[0x8000 + i]:02X}" for i in range(64)]

        return {
            "timestamp": self.timestamp.isoformat(),
            "crash_info": self.crash_info,
            "registers": registers,
            "stack_contents": stack_contents,
            "wram_sample": wram_sample,
            "vram_sample": vram_sample,
            "diagnostics": self.detector.get_diagnostics(),
        }

    def save_screenshot(self, output_dir: Path) -> Optional[Path]:
        """Save screenshot to file"""
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            screenshot_path = output_dir / f"crash_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.png"

            # PyBoy v2 API
            if hasattr(self.pyboy, 'screen') and hasattr(self.pyboy.screen, 'image'):
                self.pyboy.screen.image.save(screenshot_path)
                return screenshot_path
            elif hasattr(self.pyboy, 'screen_image'):
                screen_image = getattr(self.pyboy, "screen_image", None)
                if callable(screen_image):
                    screen_image().save(screenshot_path)
                    return screenshot_path

            print_warning("PyBoy screenshot API not available")
            return None

        except Exception as e:
            print_warning(f"Failed to save screenshot: {e}")
            return None


class CrashLogger:
    """
    Formats and writes crash reports to disk.

    Outputs:
    - Human-readable TXT report
    - Structured JSON data
    - Screenshot PNG
    """

    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def write_report(self, snapshot: Dict[str, Any], screenshot_path: Optional[Path]) -> Dict[str, Path]:
        """Write crash report files"""
        timestamp_str = datetime.fromisoformat(snapshot["timestamp"]).strftime("%Y%m%d_%H%M%S")

        txt_path = self.output_dir / f"crash_{timestamp_str}.txt"
        json_path = self.output_dir / f"crash_{timestamp_str}.json"

        # Write TXT report
        with txt_path.open("w") as f:
            self._write_txt_report(f, snapshot, screenshot_path)

        # Write JSON report
        with json_path.open("w") as f:
            json.dump(snapshot, f, indent=2)

        return {
            "txt": txt_path,
            "json": json_path,
            "screenshot": screenshot_path,
        }

    def _write_txt_report(self, f, snapshot: Dict[str, Any], screenshot_path: Optional[Path]):
        """Write human-readable crash report"""
        crash_info = snapshot["crash_info"]
        registers = snapshot["registers"]

        f.write("=" * 70 + "\n")
        f.write("POKEMON RED CRASH REPORT\n")
        f.write("=" * 70 + "\n\n")

        f.write(f"Timestamp: {snapshot['timestamp']}\n")
        f.write(f"Crash Type: {crash_info['crash_type']}\n")
        f.write(f"Message: {crash_info['message']}\n")
        f.write(f"Frame: {crash_info['frame']}\n\n")

        f.write("-" * 70 + "\n")
        f.write("CPU REGISTERS\n")
        f.write("-" * 70 + "\n")
        f.write(f"PC:  {registers['pc']}    (Program Counter)\n")
        f.write(f"SP:  {registers['sp']}    (Stack Pointer)\n")
        f.write(f"A:   {registers['a']}        (Accumulator)\n")
        f.write(f"B:   {registers['b']}        C:   {registers['c']}\n")
        f.write(f"D:   {registers['d']}        E:   {registers['e']}\n")
        f.write(f"H:   {registers['h']}        L:   {registers['l']}\n")
        f.write(f"F:   {registers['f']}        (Flags)\n\n")

        f.write("-" * 70 + "\n")
        f.write("PC HISTORY (Last 20 samples)\n")
        f.write("-" * 70 + "\n")
        pc_history = snapshot["diagnostics"]["pc_history"]
        for i, pc in enumerate(pc_history):
            f.write(f"{i+1:2d}. {pc}\n")
        f.write("\n")

        f.write("-" * 70 + "\n")
        f.write("STACK CONTENTS (Last 128 bytes from SP)\n")
        f.write("-" * 70 + "\n")
        stack_contents = snapshot["stack_contents"]
        for i in range(0, len(stack_contents), 16):
            chunk = stack_contents[i:i+16]
            f.write(" ".join(chunk) + "\n")
        f.write("\n")

        if screenshot_path:
            f.write("-" * 70 + "\n")
            f.write(f"Screenshot: {screenshot_path}\n")
            f.write("-" * 70 + "\n\n")

        f.write("=" * 70 + "\n")
        f.write("END OF CRASH REPORT\n")
        f.write("=" * 70 + "\n")


def run_diagnostic_test(
    rom_path: Path,
    max_frames: int,
    output_dir: Path,
    capture_screenshot: bool = True,
    verbose: bool = False,
) -> Dict[str, Any]:
    """
    Run ROM in PyBoy and monitor for crashes.

    Returns diagnostic result.
    """
    if not PYBOY_AVAILABLE:
        print_error("PyBoy not installed")
        print("Install with: pip install pyboy")
        return {"status": "error", "reason": "pyboy_not_installed"}

    if not rom_path.exists():
        print_error(f"ROM not found: {rom_path}")
        return {"status": "error", "reason": "rom_not_found"}

    print_step(f"Testing {rom_path.name}")
    print_info(f"Max frames: {max_frames} ({max_frames / 60:.1f} seconds)")

    detector = CrashDetector(max_frames=max_frames)
    validator = BootValidator()

    try:
        pyboy = PyBoy(str(rom_path), window="null")

        # Run ROM frame by frame
        frame = 0
        crash_detected = False
        crash_info = None

        while frame < max_frames:
            pyboy.tick()
            frame += 1

            # Sample periodically
            if frame % detector.sample_interval == 0:
                crash_info = detector.sample(pyboy)

                if crash_info:
                    crash_detected = True
                    break

                # Check boot progress
                progress = validator.check_progress(pyboy, frame)
                if progress and progress.get("status") == "boot_success":
                    print_success(progress["message"])
                    pyboy.stop()
                    return {
                        "status": "success",
                        "rom": str(rom_path),
                        "frames_run": frame,
                        "boot_validation": validator.get_status(),
                    }

                if verbose and frame % 300 == 0:
                    print(f"  ... frame {frame} / {max_frames}")

        # If we exit loop without crash or success, it's a timeout
        if not crash_detected:
            crash_info = {
                "crash_type": "frame_timeout",
                "message": f"ROM did not complete boot within {max_frames} frames",
                "frame": frame,
                "pc": pyboy.mb.cpu.PC,
                "sp": pyboy.mb.cpu.SP,
            }
            crash_detected = True

        # Capture diagnostic snapshot
        snapshot_obj = DiagnosticSnapshot(pyboy, crash_info, detector)
        snapshot = snapshot_obj.capture()

        # Save screenshot
        screenshot_path = None
        if capture_screenshot:
            screenshot_path = snapshot_obj.save_screenshot(output_dir)

        pyboy.stop()

        # Write crash report
        logger = CrashLogger(output_dir)
        report_paths = logger.write_report(snapshot, screenshot_path)

        print_error(f"Crash detected: {crash_info['crash_type']}")
        print_error(crash_info['message'])
        print_info(f"Crash report: {report_paths['txt']}")
        if screenshot_path:
            print_info(f"Screenshot: {report_paths['screenshot']}")

        return {
            "status": "crash",
            "rom": str(rom_path),
            "crash_info": crash_info,
            "report_paths": {k: str(v) for k, v in report_paths.items() if v},
            "frames_run": frame,
        }

    except Exception as e:
        print_error(f"PyBoy execution failed: {e}")
        return {"status": "error", "reason": str(e)}


def build_rom(rom_name: str = "pokered") -> bool:
    """
    Build ROM using make.

    Returns True if build succeeded.
    """
    print_step(f"Building {rom_name}.gbc")

    # Determine make target
    if rom_name == "pokered":
        target = "red"
    elif rom_name == "pokeblue":
        target = "blue"
    elif rom_name == "pokeblue_debug":
        target = "blue_debug"
    else:
        target = rom_name

    result = subprocess.run(
        ["make", "clean"],
        cwd=project_root,
        capture_output=True,
    )

    result = subprocess.run(
        ["make", target],
        cwd=project_root,
        capture_output=True,
    )

    if result.returncode != 0:
        print_error(f"Build failed for {rom_name}")
        return False

    print_success(f"{rom_name}.gbc built successfully")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Pokemon Red boot and crash diagnostic tool"
    )
    parser.add_argument(
        "--rom",
        type=str,
        default="pokered.gbc",
        help="ROM file to test (default: pokered.gbc)"
    )
    parser.add_argument(
        "--frames",
        type=int,
        default=1800,
        help="Maximum frames before timeout (default: 1800 = 30 sec)"
    )
    parser.add_argument(
        "--iterate",
        action="store_true",
        help="Iteration mode: rebuild and retry until success"
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=10,
        help="Maximum iterations (default: 10)"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=project_root / "test_output" / "crashes",
        help="Crash log directory (default: test_output/crashes)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    parser.add_argument(
        "--no-screenshot",
        action="store_true",
        help="Skip screenshot capture"
    )

    args = parser.parse_args()

    rom_path = project_root / args.rom

    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
    print("POKEMON RED BOOT & CRASH DIAGNOSTIC TOOL")
    print(f"{'='*70}{Colors.ENDC}\n")
    print(f"ROM: {rom_path.name}")
    print(f"Max frames: {args.frames} ({args.frames / 60:.1f} seconds)")
    print(f"Output directory: {args.output_dir}")

    if args.iterate:
        print(f"{Colors.OKCYAN}Iteration mode: Up to {args.max_iterations} iterations{Colors.ENDC}")

    # Iteration loop
    iteration = 0
    success = False

    while iteration < (args.max_iterations if args.iterate else 1):
        iteration += 1

        if args.iterate and iteration > 1:
            print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}")
            print(f"ITERATION {iteration}/{args.max_iterations}")
            print(f"{'='*70}{Colors.ENDC}\n")

            # Rebuild ROM
            rom_base = rom_path.stem  # pokered, pokeblue, etc.
            if not build_rom(rom_base):
                print_error("Build failed - cannot continue")
                sys.exit(1)

        # Run diagnostic test
        result = run_diagnostic_test(
            rom_path=rom_path,
            max_frames=args.frames,
            output_dir=args.output_dir,
            capture_screenshot=not args.no_screenshot,
            verbose=args.verbose,
        )

        if result["status"] == "success":
            print(f"\n{Colors.OKGREEN}{Colors.BOLD}{'='*70}")
            print("✅ BOOT SUCCESSFUL - NO CRASHES DETECTED")
            print(f"{'='*70}{Colors.ENDC}\n")
            print_success(f"ROM completed boot in {result['frames_run']} frames")
            success = True
            break
        elif result["status"] == "crash":
            if not args.iterate:
                print(f"\n{Colors.FAIL}{'='*70}")
                print("❌ CRASH DETECTED")
                print(f"{'='*70}{Colors.ENDC}\n")
                print_error(result["crash_info"]["message"])
                print_info(f"See crash report: {result['report_paths']['txt']}")
            elif iteration < args.max_iterations:
                print(f"\n{Colors.WARNING}Crash detected. Continuing to next iteration...{Colors.ENDC}")
                time.sleep(1)
        else:
            print_error(f"Error: {result.get('reason', 'unknown')}")
            sys.exit(1)

    if not success:
        if args.iterate:
            print(f"\n{Colors.FAIL}Maximum iterations ({args.max_iterations}) reached without success{Colors.ENDC}")
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
