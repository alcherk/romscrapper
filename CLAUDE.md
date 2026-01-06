# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**ROMScrape** - A cross-platform CLI tool that enriches ROM libraries with media assets (images and videos) using legal public APIs. Written in Python 3.11+ with async/await for efficient concurrent downloads.

## Development Setup

### Installation

```bash
# Using uv (recommended)
uv venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
uv pip install -e ".[dev]"

# Using pip
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### Configuration

Create `.env` file with ScreenScraper credentials:
```bash
SCREENSCRAPER_DEV_ID=your_dev_id
SCREENSCRAPER_DEV_PASSWORD=your_dev_password
SCREENSCRAPER_SOFT_NAME=romscrape
```

See `.env.example` for all options.

## Common Commands

### Running the Tool

```bash
# Basic usage
romscrape ~/roms

# Dry run (no downloads)
romscrape ~/roms --dry-run

# Custom settings
romscrape ~/roms --max-concurrency 4 --rps 1 --regions "us,eu"
```

### Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=romscrape --cov-report=term-missing

# Run specific test file
pytest tests/test_normalize.py

# Run specific test
pytest tests/test_normalize.py::TestNormalizeROMName::test_region_stripping
```

### Linting & Formatting

```bash
# Check code quality
ruff check romscrape/

# Format code
ruff format romscrape/

# Fix auto-fixable issues
ruff check --fix romscrape/
```

## Architecture

### High-Level Design

ROMScrape follows a **pipeline architecture**:

1. **Scan** → Discover ROM files, detect platform, normalize names
2. **Match** → Find games in provider database (exact → fuzzy)
3. **Fetch** → Get available assets from provider API
4. **Download** → Retrieve assets concurrently with rate limiting
5. **Cache** → Store metadata to enable idempotent runs

### Key Components

#### Provider Abstraction (`providers/`)

- **`base.py`**: Abstract `Provider` class defines interface
- **`screenscraper.py`**: ScreenScraper API implementation
- **Design**: Provider pattern enables swapping APIs (future: TheGamesDB, MobyGames)
- **Key methods**:
  - `search_game()` - Find game by title/platform
  - `get_game_assets()` - Get download URLs for images/videos

#### Name Normalization (`normalize.py`)

ROM filenames contain metadata tags that interfere with matching:
- **Strips**: Region codes `(USA)`, version info `(Rev A)`, status flags `[!]`
- **Handles**: "The" suffix → prefix conversion (`Zelda, The` → `The Zelda`)
- **Returns**: Clean title for fuzzy matching

Example: `"Super Mario Bros (USA) (Rev A) [!].nes"` → `"Super Mario Bros"`

#### Fuzzy Matching (`match.py`)

Uses `rapidfuzz` for tolerant matching:
- **Tier 1**: Exact match (case-insensitive)
- **Tier 2**: Fuzzy match with `token_sort_ratio` (handles word order)
- **Threshold**: 80% default (configurable)
- **Logging**: Shows match method and score in console

#### Caching Strategy (`cache.py`)

SQLite cache stores:
- **Game matches**: `rom_filename → provider_game_id` (avoids re-searching)
- **Metadata**: Full download history with timestamps
- **Idempotency**: `--skip-existing` flag checks cache before processing

#### Concurrency Control (`download.py`)

- **Semaphore**: Limits concurrent HTTP requests
- **Rate limiting**: Enforces requests-per-second with async sleep
- **Retry logic**: Exponential backoff via `tenacity` decorator
- **Progress tracking**: Rich terminal UI with per-file progress bars

### Data Flow

```
ROM File → ROMFile model → normalize_rom_name()
    ↓
find_best_match() → search_game() → GameMatch
    ↓
get_game_assets() → AssetInfo[]
    ↓
download_asset() → DownloadedAsset → ROMMetadata
    ↓
cache.save_rom_metadata() + write JSON
```

### Platform Detection

Auto-detection via `EXTENSION_TO_PLATFORM` map:
- `.nes` → NES, `.smc`/`.sfc` → SNES, etc.
- Ambiguous extensions (`.iso`, `.bin`) → `Platform.UNKNOWN`
- Future: Add `--platform` override for ambiguous cases

### API Compliance

**Critical**: Always respect ScreenScraper ToS:
- Rate limiting enforced (default 2 RPS)
- Proper authentication headers
- Exponential backoff on errors
- No scraping, only official API endpoints

### Error Handling Philosophy

- **Graceful degradation**: Continue batch on individual ROM failures
- **Detailed logging**: Console shows exact/fuzzy match success, errors
- **Summary report**: Final stats show success/fail/skip counts
- **No silent failures**: All errors logged and included in summary

## Development Guidelines

### Adding a New Provider

1. Create `romscrape/providers/yourprovider.py`
2. Inherit from `Provider` base class
3. Implement `search_game()` and `get_game_assets()`
4. Map platform enums to provider's platform IDs
5. Add provider selection to CLI
6. Update README and tests

### Modifying Normalization Rules

When editing `normalize.py`:
- Add new patterns to `STRIP_PATTERNS` list
- Update tests in `tests/test_normalize.py`
- Consider platform-specific rules (currently unused)
- Test with real ROM filenames from various sources

### Testing Philosophy

- **Unit tests**: Normalization and matching logic (pure functions)
- **Integration tests**: Not included (would require API mocking)
- **Coverage target**: 80%+ for core logic
- **Test data**: Use realistic ROM filename patterns

## Common Development Tasks

### Adding Support for New Image Types

1. Add enum to `ImageAssetType` in `models.py`
2. Update asset categorization in `screenscraper.py:get_game_assets()`
3. Add CLI option in `cli.py` if user-selectable
4. Update README documentation

### Debugging API Issues

Enable verbose logging:
```python
# In download.py or providers/screenscraper.py
import logging
logging.basicConfig(level=logging.DEBUG)
```

Check API response:
```python
# In screenscraper.py:_api_request()
print(f"Request URL: {url}?{urlencode(all_params)}")
print(f"Response: {data}")
```

### Performance Tuning

Key parameters:
- `--max-concurrency`: More = faster but higher load
- `--rps`: Lower if hitting rate limits
- Consider: Add connection pooling size limit in httpx.Client

## Notes

- **Python 3.11+ required**: Uses modern type hints (`list[T]` vs `List[T]`)
- **Async throughout**: All I/O operations are async (httpx, file writes)
- **Pydantic v2**: Models use v2 API (`model_dump()` not `dict()`)
- **No ORM**: Raw SQLite for simplicity and performance
- **Cross-platform**: Tested on Windows, macOS, Linux (Path() handles separators)
