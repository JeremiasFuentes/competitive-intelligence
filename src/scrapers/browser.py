from urllib.parse import urlparse

BAD_DOMAINS = ["facebook.com", "instagram.com", "twitter.com", "x.com", "linkedin.com", "tiktok.com"]


def host_matches(host: str, domain: str) -> bool:
    host = (host or "").lower()
    domain = domain.lower().lstrip(".")
    return host == domain or host.endswith("." + domain)


def create_context(playwright, headless: bool, slow_mo: int):
    browser = playwright.chromium.launch(headless=headless, slow_mo=slow_mo)
    context = browser.new_context(
        viewport={"width": 1366, "height": 768},
        locale="es-MX",
        timezone_id="America/Mexico_City",
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
    )

    def block_external(route):
        host = urlparse(route.request.url).netloc.lower()
        if any(host_matches(host, domain) for domain in BAD_DOMAINS):
            route.abort()
        else:
            route.continue_()

    context.route("**/*", block_external)
    return browser, context
