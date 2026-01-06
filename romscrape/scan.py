"""ROM directory scanning and discovery."""

import time
import zipfile
from pathlib import Path

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .models import EXTENSION_TO_PLATFORM, Platform, ROMFile, ScanResult
from .normalize import normalize_rom_name

console = Console()


# Default ROM extensions to scan for
DEFAULT_ROM_EXTENSIONS = {
    ".nes",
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
    ".zip",  # ZIP archives containing ROMs
}


def detect_platform(file_path: Path) -> Platform:
    """
    Auto-detect platform from file extension.

    Args:
        file_path: Path to the ROM file

    Returns:
        Platform enum value
    """
    ext = file_path.suffix.lower()
    return EXTENSION_TO_PLATFORM.get(ext, Platform.UNKNOWN)


def extract_rom_from_zip(zip_path: Path) -> tuple[str, Platform] | None:
    """
    Extract ROM information from a ZIP archive.

    Args:
        zip_path: Path to the ZIP file

    Returns:
        Tuple of (internal_rom_filename, platform) or None if no ROM found
    """
    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            # Look for ROM files inside the ZIP
            for filename in zf.namelist():
                # Skip directories
                if filename.endswith('/'):
                    continue

                # Check if this is a ROM file
                file_ext = Path(filename).suffix.lower()
                if file_ext in DEFAULT_ROM_EXTENSIONS and file_ext != '.zip':
                    # Found a ROM file
                    platform = EXTENSION_TO_PLATFORM.get(file_ext, Platform.UNKNOWN)
                    if platform != Platform.UNKNOWN:
                        return filename, platform

        return None
    except (zipfile.BadZipFile, Exception):
        return None


def scan_rom_directory(
    rom_root: Path,
    extensions: set[str] | None = None,
    recursive: bool = True,
    show_progress: bool = True,
) -> tuple[list[ROMFile], ScanResult]:
    """
    Scan a directory for ROM files.

    Args:
        rom_root: Root directory to scan
        extensions: Set of file extensions to include (default: DEFAULT_ROM_EXTENSIONS)
        recursive: Whether to scan subdirectories
        show_progress: Whether to show progress spinner

    Returns:
        Tuple of (list of ROMFile objects, ScanResult summary)
    """
    start_time = time.time()
    extensions = extensions or DEFAULT_ROM_EXTENSIONS
    extensions = {ext.lower() for ext in extensions}

    roms: list[ROMFile] = []
    by_platform: dict[str, int] = {}
    total_size = 0

    # Prepare glob pattern
    pattern = "**/*" if recursive else "*"

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        disable=not show_progress,
    ) as progress:
        task = progress.add_task("Scanning ROM directory...", total=None)

        for file_path in rom_root.glob(pattern):
            if not file_path.is_file():
                continue

            ext = file_path.suffix.lower()
            if ext not in extensions:
                continue

            # Handle ZIP archives specially
            if ext == '.zip':
                zip_info = extract_rom_from_zip(file_path)
                if not zip_info:
                    # No ROM found inside ZIP, skip
                    continue

                internal_rom_name, platform = zip_info

                # Use the ZIP's stem (without .zip) for asset naming
                stem = file_path.stem

                # Normalize using the internal ROM name (without its extension)
                internal_stem = Path(internal_rom_name).stem
                normalized = normalize_rom_name(internal_stem, platform.value)
                size = file_path.stat().st_size

                rom = ROMFile(
                    path=file_path,
                    filename=file_path.name,
                    stem=stem,
                    extension=ext,
                    normalized_name=normalized,
                    platform=platform,
                    size_bytes=size,
                    is_archive=True,
                    archive_internal_name=internal_rom_name,
                )
            else:
                # Regular ROM file
                platform = detect_platform(file_path)
                stem = file_path.stem
                normalized = normalize_rom_name(stem, platform.value)
                size = file_path.stat().st_size

                rom = ROMFile(
                    path=file_path,
                    filename=file_path.name,
                    stem=stem,
                    extension=ext,
                    normalized_name=normalized,
                    platform=platform,
                    size_bytes=size,
                )

            roms.append(rom)
            total_size += size

            # Update platform counts
            platform_name = platform.value
            by_platform[platform_name] = by_platform.get(platform_name, 0) + 1

            progress.update(task, description=f"Found {len(roms)} ROMs...")

    duration = time.time() - start_time

    result = ScanResult(
        total_roms=len(roms),
        by_platform=by_platform,
        total_size_bytes=total_size,
        scan_duration_seconds=duration,
    )

    return roms, result


def format_bytes(size_bytes: int) -> str:
    """Format bytes as human-readable size."""
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} PB"


def print_scan_summary(result: ScanResult) -> None:
    """Print a summary of the scan results."""
    console.print(f"\n[bold green]✓[/bold green] Scan complete in {result.scan_duration_seconds:.2f}s")
    console.print(f"  Found [bold]{result.total_roms}[/bold] ROM files ({format_bytes(result.total_size_bytes)})")

    if result.by_platform:
        console.print("\n[bold]By Platform:[/bold]")
        for platform, count in sorted(result.by_platform.items(), key=lambda x: x[1], reverse=True):
            console.print(f"  {platform:20s} {count:5d}")
