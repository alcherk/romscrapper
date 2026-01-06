"""Abstract base class for ROM database providers."""

from abc import ABC, abstractmethod
from typing import Optional

from ..models import AssetInfo, GameMatch, Platform


class Provider(ABC):
    """Abstract base class for ROM metadata providers."""

    def __init__(self, name: str):
        """Initialize provider with name."""
        self.name = name

    @abstractmethod
    async def search_game(
        self,
        title: str,
        platform: Platform,
        region_priority: list[str] | None = None,
    ) -> list[GameMatch]:
        """
        Search for a game by title and platform.

        Args:
            title: Normalized game title
            platform: Platform/system
            region_priority: Optional region preference list

        Returns:
            List of GameMatch objects, ordered by relevance
        """
        pass

    @abstractmethod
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
            game_id: Provider-specific game ID
            platform: Platform/system
            region_priority: Optional region preference list
            language_priority: Optional language preference list

        Returns:
            Dictionary mapping asset type to list of AssetInfo objects
            Keys: 'images', 'videos', 'box', 'screenshot', 'logo', etc.
        """
        pass

    @abstractmethod
    async def close(self) -> None:
        """Close any open connections/sessions."""
        pass

    async def __aenter__(self):
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
