"""CLI entry point for the Travel Planner."""
import argparse
import logging
import random
import sys
from pathlib import Path

from src.models import Recommendation
from src.parser import load_recommendations, list_available_cities, load_city_name

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

REFERENCES_DIR = Path(__file__).parent.parent / ".github" / "skills" / "city-explorer" / "references"

SECTIONS = ("Food", "Landmarks and activities", "Nightlife")

# Food and nightlife match a whole guide section. Culture and chill match
# category words, because each guide names its categories differently.
VIBE_SECTIONS = {"food": "Food", "nightlife": "Nightlife"}
VIBE_KEYWORDS = {
    "culture": {"culture", "cultural", "history", "historic", "museum", "art",
                "architecture", "iconic"},
    "chill": {"walk", "scenic", "views", "nature", "beach", "leisure",
              "geothermal", "cafe", "beach club", "snorkel"},
}


def positive_int(value: str) -> int:
    """Parse a CLI value that must be a whole number of 1 or more.

    Args:
        value: Raw text from the command line.

    Returns:
        The parsed number.
    """
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' is not a whole number") from None
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def city_slug(city: str) -> str:
    """Turn a city name into its reference file name, e.g. "Mexico City" to "mexico-city".

    Args:
        city: City name as typed by the user.

    Returns:
        Lowercase name with spaces and underscores replaced by hyphens.
    """
    return "-".join(city.strip().lower().replace("_", " ").split())


def category_words(category: str) -> set[str]:
    """Split a category into phrases and single words, e.g. "Historic pub/Bar".

    Args:
        category: Category text from a guide table.

    Returns:
        Lowercase phrases (split on "/") plus each word inside them.
    """
    phrases = {part.strip() for part in category.lower().split("/")}
    return phrases | {word for phrase in phrases for word in phrase.split()}


def matches_vibe(section: str, rec: Recommendation, vibe: str) -> bool:
    """Check whether a recommendation fits a vibe.

    Args:
        section: Guide section the recommendation came from.
        rec: The recommendation.
        vibe: One of food, culture, nightlife or chill.

    Returns:
        True if the recommendation fits the vibe.
    """
    if vibe in VIBE_SECTIONS:
        return section == VIBE_SECTIONS[vibe]
    return bool(category_words(rec.category) & VIBE_KEYWORDS.get(vibe, set()))


def load_picks(city_file: Path, vibe: str | None) -> list[Recommendation]:
    """Load every recommendation in a city guide, filtered by vibe.

    Args:
        city_file: Path to the city markdown reference file.
        vibe: Optional vibe filter.

    Returns:
        Matching recommendations.
    """
    picks: list[Recommendation] = []
    for section in SECTIONS:
        for rec in load_recommendations(city_file, section):
            if not vibe or matches_vibe(section, rec, vibe):
                picks.append(rec)
    return picks


def log_picks(picks: list[Recommendation]) -> None:
    """Print recommendations in a readable list.

    Args:
        picks: Recommendations to show.

    Returns:
        None.
    """
    for rec in picks:
        logger.info(f"  📍 {rec.name}")
        logger.info(f"     {rec.category} · {rec.neighborhood} · {rec.budget}")
        if rec.description:
            logger.info(f"     {rec.description}")
        logger.info("")


def cmd_explore(args: argparse.Namespace) -> None:
    """Show recommendations for a city, optionally filtered by vibe.

    Args:
        args: Parsed CLI arguments with city, vibe, and count.

    Returns:
        None.
    """
    city_file = REFERENCES_DIR / f"{city_slug(args.city)}.md"
    if not city_file.exists():
        available = ", ".join(sorted(list_available_cities(REFERENCES_DIR)))
        logger.error(f"No guide found for '{args.city}'. Available: {available}")
        return

    logger.info(f"\n✈️  Exploring {load_city_name(city_file)}\n")
    picks = load_picks(city_file, args.vibe)
    if not picks:
        logger.info(f"No recommendations found for vibe '{args.vibe}'.")
        return

    log_picks(random.sample(picks, min(args.count, len(picks))))
    logger.info("Happy wandering! ✈️\n")


def cmd_cities(args: argparse.Namespace) -> None:
    """List all available city guides.

    Args:
        args: Parsed CLI arguments (unused).

    Returns:
        None.
    """
    cities = list_available_cities(REFERENCES_DIR)
    if not cities:
        logger.info("No city guides found. Add markdown files to the references directory.")
        return

    logger.info("\n🌍 Available cities:\n")
    for city in sorted(cities):
        logger.info(f"  • {city.replace('-', ' ').title()}")
    logger.info("")


def use_utf8_output() -> None:
    """Make emoji and accents print correctly, including on Windows consoles.

    Returns:
        None.
    """
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    """Build the command line parser.

    Returns:
        The configured argument parser.
    """
    parser = argparse.ArgumentParser(
        description="✈️ Travel Planner: explore cities with curated recommendations"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    explore_parser = subparsers.add_parser("explore", help="Get recommendations for a city")
    explore_parser.add_argument("city", help='City name (e.g., seoul or "mexico city")')
    explore_parser.add_argument("--vibe", choices=["food", "culture", "nightlife", "chill"],
                                help="Filter by vibe")
    explore_parser.add_argument("--count", type=positive_int, default=5, help="Number of picks")
    explore_parser.set_defaults(func=cmd_explore)

    cities_parser = subparsers.add_parser("cities", help="List available city guides")
    cities_parser.set_defaults(func=cmd_cities)
    return parser


def main() -> None:
    """Main CLI entry point.

    Returns:
        None.
    """
    use_utf8_output()
    parser = build_parser()
    args = parser.parse_args()
    if hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
