"""Asset downloading with progress tracking and error handling."""

import asyncio
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from typing import Optional
from xml.dom import minidom

import httpx
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TaskID,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .cache import MetadataCache
from .config import Settings
from .gamelist import update_gamelist_entry
from .match import find_best_match
from .models import (
    AssetInfo,
    BatchResult,
    DownloadedAsset,
    DownloadResult,
    ImageAssetType,
    ROMFile,
    ROMMetadata,
)
from .providers.base import Provider

console = Console()


class AssetDownloader:
    """Handles downloading assets for ROMs with concurrency control."""

    def __init__(
        self,
        provider: Provider,
        cache: MetadataCache,
        settings: Settings,
        max_concurrency: int = 8,
        skip_existing: bool = True,
        overwrite: bool = False,
    ):
        """
        Initialize asset downloader.

        Args:
            provider: Provider instance
            cache: Metadata cache
            settings: Application settings
            max_concurrency: Max concurrent downloads
            skip_existing: Skip ROMs with existing metadata
            overwrite: Overwrite existing assets
        """
        self.provider = provider
        self.cache = cache
        self.settings = settings
        self.max_concurrency = max_concurrency
        self.skip_existing = skip_existing
        self.overwrite = overwrite
        self.semaphore = asyncio.Semaphore(max_concurrency)
        self.client: Optional[httpx.AsyncClient] = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        """Ensure HTTP client is initialized."""
        if self.client is None:
            self.client = httpx.AsyncClient(
                timeout=60.0,
                follow_redirects=True,
                limits=httpx.Limits(max_connections=self.max_concurrency),
            )
        return self.client

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
    )
    async def _download_file(
        self, url: str, dest_path: Path, progress: Progress, task: TaskID
    ) -> int:
        """
        Download a file with progress tracking and retry logic.

        Args:
            url: URL to download from
            dest_path: Destination file path
            progress: Rich progress instance
            task: Progress task ID

        Returns:
            File size in bytes
        """
        client = await self._ensure_client()

        # Create parent directory if needed
        dest_path.parent.mkdir(parents=True, exist_ok=True)

        # Download with streaming
        async with client.stream("GET", url) as response:
            response.raise_for_status()

            total_size = int(response.headers.get("content-length", 0))
            progress.update(task, total=total_size)

            downloaded = 0
            with open(dest_path, "wb") as f:
                async for chunk in response.aiter_bytes(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)
                    progress.update(task, completed=downloaded)

            return downloaded

    async def _download_asset(
        self,
        asset: AssetInfo,
        dest_path: Path,
        progress: Progress,
    ) -> Optional[DownloadedAsset]:
        """
        Download a single asset.

        Args:
            asset: Asset info
            dest_path: Destination path
            progress: Progress instance

        Returns:
            DownloadedAsset on success, None on failure
        """
        # Check if file exists and skip if not overwriting
        if dest_path.exists() and not self.overwrite:
            size = dest_path.stat().st_size
            return DownloadedAsset(
                asset_type=asset.asset_type,
                local_path=dest_path,
                url=asset.url,
                region=asset.region,
                format=asset.format,
                size_bytes=size,
            )

        # Create progress task
        task_desc = f"  {asset.asset_type} ({asset.format})"
        task = progress.add_task(task_desc, total=None)

        try:
            async with self.semaphore:
                size = await self._download_file(asset.url, dest_path, progress, task)

            progress.update(task, description=f"  [green]✓[/green] {task_desc}")

            return DownloadedAsset(
                asset_type=asset.asset_type,
                local_path=dest_path,
                url=asset.url,
                region=asset.region,
                format=asset.format,
                size_bytes=size,
            )

        except Exception as e:
            progress.update(task, description=f"  [red]✗[/red] {task_desc} - {e}")
            return None

    async def download_rom_assets(
        self,
        rom: ROMFile,
        rom_root: Path,
        download_images: bool = True,
        download_videos: bool = True,
        image_types: list[ImageAssetType] | None = None,
        progress: Optional[Progress] = None,
    ) -> DownloadResult:
        """
        Download all assets for a single ROM.

        Args:
            rom: ROMFile object
            rom_root: Root ROM directory
            download_images: Whether to download images
            download_videos: Whether to download videos
            image_types: Specific image types to download (default: all)
            progress: Optional progress instance

        Returns:
            DownloadResult
        """
        # Check cache and skip if requested
        if self.skip_existing and self.cache.has_metadata(rom.filename):
            return DownloadResult(
                rom_filename=rom.filename,
                success=True,
                skipped=True,
                skipped_reason="Already processed (in cache)",
            )

        # Find game match
        console.print(f"\n[bold]{rom.filename}[/bold]")
        console.print(f"  Normalized: {rom.normalized_name}")

        game_match = await find_best_match(
            self.provider,
            rom.normalized_name,
            rom.platform,
            self.settings.region_priority,
        )

        if not game_match:
            return DownloadResult(
                rom_filename=rom.filename,
                success=False,
                error="No matching game found",
            )

        # Get available assets
        assets_by_type = await self.provider.get_game_assets(
            game_match.provider_id,
            rom.platform,
            self.settings.region_priority,
            self.settings.language_priority,
        )

        downloaded_assets: list[DownloadedAsset] = []

        # Determine which assets to download
        image_types = image_types or [
            ImageAssetType.BOX,
            ImageAssetType.SCREENSHOT,
            ImageAssetType.LOGO,
        ]

        # Download images using KNULLI folder structure
        # KNULLI uses: /roms/<System>/media/{box2d,screenshot,wheel}/game.png
        if download_images:
            for img_type in image_types:
                category = img_type.value
                available = assets_by_type.get(category, [])

                if available:
                    # Take first (highest priority by region)
                    asset = available[0]

                    # Map to KNULLI media folder structure
                    if category == "box":
                        media_subfolder = "box2d"
                    elif category == "screenshot":
                        media_subfolder = "screenshot"
                    elif category == "logo":
                        media_subfolder = "wheel"
                    else:
                        media_subfolder = category

                    dest_path = (
                        rom_root
                        / "media"
                        / media_subfolder
                        / f"{rom.stem}.{asset.format}"
                    )

                    if progress:
                        downloaded = await self._download_asset(asset, dest_path, progress)
                        if downloaded:
                            downloaded_assets.append(downloaded)

        # Download videos using KNULLI folder structure
        if download_videos:
            videos = assets_by_type.get("videos", [])
            if videos:
                asset = videos[0]
                dest_path = rom_root / "media" / "video" / f"{rom.stem}.{asset.format}"

                if progress:
                    downloaded = await self._download_asset(asset, dest_path, progress)
                    if downloaded:
                        downloaded_assets.append(downloaded)

        # Save metadata JSON
        metadata = ROMMetadata(
            rom_filename=rom.filename,
            rom_stem=rom.stem,
            normalized_name=rom.normalized_name,
            platform=rom.platform.value,
            provider=self.provider.name,
            provider_game_id=game_match.provider_id,
            game_title=game_match.title,
            match_score=game_match.match_score,
            match_method=game_match.match_method,
            assets=downloaded_assets,
        )

        # Save to cache
        self.cache.save_rom_metadata(metadata)

        # Also write JSON file in media folder for reference
        import json

        metadata_path = rom_root / "media" / f"{rom.stem}.json"
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        with open(metadata_path, "w") as f:
            json.dump(metadata.model_dump(mode="json"), f, indent=2, default=str)

        # Update gamelist.xml with KNULLI/Batocera format
        try:
            update_gamelist_entry(
                rom_root=rom_root,
                rom_filename=rom.filename,
                game_title=game_match.title,
                assets=[asset.model_dump(mode="json") for asset in downloaded_assets],
                match_score=game_match.match_score,
                match_method=game_match.match_method,
            )
        except Exception as e:
            console.print(f"  [yellow]Warning:[/yellow] Could not update gamelist.xml: {e}")

        return DownloadResult(
            rom_filename=rom.filename,
            success=True,
            game_match=game_match,
            downloaded_assets=downloaded_assets,
        )

    async def close(self) -> None:
        """Close HTTP client."""
        if self.client:
            await self.client.aclose()
            self.client = None


