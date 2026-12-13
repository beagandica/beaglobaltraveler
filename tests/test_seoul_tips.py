"""Regression tests for the Bea's tips section in the Seoul guide."""

from playwright.sync_api import Page, expect

MOBILE_WIDTH = 390


def _open_tips(page: Page, website_url: str) -> None:
    """Open the Seoul guide and switch to the Bea's tips tab.

    Args:
        page: The browser page.
        website_url: The local site's base URL.
    Returns:
        None.
    """
    page.goto(f"{website_url}seoul-guide.html")
    page.locator(".nav button", has_text="Bea's Tips").click()


def test_tips_section_has_three_to_five_tips(page: Page, website_url: str) -> None:
    """Show 3 to 5 tips, including Bea's own tip, when the tab is selected.

    Args:
        page: The browser page.
        website_url: The local site's base URL.
    Returns:
        None.
    """
    _open_tips(page, website_url)
    section = page.locator("#sec-tips")
    expect(section).to_be_visible()
    expect(page.locator("#sec-itinerary")).to_be_hidden()
    assert 3 <= section.locator(".tip").count() <= 5
    expect(section.locator(".tip", has_text="From Bea")).to_have_count(1)


def test_tips_fit_mobile_viewport(page: Page, website_url: str) -> None:
    """Keep every tip visible on a narrow phone without horizontal overflow.

    Args:
        page: The browser page.
        website_url: The local site's base URL.
    Returns:
        None.
    """
    page.set_viewport_size({"width": MOBILE_WIDTH, "height": 844})
    _open_tips(page, website_url)
    tips = page.locator("#sec-tips .tip")
    for index in range(tips.count()):
        tip = tips.nth(index)
        tip.scroll_into_view_if_needed()
        expect(tip).to_be_visible()
        box = tip.bounding_box()
        assert box is not None
        assert box["x"] >= 0 and box["x"] + box["width"] <= MOBILE_WIDTH
        assert tip.evaluate("el => el.scrollWidth <= el.clientWidth")
    root = "document.documentElement"
    assert page.evaluate(f"{root}.scrollWidth <= {root}.clientWidth")
