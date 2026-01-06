"""Tests for ROM name normalization."""

import pytest

from romscrape.normalize import (
    extract_region_hint,
    normalize_game_title,
    normalize_rom_name,
)


class TestNormalizeROMName:
    """Test ROM filename normalization."""

    def test_basic_normalization(self):
        """Test basic filename without tags."""
        assert normalize_rom_name("Super Mario Bros.nes") == "Super Mario Bros"
        assert normalize_rom_name("Zelda.smc") == "Zelda"

    def test_region_stripping(self):
        """Test removal of region codes."""
        assert normalize_rom_name("Super Mario Bros (USA).nes") == "Super Mario Bros"
        assert normalize_rom_name("Zelda (Europe).sfc") == "Zelda"
        assert normalize_rom_name("Final Fantasy (Japan).nes") == "Final Fantasy"
        assert normalize_rom_name("Pokemon (World).gbc") == "Pokemon"

    def test_short_region_codes(self):
        """Test removal of short region codes."""
        assert normalize_rom_name("Mario (US).nes") == "Mario"
        assert normalize_rom_name("Sonic (EU).md") == "Sonic"
        assert normalize_rom_name("Kirby (JP).gb") == "Kirby"

    def test_version_stripping(self):
        """Test removal of version info."""
        assert normalize_rom_name("Mario (Rev A).nes") == "Mario"
        assert normalize_rom_name("Zelda (Rev 1).snes") == "Zelda"
        assert normalize_rom_name("Sonic [Rev B].md") == "Sonic"
        assert normalize_rom_name("Pokemon (v1.1).gbc") == "Pokemon"

    def test_status_flags(self):
        """Test removal of status flags."""
        assert normalize_rom_name("Mario [!].nes") == "Mario"
        assert normalize_rom_name("Zelda [a].sfc") == "Zelda"
        assert normalize_rom_name("Sonic [b1].md") == "Sonic"
        assert normalize_rom_name("Pokemon [T+Eng].gbc") == "Pokemon"

    def test_complex_filename(self):
        """Test complex filename with multiple tags."""
        filename = "Super Mario Bros (USA) (Rev A) [!].nes"
        assert normalize_rom_name(filename) == "Super Mario Bros"

        filename = "Legend of Zelda, The (USA) (Rev 1) [T+Eng].sfc"
        # Should move "The" to front
        assert normalize_rom_name(filename) == "The Legend of Zelda"

    def test_the_suffix_handling(self):
        """Test moving 'The' from end to beginning."""
        assert normalize_rom_name("Legend of Zelda, The.nes") == "The Legend of Zelda"
        assert normalize_rom_name("Simpsons, The (USA).nes") == "The Simpsons"

    def test_whitespace_cleanup(self):
        """Test cleanup of extra whitespace."""
        assert normalize_rom_name("Super  Mario   Bros.nes") == "Super Mario Bros"
        assert normalize_rom_name("Zelda  (USA)  [!].sfc") == "Zelda"

    def test_no_extension(self):
        """Test normalization without file extension."""
        assert normalize_rom_name("Super Mario Bros (USA)") == "Super Mario Bros"
        assert normalize_rom_name("Zelda [!]") == "Zelda"

    def test_trailing_punctuation(self):
        """Test removal of trailing punctuation after tag removal."""
        assert normalize_rom_name("Mario - (USA).nes") == "Mario"
        assert normalize_rom_name("Sonic_ (Europe).md") == "Sonic"


class TestExtractRegionHint:
    """Test region hint extraction."""

    def test_us_region(self):
        """Test US region detection."""
        assert extract_region_hint("Mario (USA).nes") == "us"
        assert extract_region_hint("Zelda (US).sfc") == "us"

    def test_europe_region(self):
        """Test Europe region detection."""
        assert extract_region_hint("Mario (Europe).nes") == "eu"
        assert extract_region_hint("Sonic (EU).md") == "eu"

    def test_japan_region(self):
        """Test Japan region detection."""
        assert extract_region_hint("Pokemon (Japan).gb") == "jp"
        assert extract_region_hint("Kirby (JP).nes") == "jp"

    def test_other_regions(self):
        """Test other region codes."""
        assert extract_region_hint("Game (UK).nes") == "uk"
        assert extract_region_hint("Game (France).sfc") == "fr"
        assert extract_region_hint("Game (Germany).md") == "de"
        assert extract_region_hint("Game (Spain).nes") == "es"

    def test_no_region(self):
        """Test files without region codes."""
        assert extract_region_hint("Mario.nes") is None
        assert extract_region_hint("Zelda [!].sfc") is None

    def test_case_insensitive(self):
        """Test case-insensitive region detection."""
        assert extract_region_hint("Mario (usa).nes") == "us"
        assert extract_region_hint("Zelda (EUROPE).sfc") == "eu"


class TestNormalizeGameTitle:
    """Test database game title normalization."""

    def test_basic_title(self):
        """Test basic title normalization."""
        assert normalize_game_title("Super Mario Bros") == "Super Mario Bros"
        assert normalize_game_title("The Legend of Zelda") == "The Legend of Zelda"

    def test_subtitle_separator_removal(self):
        """Test removal of subtitle separators."""
        assert normalize_game_title("Zelda: Link's Awakening") == "Zelda Link's Awakening"
        assert normalize_game_title("Pokemon - Red Version") == "Pokemon Red Version"
        assert normalize_game_title("Final Fantasy – VII") == "Final Fantasy VII"

    def test_whitespace_normalization(self):
        """Test whitespace normalization."""
        assert normalize_game_title("Super  Mario   Bros") == "Super Mario Bros"
        assert normalize_game_title("Zelda:  Link's  Awakening") == "Zelda Link's Awakening"
