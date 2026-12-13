"""Regression coverage for "Get directions" links in the city guides."""

import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from playwright.sync_api import Page, expect

DOCS = Path(__file__).resolve().parents[1] / "docs"
GUIDES = sorted(path.name for path in DOCS.glob("*-guide.html"))
CARDS = "#food-cards .card, #landmark-cards .card"
ALL = re.compile(r"^\s*All\s*$")
PIN = {"lat": 41.0165, "lng": 28.9701}

# Recommendations that must not offer directions, and why:
# many places (Multiple/Various), a route, a moving tour or cruise, a day trip,
# or a pin the guide marks with directions: false (for example, the description
# names several venues, operators or departure points).
EXPECTED_SKIPPED: dict[str, set[str]] = {
    "amsterdam-guide.html": {"Canal Cruise"},
    "bali-guide.html": {"Nusa Penida Day Trip", "Bali Swing"},
    "bangkok-guide.html": {
        "After You Dessert Cafe", "Chao Phraya River Boat Tour", "Floating Markets",
    },
    "bora-bora-guide.html": {
        "Overwater Bungalow Breakfast", "Lagoon Snorkeling Tour", "Jet Ski Lagoon Tour",
        "Moorea Day Trip", "Sunset Cruise", "Scuba Diving", "Shark and Ray Snorkel",
    },
    "dubai-guide.html": {"Logma", "Operation Falafel", "Desert Safari", "Abu Dhabi Day Trip"},
    "fiji-guide.html": {
        "Lovo Feast (Traditional)", "Mamanuca Island Hopping", "Kava Ceremony", "Village Visit",
    },
    "istanbul-guide.html": {"Bosphorus Cruise", "Asian Side Ferry Crossing"},
    "lisbon-guide.html": {"Tram 28", "Alfama Walking Tour", "Sintra Day Trip"},
    "mauritius-guide.html": {
        "Dholl Puri Street Vendors", "Gateaux Piments Vendors", "Catamaran Cruise",
    },
    "mexico-city-guide.html": {"El Hidalguense"},
    "new-york-guide.html": {"Xi'an Famous Foods"},
    "paris-guide.html": {"Seine River Cruise"},
    "reykjavik-guide.html": {"Golden Circle", "Northern Lights", "Whale Watching"},
    "seoul-guide.html": {"Isaac Toast", "DMZ / JSA Day Trip 판문점"},
    "seychelles-guide.html": {
        "La Digue Bike Tour", "Giant Tortoise Sanctuary", "Sainte Anne Marine National Park",
    },
    "sydney-guide.html": {"Bondi to Coogee Coastal Walk", "Blue Mountains Day Trip"},
}

# Different linkable recommendations that share one exact pin, so the pin is ambiguous.
# Items excluded above (like Dubai's Logma) do not knock out the place they share with.
SHARED_PIN: dict[str, set[str]] = {
    "bora-bora-guide.html": {"Roulotte Matira", "Matira Beach"},
    "bucheon-guide.html": {
        "Sangdong Lake Park Cafes", "Sangdong Lake Park (상동호수공원)",
        "Cafe Manha (카페 만하)", "Korea Manhwa Museum (한국만화박물관)",
    },
    "istanbul-guide.html": {"Pandeli", "Spice Bazaar (Misir Carsisi)"},
    "lisbon-guide.html": {"Landeau Chocolate", "LX Factory"},
    "mauritius-guide.html": {
        "La Bonne Chute", "Seven Coloured Earths",
        "Rhumerie de Chamarel Restaurant", "Rhumerie de Chamarel",
        "Le Morne Brabant", "Underwater Waterfall (Aerial View)",
    },
    "mexico-city-guide.html": {"Tacos El Califa de Leon", "Zocalo (Plaza de la Constitucion)"},
    "seychelles-guide.html": {
        "Marie Antoinette Restaurant", "Victoria Market",
        "La Plage", "Beau Vallon Night Market", "Sunset at Beau Vallon",
    },
    "singapore-guide.html": {"Zam Zam", "Sultan Mosque"},
    "tokyo-guide.html": {"Sushi Dai", "Tsukiji/Toyosu Fish Market"},
}

READ_CARDS = """(cards) => cards.map(card => {
    const link = card.querySelector('a.directions-link');
    return {
        name: card.querySelector('.card-name').textContent.trim(),
        links: card.querySelectorAll('a.directions-link').length,
        href: link && link.getAttribute('href'), text: link && link.textContent,
        label: link && link.getAttribute('aria-label'),
        target: link && link.target, rel: link && link.rel,
    };
})"""

