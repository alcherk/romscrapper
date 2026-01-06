"""ROM filename normalization for better matching."""

import re
from typing import Optional


# Patterns to strip from ROM filenames
# These are common ROM naming conventions that interfere with matching
STRIP_PATTERNS = [
    # Region codes
    r"\(USA\)",
    r"\(Europe\)",
    r"\(Japan\)",
    r"\(World\)",
    r"\(EU\)",
    r"\(US\)",
    r"\(JP\)",
    r"\(UK\)",
    r"\(U\)",  # USA (single letter)
    r"\(E\)",  # Europe (single letter)
    r"\(J\)",  # Japan (single letter)
    r"\(W\)",  # World (single letter)
    r"\(France\)",
    r"\(Germany\)",
    r"\(Spain\)",
    r"\(Italy\)",
    r"\(Australia\)",
    r"\(Korea\)",
    r"\(Asia\)",
    r"\(En,Fr,De,Es,It\)",  # Multi-language
    r"\(En,Fr,De\)",
    # Version info
    r"\(Rev\s+[A-Z0-9]\)",
    r"\(Rev\s+\d+\)",
    r"\[Rev\s+[A-Z0-9]\]",
    r"\(v\d+\.\d+\)",
    r"\(v\d+\)",
    r"\[v\d+\.\d+\]",
    # Status flags
    r"\[!\]",  # Good dump
    r"\[a\d*\]",  # Alternate
    r"\[b\d*\]",  # Bad dump
    r"\[f\d*\]",  # Fixed
    r"\[h\d*\]",  # Hack
    r"\[o\d*\]",  # Overdump
    r"\[p\d*\]",  # Pirate
    r"\[t\d*\]",  # Trained
    r"\[T\+.*?\]",  # Translation
    r"\[T-.*?\]",
    # Special editions
    r"\(Unl\)",  # Unlicensed
    r"\(Beta.*?\)",
    r"\(Proto.*?\)",
    r"\(Sample\)",
    r"\(Demo.*?\)",
    r"\(Promo\)",
    # Misc
    r"\(Disc\s+\d+\)",
    r"\(Disk\s+\d+\)",
    r"\[BIOSs*\]",
    r"\[BIOS\]",
    # Additional common tags
    r"\(Virtual Console\)",
    r"\(VC\)",
    r"\(\d{4}(?:-\d{2}){0,2}\)",  # Dates
]


def normalize_rom_name(filename: str, platform: Optional[str] = None) -> str:
    """
    Normalize a ROM filename for better matching against game databases.

    Removes region codes, version info, dump status flags, and other
    common ROM naming conventions that interfere with title matching.

    Args:
        filename: The ROM filename (with or without extension)
        platform: Optional platform hint (currently unused, reserved for platform-specific rules)

    Returns:
        Normalized name suitable for fuzzy matching
    """
    # Remove file extension if present
    name = filename
    for ext in [
        ".nes",
        ".snes",
        ".smc",
        ".sfc",
        ".n64",
        ".z64",
        ".v64",
        ".iso",
        ".gcm",
        ".rvz",
        ".wbfs",
        ".wad",
        ".gb",
        ".gbc",
        ".gba",
        ".nds",
        ".md",
        ".gen",
        ".smd",
        ".sms",
        ".gg",
        ".bin",
        ".cue",
        ".chd",
        ".cso",
        ".pbp",
        ".zip",
        ".7z",
        ".rar",
    ]:
        if name.lower().endswith(ext):
            name = name[: -len(ext)]
            break

    # Apply all strip patterns
    for pattern in STRIP_PATTERNS:
        name = re.sub(pattern, "", name, flags=re.IGNORECASE)

    # Remove extra whitespace and punctuation artifacts
    name = re.sub(r"\s+", " ", name)  # Multiple spaces to single
    name = re.sub(r"\s*[-_,]\s*$", "", name)  # Trailing punctuation
    name = re.sub(r"^\s*[-_,]\s*", "", name)  # Leading punctuation
    name = name.strip()

    # Special case: "The" at the end -> move to front
    # e.g., "Legend of Zelda, The" -> "The Legend of Zelda"
    if ", the" in name.lower():
        name = re.sub(r",\s*the\s*$", "", name, flags=re.IGNORECASE)
        name = f"The {name}"

    return name


def extract_region_hint(filename: str) -> Optional[str]:
    """
    Extract region hint from ROM filename if present.

    Returns region code (lowercase) like 'us', 'eu', 'jp', or None.
    """
    region_map = {
        r"\(USA\)": "us",
        r"\(US\)": "us",
        r"\(Europe\)": "eu",
        r"\(EU\)": "eu",
        r"\(Japan\)": "jp",
        r"\(JP\)": "jp",
        r"\(World\)": "wor",
        r"\(UK\)": "uk",
        r"\(France\)": "fr",
        r"\(Germany\)": "de",
        r"\(Spain\)": "es",
        r"\(Italy\)": "it",
        r"\(Australia\)": "au",
        r"\(Korea\)": "kr",
    }

    for pattern, region in region_map.items():
        if re.search(pattern, filename, flags=re.IGNORECASE):
            return region

    return None


def normalize_game_title(title: str) -> str:
    """
    Normalize a game title from a database for comparison.

    This applies similar normalization to database titles to match
    normalized ROM names.

    Args:
        title: Game title from database

    Returns:
        Normalized title
    """
    # Remove subtitle separators and normalize
    title = re.sub(r"\s*[:–-]\s*", " ", title)
    title = re.sub(r"\s+", " ", title)
    title = title.strip()

    return title
