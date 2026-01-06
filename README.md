# ROMScrape

A cross-platform CLI tool that enriches your local ROM library with media assets (images and videos) using legal public APIs.

## Features

- 🎮 **Multi-platform ROM support**: NES, SNES, N64, GameBoy, Genesis, PlayStation, and more
- 🖼️ **Rich media assets**: Download box art, screenshots, logos, and gameplay videos
- 🔍 **Intelligent matching**: Exact match first, fuzzy fallback with configurable threshold
- ⚡ **Fast & efficient**: Concurrent downloads with rate limiting and retry logic
- 💾 **Smart caching**: SQLite-based cache to avoid re-matching games
- 🎯 **Region/language preferences**: Prioritize assets by region and language
- 📊 **Progress tracking**: Rich terminal UI with progress bars and summaries
- 🔒 **Legal & compliant**: Uses official APIs, respects ToS and rate limits

## Installation

### Using uv (recommended)

```bash
# Clone the repository
git clone <repo-url>
cd retro_scrapper

# Create virtual environment and install
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
uv pip install -e ".[dev]"
```

### Using pip

```bash
# Clone the repository
git clone <repo-url>
cd retro_scrapper

# Create virtual environment and install
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Configuration

### ScreenScraper API Credentials

ROMScrape uses [ScreenScraper](https://www.screenscraper.fr/) as its primary provider. You need to register for API access:

1. **Register for ScreenScraper account**: Visit https://www.screenscraper.fr/
2. **Get developer credentials**: Request developer access to obtain:
   - Developer ID (`devid`)
   - Developer Password (`devpassword`)
   - Software Name (`softname` - use "romscrape" or your custom name)

### Environment Variables

Create a `.env` file in the project root (or set environment variables):

```bash
# Required
SCREENSCRAPER_DEV_ID=your_dev_id
SCREENSCRAPER_DEV_PASSWORD=your_dev_password
SCREENSCRAPER_SOFT_NAME=romscrape

# Optional: User account for higher rate limits
# SCREENSCRAPER_USERNAME=your_username
# SCREENSCRAPER_PASSWORD=your_password

# Optional: Configuration
ROMSCRAPE_RPS=2                    # Requests per second
ROMSCRAPE_MAX_CONCURRENCY=8        # Max concurrent downloads
ROMSCRAPE_REGIONS=us,eu,jp         # Region priority
ROMSCRAPE_LANGUAGES=en,fr,jp       # Language priority
```

See `.env.example` for a template.

## Usage

### Basic Usage

Scan a ROM directory and download all assets:

```bash
romscrape ~/roms
```

### Common Options

```bash
# Download only images (no videos)
romscrape ~/roms --no-videos

# Download only videos (no images)
romscrape ~/roms --no-images

# Overwrite existing files
romscrape ~/roms --overwrite

# Don't skip already processed ROMs
romscrape ~/roms --no-skip-existing

# Dry run (scan and match only, no downloads)
romscrape ~/roms --dry-run

# Adjust concurrency and rate limiting
romscrape ~/roms --max-concurrency 4 --rps 1

# Set region/language preferences
romscrape ~/roms --regions "eu,us" --languages "en"

# Non-recursive scan (current directory only)
romscrape ~/roms --no-recursive
```

### Full Options

```bash
romscrape --help
```

**Options:**
- `--provider`: Provider to use (default: `screenscraper`)
- `--images/--no-images`: Download image assets (default: enabled)
- `--videos/--no-videos`: Download video assets (default: enabled)
- `--skip-existing/--no-skip-existing`: Skip cached ROMs (default: enabled)
- `--overwrite`: Overwrite existing asset files (default: disabled)
- `--dry-run`: Scan and match only, don't download
- `--max-concurrency, -c`: Max concurrent downloads (default: 8)
- `--rps`: Requests per second limit (default: 2.0)
- `--regions`: Region priority list (e.g., `us,eu,jp`)
- `--languages`: Language priority list (e.g., `en,fr,jp`)
- `--recursive/--no-recursive`: Scan subdirectories (default: enabled)
- `--version`: Show version

## Output Structure

ROMScrape organizes downloaded assets as follows:

```
~/roms/
├── Super Mario Bros (USA).nes
├── The Legend of Zelda (USA).nes
├── images/
│   ├── Super Mario Bros (USA)_box.png
│   ├── Super Mario Bros (USA)_screenshot.png
│   ├── Super Mario Bros (USA)_logo.png
│   ├── Super Mario Bros (USA).json          # Metadata
│   ├── The Legend of Zelda (USA)_box.png
│   └── The Legend of Zelda (USA).json
└── videos/
    ├── Super Mario Bros (USA).mp4
    └── The Legend of Zelda (USA).mp4
```

Each ROM gets a companion `.json` file in the `images/` directory containing:
- Provider ID and game title
- Match score and method (exact/fuzzy)
- Downloaded assets with URLs and timestamps
- Processing metadata

## ROM Name Normalization

ROMScrape automatically strips common ROM naming conventions for better matching:

- **Region codes**: `(USA)`, `(Europe)`, `(Japan)`, etc.
- **Version info**: `(Rev A)`, `(v1.1)`, etc.
- **Status flags**: `[!]`, `[a]`, `[b]`, etc.
- **Special editions**: `(Beta)`, `(Proto)`, `(Demo)`, etc.

Example:
```
"Super Mario Bros (USA) (Rev A) [!].nes"
  → Normalized to: "Super Mario Bros"