READ_PINS = """() => Object.fromEntries(foodData.concat(landmarkData).map(item => [
    new DOMParser().parseFromString(item.name, 'text/html').body.textContent.trim(),
    [item.lat, item.lng],
]))"""

GUIDE_MAP = """const guideMap = (typeof map !== 'undefined' && map instanceof L.Map && map)
        || window.cityMap || window.sgMap;"""

# Open the popup of the marker for one named item in nightlife or in food/landmarks.
OPEN_POPUP = """([name, nightlife]) => {
    """ + GUIDE_MAP + """
    const data = nightlife ? nightlifeData : foodData.concat(landmarkData);
    let found;
    guideMap.eachLayer(layer => {
        const item = layer.options && layer.options.directionsItem;
        if (item && data.includes(item) && item.name === name) found = layer;
    });
    found.openPopup();
    return true;
}"""

# Count tagged markers per section; every popup marker must carry its own item.
READ_MARKER_TAGS = """() => {
    """ + GUIDE_MAP + """
    const counts = {food: 0, landmark: 0, nightlife: 0, untagged: 0, wrongPin: 0};
    guideMap.eachLayer(layer => {
        if (!(layer.getPopup && layer.getPopup())) return;
        const item = layer.options.directionsItem, pos = layer.getLatLng();
        if (!item) return counts.untagged++;
        if (item.lat !== pos.lat || item.lng !== pos.lng) counts.wrongPin++;
        if (foodData.includes(item)) counts.food++;
        else if (landmarkData.includes(item)) counts.landmark++;
        else if (nightlifeData.includes(item)) counts.nightlife++;
    });
    return [counts, {food: foodData.length, landmark: landmarkData.length,
        nightlife: nightlifeData.length, untagged: 0, wrongPin: 0}];
}"""

# Open every popup; return [heading, link label, is nightlife] and the linkable titles.
READ_ALL_POPUPS = """() => {
    """ + GUIDE_MAP + """
    const text = html => new DOMParser().parseFromString(html, 'text/html')
        .body.textContent.replace(/\\s+/g, ' ').trim();
    const titles = foodData.concat(landmarkData).map(i => [text(i.emoji + ' ' + i.name), text(i.name)]);
    const pairs = [];
    guideMap.eachLayer(layer => {
        if (!(layer.getPopup && layer.getPopup())) return;
        layer.openPopup();
        const content = layer.getPopup().getElement().querySelector('.leaflet-popup-content');
        const heading = [...content.querySelectorAll('*')].find(el => [...el.childNodes]
            .some(node => node.nodeType === 3 && node.nodeValue.trim()));
        const link = content.querySelector('a.directions-link');
        pairs.push([text(heading.textContent), link && link.getAttribute('aria-label'),
            nightlifeData.includes(layer.options.directionsItem)]);
    });
    return {pairs, titles};
}"""


def _destination(href: str) -> str:
    """Check a Google Maps directions URL and return its destination.

    Args:
        href: The link URL.
    Returns:
        The decoded destination parameter.
    """
    url = urlparse(href)
    assert (url.scheme, url.netloc, url.path) == ("https", "www.google.com", "/maps/dir/")
    query = parse_qs(url.query, strict_parsing=True)
    assert set(query) == {"api", "destination"}, href
    assert query["api"] == ["1"]
    assert len(query["destination"]) == 1
    return query["destination"][0]


def _assert_points_to(href: str, pin: list[float]) -> None:
    """Check that a directions link targets the exact map pin.

    Args:
        href: The link URL.
        pin: The expected latitude and longitude.
    Returns:
        None.
    """
    lat, lng = (float(part) for part in _destination(href).split(","))
    assert (lat, lng) == (float(pin[0]), float(pin[1]))


def _assert_link_attributes(card: dict[str, Any]) -> None:
    """Check that a card link is a clear, safe, normal link.

    Args:
        card: Card details read from the page.
    Returns:
        None.
    """
    assert card["links"] == 1, card["name"]
    assert card["text"] == "Get directions"
    assert card["label"] == f"Get directions to {card['name']}"
    assert card["target"] == "_blank"
    assert set(card["rel"].split()) == {"noopener", "noreferrer"}


def _show_section(page: Page, label: str) -> None:
    """Open a guide tab from the top navigation.

    Args:
        page: The browser page.
        label: Visible text of the tab button.
    Returns:
        None.
    """
    page.locator(".nav button", has_text=label).click()


def _evaluate(page: Page, script: str, arg: Any = None) -> Any:
    """Run a helper from directions.js inside the page.

    Args:
        page: A page that has loaded a guide.
        script: A JavaScript function expression.
        arg: The argument for the function.
    Returns:
        The JSON value returned by the script.
    """
    return page.evaluate(script, arg)


