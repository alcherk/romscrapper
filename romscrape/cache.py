"""SQLite cache for ROM metadata and game matches."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import GameMatch, ROMMetadata


class MetadataCache:
    """SQLite-based cache for ROM metadata and provider matches."""

    def __init__(self, db_path: str | Path):
        """Initialize cache database."""
        self.db_path = Path(db_path)
        self.conn: Optional[sqlite3.Connection] = None
        self._initialize_db()

    def _initialize_db(self) -> None:
        """Create database tables if they don't exist."""
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS game_matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rom_filename TEXT NOT NULL,
                normalized_name TEXT NOT NULL,
                platform TEXT NOT NULL,
                provider TEXT NOT NULL,
                provider_game_id TEXT NOT NULL,
                game_title TEXT NOT NULL,
                match_score REAL NOT NULL,
                match_method TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(rom_filename, provider)
            )
            """
        )

        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rom_metadata (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rom_filename TEXT NOT NULL UNIQUE,
                rom_stem TEXT NOT NULL,
                normalized_name TEXT NOT NULL,
                platform TEXT NOT NULL,
                provider TEXT NOT NULL,
                provider_game_id TEXT NOT NULL,
                game_title TEXT NOT NULL,
                match_score REAL NOT NULL,
                match_method TEXT NOT NULL,
                assets_json TEXT NOT NULL,
                processed_at TEXT NOT NULL,
                last_updated TEXT NOT NULL
            )
            """
        )

        # Indexes for performance
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_game_matches_rom ON game_matches(rom_filename)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_rom_metadata_filename ON rom_metadata(rom_filename)"
        )

        self.conn.commit()

    def get_game_match(self, rom_filename: str, provider: str) -> Optional[GameMatch]:
        """
        Retrieve cached game match for a ROM.

        Args:
            rom_filename: ROM filename
            provider: Provider name (e.g., 'screenscraper')

        Returns:
            GameMatch if found in cache, None otherwise
        """
        if not self.conn:
            return None

        cursor = self.conn.execute(
            """
            SELECT provider_game_id, game_title, platform, match_score, match_method
            FROM game_matches
            WHERE rom_filename = ? AND provider = ?
            """,
            (rom_filename, provider),
        )

        row = cursor.fetchone()
        if not row:
            return None

        return GameMatch(
            provider_id=row["provider_game_id"],
            title=row["game_title"],
            platform=row["platform"],
            match_score=row["match_score"],
            match_method=row["match_method"],
        )

    def save_game_match(
        self,
        rom_filename: str,
        normalized_name: str,
        platform: str,
        provider: str,
        match: GameMatch,
    ) -> None:
        """
        Save a game match to cache.

        Args:
            rom_filename: ROM filename
            normalized_name: Normalized ROM name
            platform: Platform name
            provider: Provider name
            match: GameMatch object
        """
        if not self.conn:
            return

        now = datetime.now().isoformat()

        self.conn.execute(
            """
            INSERT OR REPLACE INTO game_matches
            (rom_filename, normalized_name, platform, provider, provider_game_id,
             game_title, match_score, match_method, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rom_filename,
                normalized_name,
                platform,
                provider,
                match.provider_id,
                match.title,
                match.match_score,
                match.match_method,
                now,
            ),
        )

        self.conn.commit()

    def get_rom_metadata(self, rom_filename: str) -> Optional[ROMMetadata]:
        """
        Retrieve complete metadata for a ROM.

        Args:
            rom_filename: ROM filename

        Returns:
            ROMMetadata if found, None otherwise
        """
        if not self.conn:
            return None

        cursor = self.conn.execute(
            """
            SELECT *
            FROM rom_metadata
            WHERE rom_filename = ?
            """,
            (rom_filename,),
        )

        row = cursor.fetchone()
        if not row:
            return None

        # Parse JSON assets
        assets_data = json.loads(row["assets_json"])

        return ROMMetadata(
            rom_filename=row["rom_filename"],
            rom_stem=row["rom_stem"],
            normalized_name=row["normalized_name"],
            platform=row["platform"],
            provider=row["provider"],
            provider_game_id=row["provider_game_id"],
            game_title=row["game_title"],
            match_score=row["match_score"],
            match_method=row["match_method"],
            assets=assets_data,
            processed_at=datetime.fromisoformat(row["processed_at"]),
            last_updated=datetime.fromisoformat(row["last_updated"]),
        )

    def get_all_metadata(self) -> list[ROMMetadata]:
        """
        Retrieve all ROM metadata from cache.

        Returns:
            List of ROMMetadata objects
        """
        if not self.conn:
            return []

        cursor = self.conn.execute("SELECT * FROM rom_metadata ORDER BY rom_filename")

        results = []
        for row in cursor.fetchall():
            # Parse JSON assets
            assets_data = json.loads(row["assets_json"])

            results.append(
                ROMMetadata(
                    rom_filename=row["rom_filename"],
                    rom_stem=row["rom_stem"],
                    normalized_name=row["normalized_name"],
                    platform=row["platform"],
                    provider=row["provider"],
                    provider_game_id=row["provider_game_id"],
                    game_title=row["game_title"],
                    match_score=row["match_score"],
                    match_method=row["match_method"],
                    assets=assets_data,
                    processed_at=datetime.fromisoformat(row["processed_at"]),
                    last_updated=datetime.fromisoformat(row["last_updated"]),
                )
            )

        return results

    def save_rom_metadata(self, metadata: ROMMetadata) -> None:
        """
        Save complete ROM metadata.

        Args:
            metadata: ROMMetadata object
        """
        if not self.conn:
            return

        # Serialize assets to JSON
        assets_json = json.dumps([asset.model_dump(mode="json") for asset in metadata.assets])

        self.conn.execute(
            """
            INSERT OR REPLACE INTO rom_metadata
            (rom_filename, rom_stem, normalized_name, platform, provider,
             provider_game_id, game_title, match_score, match_method,
             assets_json, processed_at, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                metadata.rom_filename,
                metadata.rom_stem,
                metadata.normalized_name,
                metadata.platform,
                metadata.provider,
                metadata.provider_game_id,
                metadata.game_title,
                metadata.match_score,
                metadata.match_method,
                assets_json,
                metadata.processed_at.isoformat(),
                metadata.last_updated.isoformat(),
            ),
        )

        self.conn.commit()

    def has_metadata(self, rom_filename: str) -> bool:
        """
        Check if metadata exists for a ROM.

        Args:
            rom_filename: ROM filename

        Returns:
            True if metadata exists
        """
        if not self.conn:
            return False

        cursor = self.conn.execute(
            "SELECT 1 FROM rom_metadata WHERE rom_filename = ?", (rom_filename,)
        )
        return cursor.fetchone() is not None

    def clear_rom_metadata(self, rom_filename: str) -> None:
        """
        Clear all metadata for a specific ROM.

        Args:
            rom_filename: ROM filename
        """
        if not self.conn:
            return

        self.conn.execute("DELETE FROM rom_metadata WHERE rom_filename = ?", (rom_filename,))
        self.conn.execute("DELETE FROM game_matches WHERE rom_filename = ?", (rom_filename,))
        self.conn.commit()

    def close(self) -> None:
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