```

## Supported Platforms

ROMScrape auto-detects platforms from file extensions:

| Platform | Extensions |
|----------|-----------|
| NES | `.nes` |
| SNES | `.smc`, `.sfc` |
| N64 | `.n64`, `.z64`, `.v64` |
| GameCube | `.gcm`, `.rvz` |
| Wii | `.wbfs`, `.wad` |
| Game Boy | `.gb` |
| Game Boy Color | `.gbc` |
| Game Boy Advance | `.gba` |
| Nintendo DS | `.nds` |
| Genesis/Mega Drive | `.md`, `.gen`, `.smd`, `.bin` |
| Sega Master System | `.sms` |
| Sega Game Gear | `.gg` |
| PlayStation | `.iso`, `.bin`, `.cue` |
| PlayStation 2 | `.iso` |
| PSP | `.cso`, `.pbp` |
| And more... | `.chd` (multi-platform) |

## Caching & Idempotency

ROMScrape maintains a SQLite cache (`.romscrape_cache.db`) that stores:
- Game matches (ROM → provider game ID)
- Downloaded metadata

This ensures:
- **Idempotent runs**: Re-running the tool skips already processed ROMs
- **Fast re-processing**: No need to re-match games if metadata exists
- **Partial failure recovery**: Can resume after errors

To force re-processing:
```bash
# Re-download for specific ROMs (delete from cache first)
rm .romscrape_cache.db

# Or use --overwrite to replace files while keeping cache
romscrape ~/roms --overwrite --no-skip-existing
```

## Rate Limiting & Retry Logic

ROMScrape respects API provider limits:

- **Rate limiting**: Configurable requests-per-second (default: 2 RPS)
- **Exponential backoff**: Automatic retry on transient errors
- **Concurrent downloads**: Semaphore-based concurrency control
- **Graceful degradation**: Continues on individual ROM failures

## Error Handling

ROMScrape handles errors gracefully:

- ✅ **Continue on failure**: One failed ROM doesn't stop the batch
- ✅ **Detailed logging**: Clear error messages for each failure
- ✅ **Summary report**: Final summary shows successes/failures/skipped
- ✅ **Retry logic**: Automatic retry for network errors

## Respecting Provider Terms of Service

**IMPORTANT:** ROMScrape is designed to respect provider APIs and their Terms of Service:

- ✅ Uses **official public APIs** only (no scraping)
- ✅ Implements **rate limiting** to avoid overloading servers
- ✅ Includes **retry with exponential backoff** to handle server issues gracefully
- ✅ Sends **proper User-Agent** headers
- ✅ Requires **valid API credentials**

### ScreenScraper Compliance

When using ScreenScraper:
- Register for an account and developer access
- Use your own credentials (don't share)
- Respect the rate limits (default 2 RPS is conservative)
- Consider becoming a supporter for higher limits
- Don't abuse the service or bypass restrictions

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=romscrape

# Run specific test file
pytest tests/test_normalize.py
```

### Code Quality

```bash
# Linting with ruff
ruff check romscrape/

# Formatting
ruff format romscrape/
```

### Project Structure

```
romscrape/
├── __init__.py          # Package initialization
├── cli.py               # CLI interface (Typer)
├── config.py            # Configuration (Pydantic Settings)
├── models.py            # Data models
├── normalize.py         # ROM name normalization
├── scan.py              # ROM directory scanning
├── cache.py             # SQLite cache
├── match.py             # Game matching logic
├── download.py          # Asset downloading
└── providers/
    ├── __init__.py
    ├── base.py          # Abstract provider
    └── screenscraper.py # ScreenScraper implementation
```

## Troubleshooting

### "ScreenScraper credentials not configured"

Make sure you've set up your `.env` file with valid credentials:
```bash
SCREENSCRAPER_DEV_ID=your_dev_id
SCREENSCRAPER_DEV_PASSWORD=your_dev_password
SCREENSCRAPER_SOFT_NAME=romscrape
```

### "No matching game found"

This can happen if:
- The ROM filename is too obscure after normalization
- The game isn't in the provider's database
- The platform detection is incorrect

Try:
- Using a ROM with a clearer name
- Checking if the game exists on ScreenScraper's website
- Verifying the file extension is correct

### Rate limit errors

If you hit rate limits:
- Reduce `--rps` (e.g., `--rps 1`)
- Reduce `--max-concurrency` (e.g., `--max-concurrency 4`)
- Add user credentials to your `.env` (see Configuration)
- Consider becoming a ScreenScraper supporter

### SSL/Certificate errors

On some systems, you may encounter SSL errors. Try:
```bash
pip install --upgrade certifi
```

## Future Enhancements

Potential additions:
- [ ] Additional providers (TheGamesDB, MobyGames, etc.)
- [ ] Platform override option (for ambiguous extensions like `.iso`)
- [ ] More image types (cartridge scans, manuals, etc.)
- [ ] GUI/web interface
- [ ] Integration with ROM managers (EmulationStation, RetroArch, etc.)

## License

MIT License - see LICENSE file for details.

## Acknowledgments

- [ScreenScraper.fr](https://www.screenscraper.fr/) - For providing the awesome game database API
- All contributors to the retro gaming preservation community

## Support

For issues, questions, or contributions:
- Open an issue on GitHub
- Check existing issues for solutions
- Contribute via pull requests

---

**Disclaimer**: This tool is for personal use with legally obtained ROM files. Respect copyright laws in your jurisdiction.
