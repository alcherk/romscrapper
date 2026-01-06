"""Command-line interface for ROMScrape."""

import asyncio
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from . import __version__
from .cache import MetadataCache
from .config import get_settings
from .download import download_batch
from .models import ImageAssetType
from .providers.screenscraper import ScreenScraperProvider
from .scan import print_scan_summary, scan_rom_directory

app = typer.Typer(
    name="romscrape",
    help="Cross-platform CLI tool for enriching ROM libraries with media assets",
    add_completion=False,
)
console = Console()


def version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        console.print(f"ROMScrape version {__version__}")
        raise typer.Exit()


@app.command()
def main(
    rom_root: Path = typer.Argument(
        ...,
        help="Root directory containing ROM files",
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
    ),
    provider: str = typer.Option(
        "screenscraper",
        "--provider",
        "-p",
        help="Provider to use (currently only 'screenscraper')",
    ),
    images: bool = typer.Option(
        True,
        "--images/--no-images",
        help="Download image assets",
    ),
    videos: bool = typer.Option(
        True,
        "--videos/--no-videos",
        help="Download video assets",
    ),
    skip_existing: bool = typer.Option(
        True,
        "--skip-existing/--no-skip-existing",
        help="Skip ROMs that are already in cache",
    ),
    overwrite: bool = typer.Option(
        False,
        "--overwrite",
        help="Overwrite existing asset files",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Scan and match only, don't download",
    ),
    max_concurrency: int = typer.Option(
        8,
        "--max-concurrency",
        "-c",
        help="Maximum concurrent downloads",
        min=1,
        max=50,
    ),
    rps: float = typer.Option(
        2.0,
        "--rps",
        help="Requests per second limit",
        min=0.1,
        max=100.0,
    ),
    regions: Optional[str] = typer.Option(
        None,
        "--regions",
        help="Comma-separated region priority (e.g., 'us,eu,jp')",
    ),
    languages: Optional[str] = typer.Option(
        None,
        "--languages",
        help="Comma-separated language priority (e.g., 'en,fr,jp')",
    ),
    recursive: bool = typer.Option(
        True,
        "--recursive/--no-recursive",
        help="Recursively scan subdirectories",
    ),
    update_descriptions: bool = typer.Option(
        False,
        "--update-descriptions",
        help="Update gamelist.xml descriptions from database (no downloads)",
    ),
    rom_file: Optional[str] = typer.Option(
        None,
        "--rom-file",
        help="Update only this specific ROM file (use with --update-descriptions)",
    ),
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        callback=version_callback,
        is_eager=True,
        help="Show version and exit",
    ),
) -> None:
    """
    Scan ROM directory and download media assets from providers.

    Example:
        romscrape ~/roms --provider screenscraper --images --videos
    """
    # Print banner
    console.print(
        Panel.fit(
            f"[bold cyan]ROMScrape[/bold cyan] v{__version__}\n"
            "Enrich your ROM library with media assets",
            border_style="cyan",
        )
    )

    # Load settings
    settings = get_settings()

    # Override settings with CLI args if provided
    if regions:
        settings.romscrape_regions = regions
    if languages:
        settings.romscrape_languages = languages
    if rps:
        settings.romscrape_rps = rps

    # Validate provider selection
    if provider != "screenscraper":
        console.print(f"[red]Error:[/red] Unknown provider '{provider}'")
        console.print("Currently only 'screenscraper' is supported")
        raise typer.Exit(1)

    # Validate ScreenScraper credentials
    if not settings.validate_screenscraper():
        console.print("[red]Error:[/red] ScreenScraper credentials not configured")
        console.print("\nPlease set the following environment variables:")
        console.print("  SCREENSCRAPER_DEV_ID")
        console.print("  SCREENSCRAPER_DEV_PASSWORD")
        console.print("  SCREENSCRAPER_SOFT_NAME")
        console.print("\nOr create a .env file with these values.")
        console.print("Register at: https://www.screenscraper.fr/")
        raise typer.Exit(1)

    # Print configuration
    console.print("\n[bold]Configuration:[/bold]")
    console.print(f"  ROM Root:      {rom_root}")
    console.print(f"  Provider:      {provider}")
    console.print(f"  Images:        {images}")
    console.print(f"  Videos:        {videos}")
    console.print(f"  Skip existing: {skip_existing}")
    console.print(f"  Overwrite:     {overwrite}")
    console.print(f"  Dry run:       {dry_run}")
    console.print(f"  Concurrency:   {max_concurrency}")
    console.print(f"  Rate limit:    {rps} req/s")
    console.print(f"  Regions:       {', '.join(settings.region_priority)}")
    console.print(f"  Languages:     {', '.join(settings.language_priority)}")

    # Handle update-descriptions mode
    if update_descriptions:
        if rom_file:
            console.print(f"\n[bold cyan]Mode:[/bold cyan] Update description for '{rom_file}'")
        else:
            console.print("\n[bold cyan]Mode:[/bold cyan] Update descriptions for all ROMs")
        asyncio.run(
            run_update_descriptions(
                rom_root=rom_root,
                settings=settings,
                rom_file=rom_file,
            )
        )
        raise typer.Exit(0)

    # Step 1: Scan ROMs
    console.print("\n[bold cyan]Step 1:[/bold cyan] Scanning ROM directory...")
    roms, scan_result = scan_rom_directory(
        rom_root=rom_root,
        recursive=recursive,
        show_progress=True,
    )

    print_scan_summary(scan_result)

    if not roms:
        console.print("\n[yellow]No ROM files found.[/yellow]")
        raise typer.Exit(0)

    # Stop here if dry run
    if dry_run:
        console.print("\n[yellow]Dry run complete. No assets downloaded.[/yellow]")
        raise typer.Exit(0)

    # Step 2: Download assets
    console.print("\n[bold cyan]Step 2:[/bold cyan] Downloading assets...")

    # Determine image types to download
    image_types = [ImageAssetType.BOX, ImageAssetType.SCREENSHOT, ImageAssetType.LOGO]

    # Run async download
    asyncio.run(
        run_download(
            roms=roms,
            rom_root=rom_root,
            settings=settings,
            download_images=images,
            download_videos=videos,
            image_types=image_types if images else None,
            max_concurrency=max_concurrency,
            skip_existing=skip_existing,
            overwrite=overwrite,
        )
    )


