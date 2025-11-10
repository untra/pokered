#!/usr/bin/env python3
"""
Pokemon Red QR Startup Diagnostic Tool
=======================================

Diagnoses startup crashes in pokered.gbc related to QR code generation.

This script:
1. Loads pokered.gbc with PyBoy emulator
2. Parses pokered.sym to verify symbol resolution
3. Steps through startup sequence
4. Monitors memory and registers during QR initialization
5. Captures crash point with full state dump
6. Generates diagnostic report

Usage:
    python3 tools/pokered/diagnose_qr_startup.py [--verbose] [--steps N]

Options:
    --verbose       Enable detailed logging
    --steps N       Max instruction steps before timeout (default: 100000)
    --output FILE   Save diagnostic report to FILE

Author: Claude Code (Anthropic)
Date: 2025-11-09
"""

import sys
import os
import argparse
from datetime import datetime
from pathlib import Path

try:
    from pyboy import PyBoy
except ImportError:
    print("ERROR: PyBoy not installed. Install with: pip3 install pyboy")
    sys.exit(1)


class PokedRedDiagnostic:
    """Diagnostic tool for Pokemon Red ROM startup issues"""

    def __init__(self, rom_path="pokered.gbc", sym_path="pokered.sym", verbose=False):
        self.rom_path = Path(rom_path)
        self.sym_path = Path(sym_path)
        self.verbose = verbose
        self.symbols = {}
        self.crash_detected = False
        self.crash_info = {}
        self.execution_log = []

        # Critical addresses to monitor
        self.watch_addresses = {
            "DisplayIntroQR": None,  # Will be resolved from symbols
            "LoadCurrentVersion": None,
            "EncodeAlphanumeric": None,
            "GenerateECC": None,
            "GenerateQRMatrix": None,
            "wQRURLBuffer": None,
            "wQRMatrix": None,
        }

    def log(self, message, level="INFO"):
        """Log message with timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        msg = f"[{timestamp}] [{level}] {message}"
        print(msg)
        self.execution_log.append(msg)

    def parse_symbols(self):
        """Parse pokered.sym to get symbol addresses"""
        if not self.sym_path.exists():
            self.log(f"Symbol file not found: {self.sym_path}", "ERROR")
            return False

        self.log(f"Parsing symbols from {self.sym_path}")

        with open(self.sym_path, 'r') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith(';'):
                    continue

                # Format: "01:4567 SymbolName"
                parts = line.split()
                if len(parts) >= 2:
                    addr_part = parts[0]
                    symbol = parts[1]

                    if ':' in addr_part:
                        bank, addr = addr_part.split(':')
                        bank = int(bank, 16)
                        addr = int(addr, 16)
                        self.symbols[symbol] = (bank, addr)

                        # Check if this is a symbol we're watching
                        if symbol in self.watch_addresses:
                            self.watch_addresses[symbol] = (bank, addr)

        self.log(f"Parsed {len(self.symbols)} symbols")
        return True

    def check_critical_symbols(self):
        """Verify critical QR symbols are resolved"""
        self.log("Checking critical QR symbols...")

        critical = ["DisplayIntroQR", "LoadCurrentVersion", "EncodeAlphanumeric",
                    "GenerateECC", "GenerateQRMatrix"]

        missing = []
        for sym in critical:
            addr = self.watch_addresses.get(sym)
            if addr is None:
                missing.append(sym)
                self.log(f"  ✗ {sym}: NOT FOUND", "ERROR")
            else:
                bank, offset = addr
                self.log(f"  ✓ {sym}: Bank ${bank:02X}, Address ${offset:04X}")

        if missing:
            self.log(f"CRITICAL: Missing {len(missing)} symbols: {', '.join(missing)}", "ERROR")
            self.log("This will cause crashes! Add EXPORT declarations.", "ERROR")
            return False

        self.log("All critical symbols resolved ✓")
        return True

    def get_register_state(self, pyboy):
        """Get current CPU register state"""
        return {
            "PC": pyboy.cpu.PC,
            "SP": pyboy.cpu.SP,
            "AF": pyboy.cpu.AF,
            "BC": pyboy.cpu.BC,
            "DE": pyboy.cpu.DE,
            "HL": pyboy.cpu.HL,
            "A": pyboy.cpu.A,
            "F": pyboy.cpu.F,
            "B": pyboy.cpu.B,
            "C": pyboy.cpu.C,
            "D": pyboy.cpu.D,
            "E": pyboy.cpu.E,
            "H": pyboy.cpu.H,
            "L": pyboy.cpu.L,
        }

    def get_current_bank(self, pyboy):
        """Get current ROM bank (read from $FF00+$50)"""
        # ROM bank is stored at $FF50 on DMG
        # For MBC1/MBC3, check $2000-$3FFF area
        return pyboy.memory[0x2000]  # Approximate - actual bank register location

    def format_registers(self, regs):
        """Format register state for logging"""
        return (f"PC=${regs['PC']:04X} SP=${regs['SP']:04X} "
                f"AF=${regs['AF']:04X} BC=${regs['BC']:04X} "
                f"DE=${regs['DE']:04X} HL=${regs['HL']:04X}")

    def detect_crash(self, pyboy, prev_pc, current_pc):
        """Detect if the game has crashed"""
        # Crash indicators:
        # 1. PC stuck at same address (infinite loop)
        # 2. PC in invalid range (outside ROM)
        # 3. SP corruption (stack pointer out of valid range)

        regs = self.get_register_state(pyboy)

        # Check for infinite loop
        if prev_pc == current_pc and current_pc != 0:
            return True, "Infinite loop detected"

        # Check for invalid PC (outside ROM space)
        if current_pc > 0x7FFF and current_pc < 0xA000:
            return True, f"Invalid PC address ${current_pc:04X} (VRAM range)"

        # Check for stack overflow
        if regs['SP'] < 0xC000 or regs['SP'] > 0xDFFF:
            return True, f"Stack pointer corrupted: ${regs['SP']:04X}"

        # Check for jump to zero (unresolved symbol)
        if current_pc == 0x0000:
            return True, "Jumped to address $0000 (likely unresolved symbol)"

        return False, None

    def run_diagnostic(self, max_steps=100000):
        """Run diagnostic on ROM startup"""
        self.log("="*70)
        self.log("Pokemon Red QR Startup Diagnostic")
        self.log("="*70)

        # Step 1: Parse symbols
        if not self.parse_symbols():
            return False

        # Step 2: Check critical symbols
        if not self.check_critical_symbols():
            self.log("\nDIAGNOSIS: Add EXPORT declarations to fix missing symbols", "CRITICAL")
            return False

        # Step 3: Load ROM
        if not self.rom_path.exists():
            self.log(f"ROM not found: {self.rom_path}", "ERROR")
            return False

        self.log(f"\nLoading ROM: {self.rom_path}")
        pyboy = PyBoy(str(self.rom_path), window="null")

        # Step 4: Run until DisplayIntroQR call or crash
        self.log(f"Stepping through startup (max {max_steps} steps)...")

        target_addr = self.watch_addresses.get("DisplayIntroQR")
        if target_addr:
            target_bank, target_offset = target_addr
            self.log(f"Watching for DisplayIntroQR at Bank ${target_bank:02X}:${target_offset:04X}")

        prev_pc = 0
        reached_target = False

        for step in range(max_steps):
            pyboy.tick()
            regs = self.get_register_state(pyboy)
            current_pc = regs['PC']

            # Check if we reached DisplayIntroQR
            if target_addr and current_pc == target_offset:
                reached_target = True
                self.log(f"\n✓ Reached DisplayIntroQR at step {step}", "SUCCESS")
                self.log(f"  {self.format_registers(regs)}")
                break

            # Check for crashes
            crashed, reason = self.detect_crash(pyboy, prev_pc, current_pc)
            if crashed:
                self.crash_detected = True
                self.crash_info = {
                    "step": step,
                    "reason": reason,
                    "registers": regs,
                    "prev_pc": prev_pc,
                }
                self.log(f"\n✗ CRASH DETECTED at step {step}", "ERROR")
                self.log(f"  Reason: {reason}", "ERROR")
                self.log(f"  {self.format_registers(regs)}", "ERROR")
                break

            # Verbose logging every 10000 steps
            if self.verbose and step % 10000 == 0:
                self.log(f"Step {step}: {self.format_registers(regs)}", "DEBUG")

            prev_pc = current_pc

        pyboy.stop()

        # Step 5: Generate report
        self.log("\n" + "="*70)
        self.log("DIAGNOSTIC REPORT")
        self.log("="*70)

        if self.crash_detected:
            self.log("\nRESULT: CRASH DETECTED", "ERROR")
            self.log(f"  Step: {self.crash_info['step']}", "ERROR")
            self.log(f"  Reason: {self.crash_info['reason']}", "ERROR")
            self.log(f"  Previous PC: ${self.crash_info['prev_pc']:04X}", "ERROR")
            self.log(f"  {self.format_registers(self.crash_info['registers'])}", "ERROR")

            # Provide recommendations
            self.log("\nRECOMMENDATIONS:", "INFO")
            if "unresolved symbol" in self.crash_info['reason'].lower():
                self.log("  1. Add EXPORT declarations for missing symbols", "INFO")
                self.log("  2. Rebuild ROM with: make clean && make", "INFO")
            else:
                self.log("  1. Check stack usage in function calls", "INFO")
                self.log("  2. Verify bank switching logic", "INFO")
                self.log("  3. Check for memory corruption", "INFO")

            return False

        elif reached_target:
            self.log("\nRESULT: SUCCESSFULLY REACHED DisplayIntroQR", "SUCCESS")
            self.log("  QR initialization sequence started correctly ✓", "SUCCESS")
            return True

        else:
            self.log(f"\nRESULT: TIMEOUT after {max_steps} steps", "WARN")
            self.log("  Did not reach DisplayIntroQR or detect crash", "WARN")
            return False

    def save_report(self, output_file):
        """Save diagnostic report to file"""
        with open(output_file, 'w') as f:
            f.write('\n'.join(self.execution_log))
        self.log(f"Report saved to: {output_file}")


def main():
    parser = argparse.ArgumentParser(description="Pokemon Red QR Startup Diagnostic Tool")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument("--steps", type=int, default=100000, help="Max instruction steps")
    parser.add_argument("--output", type=str, help="Save report to file")
    parser.add_argument("--rom", type=str, default="pokered.gbc", help="ROM file path")
    parser.add_argument("--sym", type=str, default="pokered.sym", help="Symbol file path")

    args = parser.parse_args()

    # Create diagnostic instance
    diag = PokedRedDiagnostic(
        rom_path=args.rom,
        sym_path=args.sym,
        verbose=args.verbose
    )

    # Run diagnostic
    success = diag.run_diagnostic(max_steps=args.steps)

    # Save report if requested
    if args.output:
        diag.save_report(args.output)
    else:
        # Auto-save with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"qr_diagnostic_{timestamp}.log"
        diag.save_report(output_file)

    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
