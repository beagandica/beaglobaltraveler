"""Regression coverage for the print-friendly itinerary on city guides."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

DOCS = Path(__file__).resolve().parents[1] / "docs"
GUIDES = sorted(path.name for path in DOCS.glob("*-guide.html"))
# Compact vs. expanded templates, section ids, ES5 vs. template literals, 1 to 3 days.
VARIANTS = [
    "paris-guide.html",
    "dubai-guide.html",
    "bali-guide.html",
    "seoul-guide.html",
    "bucheon-guide.html",
]
HIDDEN_IN_PRINT = ("#map", ".nav", "body > nav", ".hero", ".filter-bar", ".footer", ".print-itinerary-btn")
STUB_PRINT = "window.__printCalls = 0; window.print = function() { window.__printCalls += 1; };"
EXPECTED_TEXT = """() => {
    const plain = html => {
        const el = document.createElement('div');
        el.innerHTML = String(html);
        return el.textContent;
    };
    const texts = [];
    itineraryData.forEach(day => {
        texts.push(plain(day.day));
        day.items.forEach(item => [item.time, item.place, item.detail, item.transit]
            .filter(Boolean).forEach(value => texts.push(plain(value))));
    });
    const items = itineraryData.reduce((total, day) => total + day.items.length, 0);
    return {days: itineraryData.length, items: items, texts: texts};
}"""


def _normalize(text: str) -> str:
    """Collapse whitespace and case so CSS text-transform does not matter.

    Args:
        text: Raw page or data text.
    Returns:
        The normalized text.
    """
    return re.sub(r"\s+", " ", text).strip().lower()


def _open_guide(page: Page, website_url: str, filename: str) -> None:
    """Load a guide with window.print replaced by a call counter.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
        filename: The guide to open.
    Returns:
        None.
    """
    page.add_init_script(STUB_PRINT)
    page.goto(f"{website_url}{filename}", wait_until="networkidle")


def _print_itinerary(page: Page) -> None:
    """Open the itinerary tab, press the print button and switch to print media.

    Args:
        page: A page opened with _open_guide.
    Returns:
        None.
    """
    page.locator(".nav button", has_text="Itinerary").click()
    button = page.get_by_role("button", name="Print / Save itinerary")
    expect(button).to_be_visible()
    button.click()
    assert page.evaluate("window.__printCalls") == 1
    page.emulate_media(media="print")


@pytest.mark.parametrize("filename", GUIDES)
def test_print_shows_every_itinerary_day(page: Page, website_url: str, filename: str) -> None:
    """Print every day and stop, with a traceable header and no other sections.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
        filename: A city guide.
    Returns:
        None.
    """
    _open_guide(page, website_url, filename)
    expected = page.evaluate(EXPECTED_TEXT)
    _print_itinerary(page)
    assert page.locator(".timeline-day:visible").count() == expected["days"]
    assert page.locator(".timeline-content:visible").count() == expected["items"]
    printed = _normalize(page.locator("body").inner_text())
    missing = [text for text in expected["texts"] if _normalize(text) not in printed]
    assert not missing, f"{filename}: missing {missing[:3]}"
    header = page.locator(".print-itinerary-header")
    expect(header).to_be_visible()
    expect(header).to_contain_text(page.locator(".hero h1").inner_text().strip())
    expect(header.get_by_role("link", name=page.url)).to_have_attribute("href", page.url)
    for hidden in HIDDEN_IN_PRINT:
        expect(page.locator(hidden).first).to_be_hidden()


@pytest.mark.parametrize("filename", VARIANTS)
def test_print_styles_are_readable(page: Page, website_url: str, filename: str) -> None:
    """Use dark text on white, keep stops whole and avoid clipped content.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
        filename: A representative guide template.
    Returns:
        None.
    """
    _open_guide(page, website_url, filename)
    _print_itinerary(page)
    styles = page.evaluate("""() => {
        const css = selector => getComputedStyle(document.querySelector(selector));
        return {
            background: css('body').backgroundColor,
            place: css('.timeline-place').color,
            detail: css('.timeline-detail').color,
            stop: css('.timeline-item').breakInside,
            day: css('.timeline-day-header').breakAfter,
            overflow: document.documentElement.scrollWidth - window.innerWidth,
        };
    }""")
    assert styles["background"] == "rgb(255, 255, 255)"
    assert styles["place"] == "rgb(0, 0, 0)"
    assert styles["detail"] == "rgb(34, 34, 34)"
    assert (styles["stop"], styles["day"]) == ("avoid", "avoid")
    assert styles["overflow"] <= 0


def test_page_works_after_print(page: Page, website_url: str) -> None:
    """Leave the interactive guide unchanged after the print dialog closes.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    _open_guide(page, website_url, "seoul-guide.html")
    _print_itinerary(page)
    page.evaluate("window.dispatchEvent(new Event('afterprint'))")
    assert not page.evaluate("document.documentElement.classList.contains('print-itinerary-mode')")
    expect(page.locator(".print-itinerary-header")).to_be_hidden()
    page.emulate_media(media="screen")
    expect(page.locator(".print-itinerary-header")).to_be_hidden()
    page.locator(".nav button", has_text="Food").click()
    filters = page.locator(".section.active .filter-btn")
    filters.nth(1).click()
    expect(filters.nth(1)).to_have_class(re.compile(r"\bactive\b"))
    page.locator(".nav button", has_text="Map").click()
    expect(page.locator("#map")).to_be_visible()


def test_print_never_requests_map_tiles(page: Page, website_url: str) -> None:
    """Printing must not prefetch or download any map tiles.

    Args:
        page: The isolated browser page.
        website_url: The local website URL.
    Returns:
        None.
    """
    _open_guide(page, website_url, "paris-guide.html")
    requests: list[str] = []
    page.on("request", lambda request: requests.append(request.url))
    _print_itinerary(page)
    page.wait_for_timeout(300)
    assert not [url for url in requests if "tile.openstreetmap.org" in url]
