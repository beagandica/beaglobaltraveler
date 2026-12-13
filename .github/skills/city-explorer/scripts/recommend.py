"""Pick a random travel recommendation from a city reference file."""
import sys
import random
import argparse
from pathlib import Path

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


def table_cells(line: str) -> list[str] | None:
    """Split a markdown table row into cells, keeping empty cells in place.

    Args:
        line: A line from the city reference file.

    Returns:
        The cell values, or None for non-table and separator lines.
    """
    stripped = line.strip()
    if not stripped.startswith("|") or stripped.replace("|", "").strip(" -:") == "":
        return None
    return [cell.strip() for cell in stripped.strip("|").split("|")]


def parse_row(cells: list[str], headers: list[str], section: str) -> dict:
    """Turn one table row into a recommendation dict, using the table's header row.

    Args:
        cells: Cell values of the row.
        headers: Column names from the table's header row.
        section: The guide section the row belongs to.

    Returns:
        A recommendation dict.
    """
    row = dict(zip(headers, cells))
    return {
        "section": section,
        "name": row.get("Name", ""),
        "category": row.get("Category", ""),
        "neighborhood": row.get("Neighborhood", ""),
        "budget": row.get("Budget", ""),
        "description": row.get("Description", ""),
    }


def category_words(category: str) -> set[str]:
    """Split a category into phrases and single words, e.g. "Historic pub/Bar".

    Args:
        category: Category text from a guide table.

    Returns:
        Lowercase phrases (split on "/") plus each word inside them.
    """
    phrases = {part.strip() for part in category.lower().split("/")}
    return phrases | {word for phrase in phrases for word in phrase.split()}


def matches_vibe(rec: dict, vibe: str) -> bool:
    """Check whether a recommendation fits a vibe.

    Args:
        rec: Recommendation dict with section and category.
        vibe: One of food, culture, nightlife or chill.

    Returns:
        True if the recommendation fits the vibe.
    """
    if vibe in VIBE_SECTIONS:
        return rec["section"] == VIBE_SECTIONS[vibe]
    return bool(category_words(rec["category"]) & VIBE_KEYWORDS.get(vibe, set()))


def load_recommendations(city_file: Path, vibe: str | None = None) -> list[dict]:
    """Load recommendations from a city markdown file.

    Args:
        city_file: Path to the city reference markdown file.
        vibe: Optional filter: food, culture, nightlife, or chill.

    Returns:
        List of recommendation dicts with section, name, category,
        neighborhood, budget, and description.
    """
    if not city_file.exists():
        print(f"Error: City file not found: {city_file}")
        sys.exit(1)

    recommendations: list[dict] = []
    section, headers = "", []
    for line in city_file.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section, headers = line[3:].strip(), []
            continue
        cells = table_cells(line) if section in SECTIONS else None
        if not cells:
            continue
        if not headers:
            headers = cells
            continue
        rec = parse_row(cells, headers, section)
        if rec["name"] and (not vibe or matches_vibe(rec, vibe.lower())):
            recommendations.append(rec)
    return recommendations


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


def print_picks(picks: list[dict]) -> None:
    """Print recommendations in a readable list.

    Args:
        picks: Recommendations to show.

    Returns:
        None.
    """
    for pick in picks:
        print()
        print(f"  📍 {pick['name']}")
        print(f"     Category: {pick['category']}")
        print(f"     Neighborhood: {pick['neighborhood']}")
        print(f"     Budget: {pick['budget']}")
        if pick["description"]:
            print(f"     {pick['description']}")
    print()


def main() -> None:
    """CLI entry point for random recommendation picker.

    Returns:
        None.
    """
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Pick a random travel recommendation")
    parser.add_argument("--city", required=True, help='City name (e.g., seoul or "mexico city")')
    parser.add_argument("--vibe", choices=["food", "culture", "nightlife", "chill"],
                        help="Filter by vibe category")
    parser.add_argument("--count", type=positive_int, default=1, help="Number of recommendations")
    args = parser.parse_args()

    slug = "-".join(args.city.strip().lower().replace("_", " ").split())
    city_file = Path(__file__).parent.parent / "references" / f"{slug}.md"
    recommendations = load_recommendations(city_file, args.vibe)

    if not recommendations:
        print(f"No recommendations found for {args.city}"
              + (f" with vibe '{args.vibe}'" if args.vibe else ""))
        sys.exit(1)

    print_picks(random.sample(recommendations, min(args.count, len(recommendations))))


if __name__ == "__main__":
    main()
