"""Regressions for city guide links on the homepage map, region lists and cards."""

from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, expect

DOCS = Path(__file__).resolve().parents[1] / "docs"
PLANNED = ["Marrakech", "Kyoto", "Cape Town"]
EXPECTED_GUIDES = {
    "Australia": ["sydney-guide.html"],
    "Czech Republic": ["prague-guide.html"],
    "England": ["london-guide.html"],
    "Fiji": ["fiji-guide.html"],
    "France": ["paris-guide.html"],
    "French Polynesia": ["bora-bora-guide.html"],
    "Iceland": ["reykjavik-guide.html"],
    "Indonesia": ["bali-guide.html"],
    "Italy": ["rome-guide.html"],
    "Japan": ["tokyo-guide.html"],
    "Mauritius": ["mauritius-guide.html"],
    "Mexico": ["mexico-city-guide.html"],
    "Netherlands": ["amsterdam-guide.html"],
    "Portugal": ["lisbon-guide.html"],
    "Seychelles": ["seychelles-guide.html"],
    "Singapore": ["singapore-guide.html"],
    "South Korea": ["bucheon-guide.html", "seoul-guide.html"],
    "Spain": ["barcelona-guide.html"],
    "Thailand": ["bangkok-guide.html"],
    "Turkey": ["istanbul-guide.html"],
    "United Arab Emirates": ["dubai-guide.html"],
    "United States": ["new-york-guide.html"],
}


def _list_links(page: Page) -> dict[str, list[str]]:
    """Read the guide links shown in every region list.

    Args:
        page: A page showing the homepage.
    Returns:
        Guide file names keyed by place name, for places that have links.
    """
    return page.evaluate("""() => {
        const found = {};
        document.querySelectorAll('.region-places li').forEach(item => {
            const links = [...item.querySelectorAll('a')].map(a => a.getAttribute('href'));
            if (links.length) found[item.querySelector('.place-name').textContent] = links;
        });
        return found;
    }""")


def _region_item(page: Page, region: str, place: str) -> Locator:
    """Open a region card and find one place in its list.

    Args:
        page: A page showing the homepage.
        region: The visible region name.
        place: The exact place name.
    Returns:
        The list item for the place.
    """
    card = page.locator(".region-card").filter(has=page.get_by_text(region, exact=True))
    card.locator("summary").click()
    return card.locator("li").filter(has=page.get_by_text(place, exact=True))


def test_mapping_uses_existing_places_and_files(page: Page, website_url: str) -> None:
    """Check each published guide maps to a real map place and a real file.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    page.goto(website_url)
    places = page.evaluate("travelRegions.flatMap(r => getRegionPlaces(r).map(p => p[0]))")
    guides = page.evaluate("cityGuides")
    published = [guide for guide in guides if guide["live"] == 2]
    assert len(published) == 23
    for guide in published:
        assert guide["place"] in places, f"{guide['n']} maps to an unknown place"
        assert (DOCS / guide["u"]).is_file(), f"Missing file for {guide['n']}"
    for guide in guides:
        if guide["live"] != 2:
            assert guide["u"] is None and "place" not in guide


def test_region_lists_link_only_published_guides(page: Page, website_url: str) -> None:
    """Check every region list link, including name mappings and missing guides.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    page.goto(website_url)
    links = _list_links(page)
    assert links == EXPECTED_GUIDES
    hrefs = sum(links.values(), [])
    assert len(hrefs) == len(set(hrefs)) == 23
    assert all((DOCS / href).is_file() for href in hrefs)
    for place in ("Scotland", "Morocco", "South Africa", "Canada", "Holy See (Vatican City)"):
        assert place not in links, f"{place} should have no guide link"


def test_country_without_guide_stays_plain(page: Page, website_url: str) -> None:
    """Check England and Scotland are separate and Scotland gets no UK guide.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    page.goto(website_url)
    england = _region_item(page, "Europe", "England")
    scotland = page.locator(".region-places li").filter(
        has=page.get_by_text("Scotland", exact=True)
    )
    expect(england.get_by_role("link")).to_have_text(["London guide"])
    expect(scotland).to_have_text("Scotland")
    expect(scotland.locator("a, button")).to_have_count(0)


def test_multiple_guides_and_keyboard_route(page: Page, website_url: str) -> None:
    """Check both South Korea guides are listed and open by keyboard.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    page.goto(website_url)
    korea = _region_item(page, "Asia", "South Korea")
    links = korea.get_by_role("link")
    expect(links).to_have_text(["Bucheon guide", "Seoul guide"])
    links.last.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(f"{website_url}seoul-guide.html")


def test_map_pin_popup_lists_guides(page: Page, website_url: str) -> None:
    """Check a guide pin popup shows all guides and opens the chosen one.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    page.goto(website_url)
    page.locator('#map path[data-place="South Korea"]').click()
    popup = page.locator(".leaflet-popup")
    expect(popup).to_contain_text("South Korea")
    expect(popup.get_by_role("link", name="Bucheon guide")).to_have_attribute(
        "href", "bucheon-guide.html"
    )
    popup.get_by_role("link", name="Seoul guide").click()
    expect(page).to_have_url(f"{website_url}seoul-guide.html")


@pytest.mark.parametrize("place", ["Scotland", "Morocco", "Canada"])
def test_map_pin_without_guide_has_no_popup(page: Page, website_url: str, place: str) -> None:
    """Check pins without a published guide open no popup or link.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
        place: A visited place with no published guide.
    Returns:
        None.
    """
    page.goto(website_url)
    page.locator(f'#map path[data-place="{place}"]').dispatch_event("click")
    expect(page.locator(".leaflet-tooltip")).to_contain_text(place)
    expect(page.locator(".leaflet-tooltip")).not_to_contain_text("guide")
    expect(page.locator(".leaflet-popup")).to_have_count(0)


def test_planned_guides_have_no_link(page: Page, website_url: str) -> None:
    """Check Marrakech, Kyoto and Cape Town show as planned with no date or link.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    page.goto(website_url)
    planned = page.locator(".city-card.planned")
    expect(planned.locator(".city-name")).to_have_text(PLANNED)
    for card in planned.all():
        expect(card.locator(".badge")).to_have_text("PLANNED")
        expect(card).to_contain_text("Guide planned. No date yet.")
        expect(card.locator("a")).to_have_count(0)
    expect(page.locator(".city-grid a.city-card")).to_have_count(23)
    expect(page.get_by_text("COMING SOON")).to_have_count(0)
    page.locator("#search").fill("Kyoto")
    expect(page.locator(".city-card")).to_have_count(1)
    expect(page.locator(".city-card.planned")).to_contain_text("Kyoto")
