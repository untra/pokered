"""
CRITICAL TEST: Examine register values at loop termination

This test inspects the exact value of register E when the loop terminates
to determine if our DE preservation fix actually works.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))

import pytest
from pyboy import PyBoy

def test_termination_register_values():
    """
    Read memory at termination to see what value E has when cp e triggers.
    Strategy: Add instrumentation to store D and E registers to memory
    right before the comparison at line 193.
    """

    pyboy = PyBoy(
        "qr_test_v3.gbc",
        window="null"
    )

    try:
        # Run until test completes (same as before)
        for _ in range(10_000_000):
            pyboy.tick()

            # Check if test complete (wQRByteIndex stops changing)
            byte_index = pyboy.memory[0xC6C0]

            # Once byte_index reaches 11, run a bit longer then stop
            if byte_index == 11:
                for _ in range(10000):  # Give it time to settle
                    pyboy.tick()
                break

        # Read instrumentation addresses (need to add these to code)
        # Suggested: Store D to $C7F0, E to $C7F1 right before cp e
        reg_d_at_termination = pyboy.memory[0xC7F0]
        reg_e_at_termination = pyboy.memory[0xC7F1]
        module_count_memory = pyboy.memory[0xC6BF]
        iteration_index = pyboy.memory[0xC7F0]  # D register = iteration
        cached_count = pyboy.memory[0xC7F1]      # E register = cached count

        print("\n" + "="*70)
        print("REGISTER STATE AT TERMINATION (line 193)")
        print("="*70)
        print(f"Register D (iteration):      {reg_d_at_termination}")
        print(f"Register E (cached count):   {reg_e_at_termination}")
        print(f"wQRModuleCount (memory):     {module_count_memory}")
        print(f"wQRByteIndex:                {pyboy.memory[0xC6C0]}")
        print(f"wQRCharCount:                {pyboy.memory[0xC6BE]}")
        print()
        print(f"Comparison: cp e means 'compare D ({reg_d_at_termination}) with E ({reg_e_at_termination})'")
        print()

        if reg_e_at_termination != 29:
            print(f"❌ PROBLEM FOUND: E should be 29, but it's {reg_e_at_termination}")
            print(f"   This means the cached module_count in E was corrupted!")
            print()
            print("Possible causes:")
            print("1. IsModuleReserved corrupts E despite stack preservation")
            print("2. SetModuleDark/SetModuleLight corrupt E")
            print("3. GetModuleAddress corrupts E through BC aliasing")
            print("4. Some instruction between lines 157-193 corrupts E")
        else:
            print(f"✓ E is correct (29), problem is elsewhere")
            print(f"  D={reg_d_at_termination}, so loop should terminate when D==29")
            if reg_d_at_termination < 29:
                print(f"  ❌ D should be 29 by now if loop ran correctly!")
                print(f"     Something is making the loop exit early at D={reg_d_at_termination}")

        print("="*70)

    finally:
        pyboy.stop()

if __name__ == "__main__":
    test_termination_register_values()