async def download_batch(
    roms: list[ROMFile],
    rom_root: Path,
    provider: Provider,
    cache: MetadataCache,
    settings: Settings,
    download_images: bool = True,
    download_videos: bool = True,
    image_types: list[ImageAssetType] | None = None,
    max_concurrency: int = 8,
    skip_existing: bool = True,
    overwrite: bool = False,
) -> BatchResult:
    """
    Download assets for a batch of ROMs.

    Args:
        roms: List of ROMFile objects
        rom_root: Root ROM directory
        provider: Provider instance
        cache: Metadata cache
        settings: Application settings
        download_images: Whether to download images
        download_videos: Whether to download videos
        image_types: Specific image types to download
        max_concurrency: Max concurrent downloads
        skip_existing: Skip already processed ROMs
        overwrite: Overwrite existing files

    Returns:
        BatchResult summary
    """
    import time

    start_time = time.time()

    downloader = AssetDownloader(
        provider=provider,
        cache=cache,
        settings=settings,
        max_concurrency=max_concurrency,
        skip_existing=skip_existing,
        overwrite=overwrite,
    )

    results: list[DownloadResult] = []
    total_bytes = 0
    total_assets = 0

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        DownloadColumn(),
        TransferSpeedColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        for rom in roms:
            result = await downloader.download_rom_assets(
                rom=rom,
                rom_root=rom_root,
                download_images=download_images,
                download_videos=download_videos,
                image_types=image_types,
                progress=progress,
            )
            results.append(result)

            if result.success:
                total_assets += len(result.downloaded_assets)
                total_bytes += sum(a.size_bytes for a in result.downloaded_assets)

    await downloader.close()

    # Compute summary
    successful = sum(1 for r in results if r.success and not r.skipped)
    failed = sum(1 for r in results if not r.success)
    skipped = sum(1 for r in results if r.skipped)
    errors = [r.error for r in results if r.error]

    duration = time.time() - start_time

    return BatchResult(
        total_roms=len(roms),
        successful=successful,
        failed=failed,
        skipped=skipped,
        total_assets_downloaded=total_assets,
        total_bytes_downloaded=total_bytes,
        duration_seconds=duration,
        errors=errors,
    )