async def run_download(
    roms,
    rom_root: Path,
    settings,
    download_images: bool,
    download_videos: bool,
    image_types,
    max_concurrency: int,
    skip_existing: bool,
    overwrite: bool,
) -> None:
    """Async wrapper for download process."""
    # Initialize provider
    provider = ScreenScraperProvider(settings, rate_limit=settings.romscrape_rps)

    # Initialize cache
    cache_path = Path(settings.romscrape_cache_db)
    cache = MetadataCache(cache_path)

    try:
        # Download batch
        result = await download_batch(
            roms=roms,
            rom_root=rom_root,
            provider=provider,
            cache=cache,
            settings=settings,
            download_images=download_images,
            download_videos=download_videos,
            image_types=image_types,
            max_concurrency=max_concurrency,
            skip_existing=skip_existing,
            overwrite=overwrite,
        )

        # Print summary
        print_download_summary(result)

    finally:
        await provider.close()
        cache.close()


async def run_update_descriptions(
    rom_root: Path,
    settings,
    rom_file: Optional[str] = None,
) -> None:
    """Update gamelist.xml descriptions from provider database."""
    from .gamelist import update_gamelist_entry
    from .models import Platform

    # Initialize provider
    provider = ScreenScraperProvider(settings, rate_limit=settings.romscrape_rps)

    # Initialize cache
    cache_path = Path(settings.romscrape_cache_db)
    cache = MetadataCache(cache_path)

    try:
        # Get cached ROM(s)
        console.print("\n[bold cyan]Step 1:[/bold cyan] Loading cached ROM metadata...")

        if rom_file:
            # Get specific ROM
            rom_metadata = cache.get_rom_metadata(rom_file)
            if not rom_metadata:
                console.print(f"[red]Error:[/red] ROM '{rom_file}' not found in cache")
                console.print("[yellow]Run a normal scrape for this ROM first.[/yellow]")
                return
            cached_roms = [rom_metadata]
            console.print(f"Found ROM: {rom_file}")
        else:
            # Get all cached ROMs
            cached_roms = cache.get_all_metadata()
            if not cached_roms:
                console.print("[yellow]No cached ROMs found. Run a normal scrape first.[/yellow]")
                return
            console.print(f"Found {len(cached_roms)} cached ROM(s)")

        # Update descriptions
        console.print(f"\n[bold cyan]Step 2:[/bold cyan] Fetching descriptions from {provider.name}...")

        updated = 0
        failed = 0

        for rom_metadata in cached_roms:
            rom_filename = rom_metadata.rom_filename
            console.print(f"\n[bold]{rom_filename}[/bold]")

            try:
                # Get platform from metadata
                platform = Platform(rom_metadata.platform)

                # Fetch description
                description = await provider.get_game_description(
                    game_id=rom_metadata.provider_game_id,
                    platform=platform,
                    language_priority=settings.language_priority,
                )

                if description:
                    console.print(f"  ✓ Got description ({len(description)} chars)")

                    # Update gamelist.xml
                    update_gamelist_entry(
                        rom_root=rom_root,
                        rom_filename=rom_filename,
                        game_title=rom_metadata.game_title,
                        assets=[asset.model_dump(mode="json") for asset in rom_metadata.assets],
                        match_score=rom_metadata.match_score,
                        match_method=rom_metadata.match_method,
                        description=description,
                    )
                    updated += 1
                else:
                    console.print("  [yellow]No description available[/yellow]")

            except Exception as e:
                console.print(f"  [red]✗[/red] Error: {e}")
                failed += 1

        # Print summary
        console.print("\n[bold green]✓[/bold green] Update complete!")
        console.print(f"  Updated:  {updated}")
        console.print(f"  Failed:   {failed}")
        console.print(f"  Skipped:  {len(cached_roms) - updated - failed}")

    finally:
        await provider.close()
        cache.close()


def print_download_summary(result) -> None:
    """Print batch download summary."""
    console.print("\n[bold green]✓[/bold green] Download complete!")

    # Create summary table
    table = Table(show_header=False, box=None)
    table.add_column("Metric", style="bold")
    table.add_column("Value")

    table.add_row("Total ROMs", str(result.total_roms))
    table.add_row("Successful", f"[green]{result.successful}[/green]")
    table.add_row("Failed", f"[red]{result.failed}[/red]" if result.failed else "0")
    table.add_row("Skipped", f"[yellow]{result.skipped}[/yellow]" if result.skipped else "0")
    table.add_row("Assets Downloaded", str(result.total_assets_downloaded))

    # Format bytes
    size_mb = result.total_bytes_downloaded / (1024 * 1024)
    table.add_row("Total Size", f"{size_mb:.2f} MB")

    table.add_row("Duration", f"{result.duration_seconds:.2f}s")

    console.print(table)

    # Print errors if any
    if result.errors:
        console.print("\n[bold red]Errors:[/bold red]")
        for error in result.errors[:10]:  # Limit to first 10
            console.print(f"  • {error}")
        if len(result.errors) > 10:
            console.print(f"  ... and {len(result.errors) - 10} more")


if __name__ == "__main__":
    app()
