"""ScreenScraper provider implementation."""

import asyncio
from typing import Any, Optional
from urllib.parse import urlencode

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from ..config import Settings
from ..models import AssetInfo, GameMatch, ImageAssetType, Platform
from .base import Provider

# ScreenScraper API base URL
BASE_URL = "https://www.screenscraper.fr/api2"

# Platform mapping: our Platform enum -> ScreenScraper platform ID
# Source: https://www.screenscraper.fr/api/systemesListe.php
PLATFORM_MAP = {
    Platform.NES: 3,
    Platform.SNES: 4,
    Platform.N64: 14,
    Platform.GAMECUBE: 13,
    Platform.WII: 16,
    Platform.GAMEBOY: 9,
    Platform.GAMEBOY_COLOR: 10,
    Platform.GAMEBOY_ADVANCE: 12,
    Platform.NINTENDO_DS: 15,
    Platform.SEGA_GENESIS: 1,
    Platform.SEGA_MASTER_SYSTEM: 2,
    Platform.SEGA_GAME_GEAR: 21,
    Platform.SEGA_CD: 20,
    Platform.SEGA_SATURN: 23,
    Platform.SEGA_DREAMCAST: 23,
    Platform.PLAYSTATION: 57,
    Platform.PLAYSTATION_2: 58,
    Platform.PSP: 61,
    Platform.ATARI_2600: 26,
    Platform.ATARI_7800: 43,
}