@pytest.fixture
def seoul(page: Page, website_url: str) -> Page:
    """Open the Seoul guide, which uses the template-string card template.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        The loaded page.
    """
    page.goto(f"{website_url}seoul-guide.html")
    return page


@pytest.mark.parametrize(
    ("destination", "encoded"),
    [
        ("Café A&B #2, 1/2 Main St?", "Caf%C3%A9%20A%26B%20%232%2C%201%2F2%20Main%20St%3F"),
        ("명동교자 = 10% off", "%EB%AA%85%EB%8F%99%EA%B5%90%EC%9E%90%20%3D%2010%25%20off"),
    ],
)
def test_address_destination_is_url_encoded(seoul: Page, destination: str, encoded: str) -> None:
    """Encode special characters so the address stays one destination value.

    Args:
        seoul: The loaded Seoul guide.
        destination: A raw address with reserved characters.
        encoded: The expected encoded query value.
    Returns:
        None.
    """
    href = _evaluate(seoul, "a => TravelDirections.directionsUrl({name: 'X', address: a})", destination)
    assert href == f"https://www.google.com/maps/dir/?api=1&destination={encoded}"
    assert _destination(href) == destination


def test_coordinates_are_preferred_and_encoded(seoul: Page) -> None:
    """Use the pin coordinates before an address, with the comma encoded.

    Args:
        seoul: The loaded Seoul guide.
    Returns:
        None.
    """
    item = {"name": "Pin", "lat": -33.8568, "lng": 151.2153, "address": "Somewhere else"}
    href = _evaluate(seoul, "item => TravelDirections.directionsUrl(item)", item)
    assert href == "https://www.google.com/maps/dir/?api=1&destination=-33.8568%2C151.2153"
    _assert_points_to(href, [-33.8568, 151.2153])


@pytest.mark.parametrize(
    "item",
    [
        {"name": "No location"},
        {"name": "Half pin", "lat": 37.5},
        {"name": "Text pin", "lat": "37.5", "lng": "127"},
        {"name": "Out of range", "lat": 95, "lng": 127},
        {"name": "Null island", "lat": 0, "lng": 0},
        {"name": "Blank address", "address": "   "},
        {"name": "Chain", "hood": "Multiple", "lat": 37.5, "lng": 127},
        {"name": "Feast", "hood": "Various resorts/villages", "lat": 37.5, "lng": 127},
        {"name": "Ferry", "hood": "Eminonu to Kadikoy", "lat": 41, "lng": 29},
        {"name": "Sintra Day Trip", "hood": "Sintra", "lat": 38.7, "lng": -9.3},
        {"name": "Canal Cruise", "hood": "Central", "lat": 52.3, "lng": 4.8},
        {"name": "Flagged", "lat": 64.1, "lng": -21.9, "directions": False},
    ],
)
def test_missing_or_ambiguous_location_has_no_link(seoul: Page, item: dict[str, Any]) -> None:
    """Never guess a destination when the location is missing or unclear.

    Args:
        seoul: The loaded Seoul guide.
        item: A recommendation without one clear location.
    Returns:
        None.
    """
    result = _evaluate(seoul, """item => [
        TravelDirections.destinationFor(item), TravelDirections.directionsUrl(item),
        TravelDirections.createLink(item)]""", item)
    assert result == [None, None, None]


@pytest.mark.parametrize(
    ("other", "linked"),
    [
        ({"name": "Night Market", **PIN}, [False, False]),
        ({"name": "Night <b>Market</b>", **PIN}, [False, False]),
        ({"name": "Spice Bazaar", **PIN}, [True, True]),
        ({"name": "Spice <b>Bazaar</b>", **PIN}, [True, True]),
        ({"name": "Night Market", "lat": 41.0165, "lng": 28.97011}, [True, True]),
        ({"name": "Night Market", "address": "Somewhere"}, [True, True]),
        ({"name": "Kebab Chain", "hood": "Multiple", **PIN}, [True, False]),
        ({"name": "Bosphorus Cruise", **PIN}, [True, False]),
        ({"name": "Flagged", "directions": False, **PIN}, [True, False]),
    ],
)
def test_shared_pin_is_ambiguous(seoul: Page, other: dict[str, Any], linked: list[bool]) -> None:
    """Drop both links when two different linkable places use the exact same pin.

    Args:
        seoul: The loaded Seoul guide.
        other: Another recommendation in the same guide.
        linked: Whether each of the two recommendations should get a link.
    Returns:
        None.
    """
    item = {"name": "Spice Bazaar", **PIN}
    hrefs = _evaluate(seoul, """([item, other]) => {
        const items = [item, other];
        return [TravelDirections.directionsUrl(item, items),
            TravelDirections.directionsUrl(other, items)];
    }""", [item, other])
    assert [href is not None for href in hrefs] == linked
    assert hrefs[0] is None or _destination(hrefs[0]) == "41.0165,28.9701"


