"""Pytest configuration and shared fixtures."""

import pytest


@pytest.fixture
def sample_rom_names():
    """Sample ROM filenames for testing."""
    return [
        "Super Mario Bros (USA).nes",
        "Legend of Zelda, The (USA) (Rev 1) [!].nes",
        "Sonic the Hedgehog (Europe).md",
        "Pokemon Red (USA, Europe).gb",
        "Final Fantasy VII (Japan) (Disc 1).iso",
        "Metroid (USA) (Rev A) [!].nes",
    ]


@pytest.fixture
def expected_normalized_names():
    """Expected normalized names for sample ROMs."""
    return {
        "Super Mario Bros (USA).nes": "Super Mario Bros",
        "Legend of Zelda, The (USA) (Rev 1) [!].nes": "The Legend of Zelda",
        "Sonic the Hedgehog (Europe).md": "Sonic the Hedgehog",
        "Pokemon Red (USA, Europe).gb": "Pokemon Red",
        "Final Fantasy VII (Japan) (Disc 1).iso": "Final Fantasy VII",
        "Metroid (USA) (Rev A) [!].nes": "Metroid",
    }
