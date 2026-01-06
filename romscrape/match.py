"""Game matching logic with fuzzy matching support."""

from typing import Optional

from rapidfuzz import fuzz
from rich.console import Console

from .models import GameMatch, Platform
from .normalize import normalize_game_title
from .providers.base import Provider

console = Console()

# Minimum fuzzy match score to consider a match (0-100)
DEFAULT_FUZZY_THRESHOLD = 80.0


async def find_best_match(
    provider: Provider,
    normalized_title: str,
    platform: Platform,
    region_priority: list[str] | None = None,
    fuzzy_threshold: float = DEFAULT_FUZZY_THRESHOLD,
) -> Optional[GameMatch]:
    """
    Find the best matching game for a ROM.

    Uses exact matching first, then falls back to fuzzy matching.

    Args:
        provider: Provider instance to search with
        normalized_title: Normalized ROM title
        platform: Platform enum
        region_priority: Optional region preference list
        fuzzy_threshold: Minimum fuzzy match score (0-100)

    Returns:
        Best GameMatch or None if no good match found
    """
    # Search provider
    candidates = await provider.search_game(normalized_title, platform, region_priority)

    if not candidates:
        return None

    # Try exact match first (case-insensitive)
    normalized_lower = normalized_title.lower()
    for candidate in candidates:
        candidate_normalized = normalize_game_title(candidate.title).lower()
        if candidate_normalized == normalized_lower:
            candidate.match_score = 100.0
            candidate.match_method = "exact"
            console.print(
                f"  [green]✓[/green] Exact match: [bold]{candidate.title}[/bold]"
            )
            return candidate

    # Fall back to fuzzy matching
    best_match: Optional[GameMatch] = None
    best_score = 0.0

    for candidate in candidates:
        candidate_normalized = normalize_game_title(candidate.title)

        # Use token_sort_ratio for better matching with word order differences
        score = fuzz.token_sort_ratio(normalized_title, candidate_normalized)

        if score > best_score:
            best_score = score
            best_match = candidate
            best_match.match_score = score
            best_match.match_method = "fuzzy"

    # Only return if above threshold
    if best_match and best_score >= fuzzy_threshold:
        console.print(
            f"  [yellow]~[/yellow] Fuzzy match ({best_score:.1f}%): "
            f"[bold]{best_match.title}[/bold]"
        )
        return best_match

    # No good match found
    if best_match:
        console.print(
            f"  [red]✗[/red] Best match too low ({best_score:.1f}% < {fuzzy_threshold}%): "
            f"{best_match.title}"
        )

    return None


def calculate_match_score(title1: str, title2: str) -> float:
    """
    Calculate fuzzy match score between two titles.

    Args:
        title1: First title
        title2: Second title

    Returns:
        Match score (0-100)
    """
    # Normalize both titles
    norm1 = normalize_game_title(title1)
    norm2 = normalize_game_title(title2)

    # Use token_sort_ratio for word order independence
    return fuzz.token_sort_ratio(norm1, norm2)