@pytest.mark.parametrize("filename", GUIDES)
def test_guide_cards_link_to_their_own_pins(page: Page, website_url: str, filename: str) -> None:
    """Give every clear recommendation one link to its own map pin.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
        filename: A city guide page.
    Returns:
        None.
    """
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(f"{website_url}{filename}")
    pins = page.evaluate(READ_PINS)
    cards = page.locator(CARDS).evaluate_all(READ_CARDS)
    assert len(cards) == page.evaluate("foodData.length + landmarkData.length")
    skipped = {card["name"] for card in cards if not card["links"]}
    assert skipped == EXPECTED_SKIPPED.get(filename, set()) | SHARED_PIN.get(filename, set())
    for card in (card for card in cards if card["links"]):
        _assert_link_attributes(card)
        _assert_points_to(card["href"], pins[card["name"]])
    expect(page.locator("#nightlife-cards a.directions-link")).to_have_count(0)
    assert not errors, f"{filename}: {errors}"


@pytest.mark.parametrize(
    ("filename", "name", "linked"),
    [
        ("seoul-guide.html", "Gyeongbokgung Palace 경복궁", True),
        ("seoul-guide.html", "Isaac Toast", False),
        ("amsterdam-guide.html", "Rijksmuseum", True),
        ("london-guide.html", "Borough Market", True),
        ("paris-guide.html", "Louvre Museum", True),
        ("paris-guide.html", "Seine River Cruise", False),
        ("new-york-guide.html", "Katz's Delicatessen", True),
        ("singapore-guide.html", "Maxwell Food Centre", True),
        ("tokyo-guide.html", "Senso-ji Temple", True),
        ("tokyo-guide.html", "Sushi Dai", False),
        ("dubai-guide.html", "Gold Souk", True),
        ("dubai-guide.html", "Burj Khalifa", True),
        ("mauritius-guide.html", "Rhumerie de Chamarel Restaurant", False),
        ("mauritius-guide.html", "Rhumerie de Chamarel", False),
        ("bora-bora-guide.html", "Bloody Mary's", True),
    ],
)
def test_map_popup_links(page: Page, website_url: str, filename: str, name: str, linked: bool) -> None:
    """Add the same link to map popups across marker templates, only once.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
        filename: A city guide page.
        name: The recommendation whose popup to open.
        linked: Whether the recommendation should offer directions.
    Returns:
        None.
    """
    page.goto(f"{website_url}{filename}")
    pins = page.evaluate(READ_PINS)
    for _ in range(2):
        page.evaluate(OPEN_POPUP, [name, False])
        page.evaluate("() => document.querySelector('.leaflet-popup-close-button').click()")
    page.evaluate(OPEN_POPUP, [name, False])
    link = page.locator(".leaflet-popup-content a.directions-link")
    expect(link).to_have_count(1 if linked else 0)
    if linked:
        expect(link).to_have_accessible_name(f"Get directions to {name}")
        _assert_points_to(link.get_attribute("href") or "", pins[name])


@pytest.mark.parametrize("filename", GUIDES)
def test_every_popup_link_names_its_own_heading(
    page: Page, website_url: str, filename: str
) -> None:
    """Link a popup only when its heading is that exact food or landmark item.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
        filename: A city guide page.
    Returns:
        None.
    """
    page.goto(f"{website_url}{filename}")
    result = page.evaluate(READ_ALL_POPUPS)
    titles = {title: name for title, name in result["titles"]}
    linked = [(heading, label) for heading, label, _ in result["pairs"] if label]
    assert not [heading for heading, label, nightlife in result["pairs"] if label and nightlife]
    assert linked
    for heading, label in linked:
        assert heading in titles, f"{filename}: link in popup {heading!r}"
        assert label == f"Get directions to {titles[heading]}"


@pytest.mark.parametrize("filename", GUIDES)
def test_every_marker_knows_its_section(page: Page, website_url: str, filename: str) -> None:
    """Tag every map marker with its own food, landmark or nightlife item.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
        filename: A city guide page.
    Returns:
        None.
    """
    page.goto(f"{website_url}{filename}")
    counts, expected = page.evaluate(READ_MARKER_TAGS)
    assert counts == expected


