"""Data models for ROM scraping operations."""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class AssetType(str, Enum):
    """Types of assets that can be downloaded."""

    BOX_2D = "box-2D"
    BOX_3D = "box-3D"
    BOX_TEXTURE = "box-texture"
    SCREENSHOT_TITLE = "ss-title"
    SCREENSHOT_INGAME = "ss"
    LOGO = "wheel"
    VIDEO_NORMALIZED = "video-normalized"
    VIDEO = "video"


class ImageAssetType(str, Enum):
    """Image asset types with priority order."""

    BOX = "box"  # Box art (2D/3D)
    SCREENSHOT = "screenshot"  # Screenshots (title/ingame)
    LOGO = "logo"  # Wheel/logo assets


class Platform(str, Enum):
    """Supported ROM platforms/systems."""

    NES = "nes"
    SNES = "snes"
    N64 = "n64"
    GAMECUBE = "gc"
    WII = "wii"
    GAMEBOY = "gb"
    GAMEBOY_COLOR = "gbc"
    GAMEBOY_ADVANCE = "gba"
    NINTENDO_DS = "nds"
    SEGA_GENESIS = "genesis"
    SEGA_MASTER_SYSTEM = "sms"
    SEGA_GAME_GEAR = "gg"
    SEGA_CD = "segacd"
    SEGA_SATURN = "saturn"
    SEGA_DREAMCAST = "dreamcast"
    PLAYSTATION = "psx"
    PLAYSTATION_2 = "ps2"
    PSP = "psp"
    ATARI_2600 = "atari2600"
    ATARI_7800 = "atari7800"
    UNKNOWN = "unknown"


# Extension to platform mapping for auto-detection
EXTENSION_TO_PLATFORM = {
    ".nes": Platform.NES,
    ".snes": Platform.SNES,
    ".smc": Platform.SNES,
    ".sfc": Platform.SNES,
    ".n64": Platform.N64,
    ".z64": Platform.N64,
    ".v64": Platform.N64,
    ".iso": Platform.UNKNOWN,  # Multiple platforms use ISO
    ".gcm": Platform.GAMECUBE,
    ".rvz": Platform.GAMECUBE,
    ".wbfs": Platform.WII,
    ".wad": Platform.WII,
    ".gb": Platform.GAMEBOY,
    ".gbc": Platform.GAMEBOY_COLOR,
    ".gba": Platform.GAMEBOY_ADVANCE,
    ".nds": Platform.NINTENDO_DS,
    ".md": Platform.SEGA_GENESIS,
    ".gen": Platform.SEGA_GENESIS,
    ".smd": Platform.SEGA_GENESIS,
    ".sms": Platform.SEGA_MASTER_SYSTEM,
    ".gg": Platform.SEGA_GAME_GEAR,
    ".bin": Platform.SEGA_GENESIS,  # Often Genesis, but ambiguous
    ".cue": Platform.UNKNOWN,  # Multiple platforms use CUE/BIN
    ".chd": Platform.UNKNOWN,
    ".cso": Platform.PSP,
    ".pbp": Platform.PSP,
}


class ROMFile(BaseModel):
    """Represents a ROM file discovered during scanning."""

    path: Path
    filename: str
    stem: str  # Filename without extension
    extension: str
    normalized_name: str  # Cleaned name for matching
    platform: Platform
    size_bytes: int
    is_archive: bool = False  # True if ROM is in ZIP archive
    archive_internal_name: Optional[str] = None  # Original ROM name inside ZIP


class GameMatch(BaseModel):
    """Represents a matched game from a provider."""

    provider_id: str
    title: str
    platform: str
    year: Optional[int] = None
    publisher: Optional[str] = None
    developer: Optional[str] = None
    description: Optional[str] = None
    match_score: float  # Fuzzy match score (0-100)
    match_method: str  # "exact" or "fuzzy"


class AssetInfo(BaseModel):
    """Information about a downloadable asset."""

    asset_type: str
    url: str
    region: Optional[str] = None
    format: str  # File extension (png, jpg, mp4, etc.)


class DownloadedAsset(BaseModel):
    """Record of a downloaded asset."""

    asset_type: str
    local_path: Path
    url: str
    region: Optional[str] = None
    format: str
    size_bytes: int
    downloaded_at: datetime = Field(default_factory=datetime.now)


class ROMMetadata(BaseModel):
    """Metadata stored for each processed ROM."""

    rom_filename: str
    rom_stem: str
    normalized_name: str
    platform: str
    provider: str
    provider_game_id: str
    game_title: str
    match_score: float
    match_method: str
    assets: list[DownloadedAsset]
    processed_at: datetime = Field(default_factory=datetime.now)
    last_updated: datetime = Field(default_factory=datetime.now)


class ScanResult(BaseModel):
    """Result of scanning a ROM directory."""

    total_roms: int
    by_platform: dict[str, int]
    total_size_bytes: int
    scan_duration_seconds: float


class DownloadResult(BaseModel):
    """Result of downloading assets for a single ROM."""

    rom_filename: str
    success: bool
    game_match: Optional[GameMatch] = None
    downloaded_assets: list[DownloadedAsset] = Field(default_factory=list)
    error: Optional[str] = None
    skipped: bool = False
    skipped_reason: Optional[str] = None


class BatchResult(BaseModel):
    """Overall result of a batch scraping operation."""

    total_roms: int
    successful: int
    failed: int
    skipped: int
    total_assets_downloaded: int
    total_bytes_downloaded: int
    duration_seconds: float
    errors: list[str] = Field(default_factory=list)
