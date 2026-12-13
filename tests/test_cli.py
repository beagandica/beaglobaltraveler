"""Tests for the travel planner command line tools."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.main import REFERENCES_DIR, SECTIONS, build_parser, city_slug, load_picks
from src.parser import load_recommendations

ROOT = Path(__file__).resolve().parents[1]
RECOMMEND = ROOT / ".github" / "skills" / "city-explorer" / "scripts" / "recommend.py"


def _section_names(city_file: Path, section: str) -> set[str]:
    return {rec.name for rec in load_recommendations(city_file, section)}


@pytest.mark.parametrize("city_file", sorted(REFERENCES_DIR.glob("*.md")), ids=lambda p: p.stem)
def test_food_and_nightlife_vibes_cover_every_guide(city_file: Path) -> None:
    """Food and nightlife return the whole matching section in every guide.

    Args:
        city_file: One city reference file.
    Returns:
        None.
    """
    for vibe, section in (("food", "Food"), ("nightlife", "Nightlife")):
        picks = {rec.name for rec in load_picks(city_file, vibe)}
        assert picks == _section_names(city_file, section)


def test_culture_and_chill_match_category_words() -> None:
    """Combined categories such as History/Views match both vibes.

    Returns:
        None.
    """
    city_file = REFERENCES_DIR / "mexico-city.md"
    culture = {rec.name for rec in load_picks(city_file, "culture")}
    chill = {rec.name for rec in load_picks(city_file, "chill")}
    castle = "Chapultepec Castle (Castillo de Chapultepec)"
    assert castle in culture and castle in chill
    assert "Palacio de Bellas Artes" in culture


@pytest.mark.parametrize(("city", "name"), [
    ("fiji", "Resort Entertainment"),
    ("london", "Ye Olde Cheshire Cheese"),
])
def test_culture_matches_words_inside_categories(city: str, name: str) -> None:
    """Categories like "Cultural shows" or "Historic pub" match culture.

    Args:
        city: Guide file name.
        name: Recommendation that should match.
    Returns:
        None.
    """
    picks = {rec.name for rec in load_picks(REFERENCES_DIR / f"{city}.md", "culture")}
    assert name in picks


@pytest.mark.parametrize("typed", ["Mexico City", "  mexico   city ", "MEXICO_CITY"])
def test_city_names_with_spaces_find_the_guide(typed: str) -> None:
    """City names typed with spaces or underscores map to the guide file.

    Args:
        typed: City name as a user might type it.
    Returns:
        None.
    """
    assert (REFERENCES_DIR / f"{city_slug(typed)}.md").exists()


@pytest.mark.parametrize("count", ["0", "-1", "two"])
def test_count_must_be_positive(count: str) -> None:
    """Invalid counts give an argparse error instead of a crash.

    Args:
        count: Invalid value for --count.
    Returns:
        None.
    """
    with pytest.raises(SystemExit) as error:
        build_parser().parse_args(["explore", "seoul", "--count", count])
    assert error.value.code == 2


def test_skill_script_reads_landmark_descriptions() -> None:
    """Landmark tables have an extra Time needed column; descriptions still match the guide.

    Returns:
        None.
    """
    spec = importlib.util.spec_from_file_location("recommend", RECOMMEND)
    recommend = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recommend)
    city_file = REFERENCES_DIR / "mexico-city.md"
    picks = {rec["name"]: rec for rec in recommend.load_recommendations(city_file)}
    for section in SECTIONS:
        for rec in load_recommendations(city_file, section):
            assert picks[rec.name]["description"] == rec.description


@pytest.mark.parametrize("command", [
    [sys.executable, "-m", "src.main", "explore", "seoul", "--count", "1"],
    [sys.executable, str(RECOMMEND), "--city", "mexico city", "--vibe", "culture"],
])
def test_emoji_print_on_non_utf8_consoles(command: list[str]) -> None:
    """Both tools print real emoji even when the console is not UTF-8.

    Args:
        command: The command to run.
    Returns:
        None.
    """
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, check=True)
    output = (result.stdout + result.stderr).decode("utf-8")
    assert "📍" in output and "\\U0001f4cd" not in output