@pytest.mark.parametrize(
    ("filename", "nightlife_name", "twin_name"),
    [
        ("bangkok-guide.html", "Sky Bar at Lebua", "Sky Bar at Lebua"),
        ("singapore-guide.html", "Atlas", "Atlas"),
        ("bora-bora-guide.html", "Bloody Mary's Bar", "Bloody Mary's"),
        ("fiji-guide.html", "Cloud 9", "Cloud 9 Floating Bar"),
    ],
)
def test_nightlife_twin_popup_has_no_link(
    page: Page, website_url: str, filename: str, nightlife_name: str, twin_name: str
) -> None:
    """Keep nightlife popups link-free when a food or landmark twin shares the pin.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
        filename: A city guide page.
        nightlife_name: The nightlife entry on the shared pin.
        twin_name: The food or landmark entry on the same pin.
    Returns:
        None.
    """
    page.goto(f"{website_url}{filename}")
    link = page.locator(".leaflet-popup-content a.directions-link")
    for name, nightlife, count in [
        (nightlife_name, True, 0), (twin_name, False, 1), (nightlife_name, True, 0),
    ]:
        page.evaluate(OPEN_POPUP, [name, nightlife])
        expect(page.locator(".leaflet-popup-content")).to_have_count(1)
        expect(link).to_have_count(count)
    page.evaluate(OPEN_POPUP, [twin_name, False])
    expect(link).to_have_accessible_name(f"Get directions to {twin_name}")


def test_marker_click_opens_popup_with_link(seoul: Page) -> None:
    """Keep the normal marker click working and show the link in its popup.

    Args:
        seoul: The loaded Seoul guide.
    Returns:
        None.
    """
    seoul.evaluate("() => map.setView([foodData[0].lat, foodData[0].lng], 17, {animate: false})")
    seoul.locator(".leaflet-marker-icon").first.click()
    popup = seoul.locator(".leaflet-popup-content")
    expect(popup).to_contain_text("Gwangjang Market")
    link = popup.get_by_role("link", name="Get directions to Gwangjang Market 광장마켓")
    expect(link).to_be_visible()
    _assert_points_to(link.get_attribute("href") or "", [37.5701, 126.9996])


def test_tokyo_filter_rerender_keeps_links(page: Page, website_url: str) -> None:
    """Keep links on cards that a guide rebuilds when a filter changes.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    page.goto(f"{website_url}tokyo-guide.html")
    _show_section(page, "Food")
    page.locator("#food-filters .filter-btn", has_text="Ramen").click()
    cards = page.locator("#food-cards .card")
    expect(cards).to_have_count(2)
    expect(cards.locator("a.directions-link")).to_have_count(2)
    page.locator("#food-filters .filter-btn", has_text=ALL).click()
    expect(cards.locator("a.directions-link")).to_have_count(9)


def test_budget_filter_hides_links_with_cards(seoul: Page) -> None:
    """Keep budget filters working and hide links with their cards.

    Args:
        seoul: The loaded Seoul guide.
    Returns:
        None.
    """
    _show_section(seoul, "Food")
    seoul.locator("#sec-food .filter-btn", has_text="$$$").click()
    visible = seoul.locator("#food-cards .card:visible")
    expect(visible).to_have_count(2)
    expect(seoul.locator("#food-cards a.directions-link:visible")).to_have_count(2)
    seoul.locator("#sec-food .filter-btn", has_text=ALL).click()
    expect(seoul.locator("#food-cards .card:visible")).to_have_count(10)


def test_category_filter_still_works(page: Page, website_url: str) -> None:
    """Keep the category filter template working with links on cards.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    page.goto(f"{website_url}london-guide.html")
    _show_section(page, "Landmarks")
    page.locator("#landmark-filters .filter-btn", has_text="Museum").click()
    expect(page.locator("#landmark-cards .card:visible")).to_have_count(2)
    expect(page.locator("#landmark-cards a.directions-link:visible")).to_have_count(2)


def test_link_fits_card_on_mobile(page: Page, website_url: str) -> None:
    """Show a tappable link inside the card on a small phone screen.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    page.set_viewport_size({"width": 360, "height": 780})
    page.goto(f"{website_url}seoul-guide.html")
    _show_section(page, "Food")
    link = page.get_by_role("link", name="Get directions to Gwangjang Market 광장마켓")
    link.scroll_into_view_if_needed()
    expect(link).to_be_visible()
    card = page.locator("#food-cards .card").first.bounding_box()
    box = link.bounding_box()
    assert card and box and box["height"] >= 24
    assert card["x"] <= box["x"] and box["x"] + box["width"] <= card["x"] + card["width"]