class ScreenScraperProvider(Provider):
    """ScreenScraper API provider implementation."""

    def __init__(self, settings: Settings, rate_limit: float = 2.0):
        """
        Initialize ScreenScraper provider.

        Args:
            settings: Application settings with API credentials
            rate_limit: Requests per second limit
        """
        super().__init__("screenscraper")
        self.settings = settings
        self.rate_limit = rate_limit
        self._last_request_time = 0.0
        self.client: Optional[httpx.AsyncClient] = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        """Ensure HTTP client is initialized."""
        if self.client is None:
            self.client = httpx.AsyncClient(
                timeout=30.0,
                follow_redirects=True,
                headers={
                    "User-Agent": f"{self.settings.screenscraper_soft_name}/0.1.0",
                },
            )
        return self.client

    async def _rate_limit_wait(self) -> None:
        """Enforce rate limiting between requests."""
        if self.rate_limit <= 0:
            return

        now = asyncio.get_event_loop().time()
        time_since_last = now - self._last_request_time
        min_interval = 1.0 / self.rate_limit

        if time_since_last < min_interval:
            await asyncio.sleep(min_interval - time_since_last)

        self._last_request_time = asyncio.get_event_loop().time()

    def _build_auth_params(self) -> dict[str, str]:
        """Build authentication parameters for API requests."""
        params = {
            "devid": self.settings.screenscraper_dev_id,
            "devpassword": self.settings.screenscraper_dev_password,
            "softname": self.settings.screenscraper_soft_name,
        }

        # Add user credentials if configured (for higher limits)
        if self.settings.screenscraper_username and self.settings.screenscraper_password:
            params["ssid"] = self.settings.screenscraper_username
            params["sspassword"] = self.settings.screenscraper_password

        return params

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
    )
    async def _api_request(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        """
        Make an authenticated API request with retry logic.

        Args:
            endpoint: API endpoint (e.g., 'jeuInfos.php')
            params: Query parameters

        Returns:
            Parsed JSON response

        Raises:
            httpx.HTTPError: On HTTP errors
            ValueError: On invalid response format
        """
        client = await self._ensure_client()
        await self._rate_limit_wait()

        # Combine auth params with request params
        all_params = {**self._build_auth_params(), **params, "output": "json"}

        url = f"{BASE_URL}/{endpoint}"
        response = await client.get(url, params=all_params)
        response.raise_for_status()

        # ScreenScraper sometimes returns invalid JSON with bad escape sequences
        # Try to parse, and if it fails, fix common issues
        try:
            data = response.json()
        except ValueError as e:
            # Fix common JSON issues in ScreenScraper responses
            import json
            import re
            text = response.text

            # Fix invalid escape sequences (e.g., \C, \P, etc. that aren't valid JSON escapes)
            # Valid JSON escapes are: \" \\ \/ \b \f \n \r \t \uXXXX
            # Replace invalid escapes with the character itself
            def fix_escape(match):
                escaped_char = match.group(1)
                valid_escapes = {'"', '\\', '/', 'b', 'f', 'n', 'r', 't', 'u'}
                if escaped_char not in valid_escapes:
                    return escaped_char  # Remove the backslash
                return match.group(0)  # Keep valid escapes

            text = re.sub(r'\\(.)', fix_escape, text)

            try:
                data = json.loads(text)
            except:
                # If still failing, raise the original error
                raise e

        # Check for API errors
        if "header" in data and "erreur" in data["header"]:
            error_msg = data["header"]["erreur"]
            raise ValueError(f"ScreenScraper API error: {error_msg}")

        return data

    async def search_game(
        self,
        title: str,
        platform: Platform,
        region_priority: list[str] | None = None,
    ) -> list[GameMatch]:
        """
        Search for a game by title.

        Args:
            title: Game title (normalized)
            platform: Platform enum
            region_priority: Region preference list (unused for search)

        Returns:
            List of GameMatch objects
        """
        # Get ScreenScraper platform ID
        ss_platform_id = PLATFORM_MAP.get(platform)
        if ss_platform_id is None:
            return []

        try:
            # Use jeuRecherche.php for text search
            data = await self._api_request(
                "jeuRecherche.php",
                {
                    "recherche": title,
                    "systemeid": ss_platform_id,
                },
            )

            # Parse results
            matches = []
            games = data.get("response", {}).get("jeux", [])

            # Handle single result vs multiple
            if isinstance(games, dict):
                games = [games]

            for game in games:
                game_id = str(game.get("id", ""))

                # Extract title from noms list (prefer region matching)
                game_title = "Unknown"
                noms = game.get("noms", [])
                if isinstance(noms, list) and noms:
                    # Try to find title matching region priority
                    if region_priority:
                        for region in region_priority:
                            for nom in noms:
                                if nom.get("region", "").lower() == region.lower():
                                    game_title = nom.get("text", "Unknown")
                                    break
                            if game_title != "Unknown":
                                break
                    # Fallback to first available name
                    if game_title == "Unknown" and noms:
                        game_title = noms[0].get("text", "Unknown")

                year = game.get("annee")

                # Try to parse year
                try:
                    year = int(year) if year else None
                except (ValueError, TypeError):
                    year = None

                matches.append(
                    GameMatch(
                        provider_id=game_id,
                        title=game_title,
                        platform=platform.value,
                        year=year,
                        match_score=100.0,  # Will be refined by fuzzy matching later
                        match_method="api_search",
                    )
                )

            return matches

        except (httpx.HTTPError, ValueError) as e:
            # Log error but don't crash - return empty results
            print(f"ScreenScraper search error: {e}")
            return []

    async def get_game_assets(
        self,
        game_id: str,
        platform: Platform,
        region_priority: list[str] | None = None,
        language_priority: list[str] | None = None,
    ) -> dict[str, list[AssetInfo]]:
        """
        Get available assets for a game.

        Args:
            game_id: ScreenScraper game ID
            platform: Platform enum
            region_priority: Region preference list
            language_priority: Language preference list

        Returns:
            Dictionary with asset lists categorized by type
        """
        ss_platform_id = PLATFORM_MAP.get(platform)
        if ss_platform_id is None:
            return {}

        try:
            # Use jeuInfos.php to get detailed game info including media
            data = await self._api_request(
                "jeuInfos.php",
                {
                    "gameid": game_id,
                    "systemeid": ss_platform_id,
                },
            )

            game_data = data.get("response", {}).get("jeu", {})
            medias = game_data.get("medias", [])

            # Organize assets by type
            assets: dict[str, list[AssetInfo]] = {
                "images": [],
                "videos": [],
                "box": [],
                "screenshot": [],
                "logo": [],
            }

            # Handle single media vs array
            if isinstance(medias, dict):
                medias = [medias]

            for media in medias:
                media_type = media.get("type", "")
                region = media.get("region", "").lower()
                url = media.get("url", "")
                fmt = media.get("format", "").lower()

                if not url or not fmt:
                    continue

                # ScreenScraper returns API endpoint URLs that serve the media
                # The format field tells us what type of file it is
                # Accept common image and video formats
                if fmt not in ["png", "jpg", "jpeg", "gif", "mp4", "avi"]:
                    continue

                asset = AssetInfo(
                    asset_type=media_type,
                    url=url,
                    region=region if region else None,
                    format=fmt,
                )

                # Categorize asset
                if "box" in media_type.lower():
                    assets["box"].append(asset)
                    assets["images"].append(asset)
                elif "ss" in media_type.lower() or "screenshot" in media_type.lower():
                    assets["screenshot"].append(asset)
                    assets["images"].append(asset)
                elif "wheel" in media_type.lower() or "logo" in media_type.lower():
                    assets["logo"].append(asset)
                    assets["images"].append(asset)
                elif "video" in media_type.lower():
                    assets["videos"].append(asset)

            # Sort by region priority if provided
            if region_priority:
                for category in assets:
                    assets[category] = self._sort_by_region(
                        assets[category], region_priority
                    )

            return assets

        except (httpx.HTTPError, ValueError) as e:
            print(f"ScreenScraper asset fetch error: {e}")
            return {}

    def _sort_by_region(
        self, assets: list[AssetInfo], region_priority: list[str]
    ) -> list[AssetInfo]:
        """Sort assets by region priority."""

        def region_score(asset: AssetInfo) -> int:
            if not asset.region:
                return 999
            try:
                return region_priority.index(asset.region.lower())
            except ValueError:
                return 999

        return sorted(assets, key=region_score)

    async def get_game_description(
        self,
        game_id: str,
        platform: Platform,
        language_priority: list[str] | None = None,
    ) -> Optional[str]:
        """
        Get game description/synopsis.

        Args:
            game_id: ScreenScraper game ID
            platform: Platform enum
            language_priority: Language preference list (e.g., ["en", "fr", "jp"])

        Returns:
            Description text or None
        """
        ss_platform_id = PLATFORM_MAP.get(platform)
        if ss_platform_id is None:
            return None

        try:
            # Use jeuInfos.php to get detailed game info
            data = await self._api_request(
                "jeuInfos.php",
                {
                    "gameid": game_id,
                    "systemeid": ss_platform_id,
                },
            )

            game_data = data.get("response", {}).get("jeu", {})
            synopses = game_data.get("synopsis", [])

            # Handle single synopsis vs array
            if isinstance(synopses, dict):
                synopses = [synopses]

            if not synopses:
                return None

            # Try to find synopsis matching language priority
            if language_priority:
                for lang in language_priority:
                    for synopsis in synopses:
                        if synopsis.get("langue", "").lower() == lang.lower():
                            text = synopsis.get("text", "")
                            if text:
                                return text.strip()

            # Fallback to first available synopsis
            if synopses:
                text = synopses[0].get("text", "")
                if text:
                    return text.strip()

            return None

        except (httpx.HTTPError, ValueError) as e:
            print(f"ScreenScraper description fetch error: {e}")
            return None

    async def close(self) -> None:
        """Close HTTP client."""
        if self.client:
            await self.client.aclose()
            self.client = None
