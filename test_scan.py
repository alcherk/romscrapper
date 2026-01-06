#!/usr/bin/env python3
"""Quick test to show what the scanner finds."""

from pathlib import Path
from romscrape.scan import scan_rom_directory, print_scan_summary

# Scan the NES ROMs directory
rom_root = Path.home() / "Downloads" / "nes_roms"

print(f"\nScanning: {rom_root}\n")

roms, result = scan_rom_directory(
    rom_root=rom_root,
    recursive=True,
    show_progress=True,
)

print_scan_summary(result)

# Show first 10 ROMs with normalized names
print("\n" + "="*80)
print("Sample ROMs (first 10):")
print("="*80)
print(f"{'Original Filename':<50} {'Normalized Name':<30}")
print("-"*80)

for rom in roms[:10]:
    print(f"{rom.filename:<50} {rom.normalized_name:<30}")

if len(roms) > 10:
    print(f"\n... and {len(roms) - 10} more ROMs")
