"""
Browser tests for the injected Rebuild button, with JupyterHub.

These drive a real browser with Playwright, because the button is added by
script after the theme hydrates the page: fetching the HTML is not enough to
see it. Each test runs against a site built with the default theme
(myst-theme >= 2, React Router) and one pinned to myst-theme 1.4.1 (Remix).

Playwright uses an installed Google Chrome if there is one, and otherwise its
own Chromium (`playwright install chromium`).
"""

import shutil
import time
from urllib.parse import urlparse

import pytest
from playwright.sync_api import sync_playwright, expect

from hub import JUPYTERHUB_URL, copy_test_site, login_and_get_cookie, spawn_server

USERNAME = "testuser"
BUTTON = "#jupyter-myst-build-proxy-rebuild"
OLD_THEME_URL = (
    "https://github.com/jupyter-book/myst-theme/releases/download/"
    "myst-to-react%401.4.1/book-theme.zip"
)
THEMES = {
    "theme-default": None,
    "theme-1.4.1": OLD_THEME_URL,
}
BUILD_TIMEOUT = 300  # seconds; the pinned theme is downloaded on first build


@pytest.fixture(scope="module")
def session(jupyterhub):
    session = login_and_get_cookie(USERNAME)
    spawn_server(session, USERNAME)
    return session


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome")
        except Exception:
            browser = p.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def page(browser, session):
    """A browser page logged in to the hub with the requests session's cookies"""
    context = browser.new_context()
    context.add_cookies(
        [
            {"name": c.name, "value": c.value, "url": f"{JUPYTERHUB_URL}{c.path}"}
            for c in session.cookies
        ]
    )
    page = context.new_page()
    yield page
    context.close()


def make_site(site, template):
    copy_test_site(site)
    if template:
        myst_yml = site / "myst.yml"
        myst_yml.write_text(
            myst_yml.read_text().replace("site:\n", f"site:\n  template: {template}\n")
        )
    return site


def wait_for_build(session, url):
    """Request url, which starts a build, and wait for the built site"""
    deadline = time.time() + BUILD_TIMEOUT
    while time.time() < deadline:
        response = session.get(url, timeout=30)
        if response.status_code == 500:
            pytest.fail(f"Build failed:\n{response.text}")
        if "Test MyST Site" in response.text and "Building" not in response.text:
            return
        time.sleep(2)
    pytest.fail(f"Site at {url} was not built within {BUILD_TIMEOUT}s")


@pytest.fixture(params=THEMES, ids=list(THEMES))
def site(request, session, site_root):
    name = f"rebuild-{request.param}"
    path = make_site(site_root / name, THEMES[request.param])
    url = f"{JUPYTERHUB_URL}/user/{USERNAME}/myst-build/{name}/"
    wait_for_build(session, url)
    yield path, url
    shutil.rmtree(path, ignore_errors=True)


def test_button_is_shown_once(page, site):
    _, url = site
    page.goto(url)

    button = page.locator(BUTTON)
    expect(button).to_be_visible()
    expect(button).to_have_text("↻ Rebuild")
    # The button survives hydration exactly once
    page.wait_for_timeout(1000)
    expect(button).to_have_count(1)


def test_button_follows_client_side_navigation(page, site):
    _, url = site
    page.goto(url)
    expect(page.locator(BUTTON)).to_be_visible()

    page.get_by_role("link", name="About Page").click()
    page.wait_for_url(f"{url}about/")

    button = page.locator(BUTTON)
    expect(button).to_have_count(1)
    button.hover()  # the link is refreshed from the current location
    expect(button).to_have_attribute(
        "href", f"{urlparse(url).path}about/?rebuild=1"
    )


def test_button_rebuilds_site(page, site):
    path, url = site
    index_html = path / "_build" / "html" / "index.html"
    built_at = index_html.stat().st_mtime

    page.goto(f"{url}about/")
    page.locator(BUTTON).click()

    # Redirected back to the same page under the proxy prefix, once
    page.wait_for_url(f"{url}about/?_t=*")
    assert urlparse(page.url).path.count("/myst-build/") == 1, page.url

    # The building page refreshes itself until the new build is served
    expect(page.locator(BUTTON)).to_be_visible(timeout=BUILD_TIMEOUT * 1000)
    expect(page.get_by_role("heading", name="About")).to_be_visible()
    assert index_html.stat().st_mtime > built_at, "site was not rebuilt"
