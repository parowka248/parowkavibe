"""Selenium browser automation for otodom.pl property scraping."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)

from models import ListingSummary, ListingDetails

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Driver initialization
# ---------------------------------------------------------------------------


def init_driver(
    headless: bool = True,
    remote_debug_port: int = 9222,
    extra_args: list[str] | None = None,
) -> webdriver.Chrome:
    """
    Create and return a Chrome WebDriver instance.

    Args:
        headless: Run in headless mode (no visible browser window).
        remote_debug_port: Port for Chrome DevTools remote debugging.
            Connect from your machine via chrome://inspect.
        extra_args: Additional Chrome CLI arguments.
    """
    opts = Options()

    if headless:
        opts.add_argument("--headless=new")

    opts.add_argument(f"--remote-debugging-port={remote_debug_port}")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument(
        "--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )

    # Reduce detection fingerprinting
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)

    if extra_args:
        for arg in extra_args:
            opts.add_argument(arg)

    driver = webdriver.Chrome(options=opts)

    # Further reduce automation detection
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {
            "source": """
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.chrome = { runtime: {} };
            """
        },
    )

    driver.implicitly_wait(5)
    logger.info(
        "Chrome started (headless=%s, debug_port=%d)", headless, remote_debug_port
    )
    return driver


# ---------------------------------------------------------------------------
# Cookie consent
# ---------------------------------------------------------------------------


def dismiss_cookies(driver: webdriver.Chrome, timeout: int = 10) -> None:
    """Dismiss the OneTrust cookie consent banner if it appears."""
    try:
        accept_btn = WebDriverWait(driver, timeout).until(
            EC.element_to_be_clickable((By.ID, "onetrust-accept-btn-handler"))
        )
        accept_btn.click()
        logger.info("Cookie consent dismissed")
        time.sleep(1)
    except TimeoutException:
        logger.debug("No cookie banner found (or already dismissed)")


# ---------------------------------------------------------------------------
# __NEXT_DATA__ extraction
# ---------------------------------------------------------------------------


def _extract_next_data(driver: webdriver.Chrome) -> dict[str, Any] | None:
    """Extract the __NEXT_DATA__ JSON embedded in the page."""
    try:
        script = driver.find_element(By.ID, "__NEXT_DATA__")
        raw = script.get_attribute("innerHTML")
        if raw:
            return json.loads(raw)
    except (NoSuchElementException, json.JSONDecodeError) as e:
        logger.warning("Could not extract __NEXT_DATA__: %s", e)
    return None


def _extract_offer_id_from_url(url: str) -> str:
    """Extract the offer ID from an otodom URL like /pl/oferta/...-ID4yOpU."""
    match = re.search(r"-ID([a-zA-Z0-9]+)(?:\?|#|$)", url)
    if match:
        return match.group(1)
    # Fallback: use last path segment
    parts = url.rstrip("/").split("/")
    return parts[-1] if parts else "unknown"


# ---------------------------------------------------------------------------
# Search results extraction
# ---------------------------------------------------------------------------


def _parse_listings_from_next_data(data: dict[str, Any]) -> list[ListingSummary]:
    """Parse listing summaries from __NEXT_DATA__ search page JSON."""
    listings = []
    try:
        page_props = data.get("props", {}).get("pageProps", {})
        search_data = page_props.get("data", {}).get("searchAds", {})
        items = search_data.get("items", [])
    except (AttributeError, TypeError):
        logger.warning("Unexpected __NEXT_DATA__ structure for search page")
        return listings

    for item in items:
        try:
            offer_id = str(item.get("id", ""))
            slug = item.get("slug", "")
            title = item.get("title", "Bez tytułu")

            # Build URL from slug (href uses /ad/ which maps to /oferta/)
            url = f"https://www.otodom.pl/pl/oferta/{slug}"

            # Price — can be a flat number or a dict {"value": N, "currency": "PLN"}
            price = None
            total_price = item.get("totalPrice")
            if total_price is not None:
                try:
                    if isinstance(total_price, dict):
                        price = float(total_price.get("value", 0))
                    else:
                        price = float(total_price)
                except (ValueError, TypeError):
                    pass

            # Area
            area = None
            area_raw = item.get("areaInSquareMeters")
            if area_raw is not None:
                try:
                    area = float(area_raw)
                except (ValueError, TypeError):
                    pass

            # Terrain area (often null for plots — the plot IS the terrain)
            terrain_area = None
            terrain_raw = item.get("terrainAreaInSquareMeters")
            if terrain_raw is not None:
                try:
                    terrain_area = float(terrain_raw)
                except (ValueError, TypeError):
                    pass

            # Location — try address first, then reverseGeocoding.locations
            location_parts = []
            loc = item.get("location", {})
            if isinstance(loc, dict):
                # Method 1: address object (has street, city, province)
                address = loc.get("address", {})
                if isinstance(address, dict):
                    street = address.get("street", {})
                    if isinstance(street, dict) and street.get("name"):
                        location_parts.append(street["name"])
                    city = address.get("city", {})
                    if isinstance(city, dict) and city.get("name"):
                        location_parts.append(city["name"])
                    province = address.get("province", {})
                    if isinstance(province, dict) and province.get("name"):
                        location_parts.append(province["name"])

                # Method 2: reverseGeocoding.locations array (fallback)
                if not location_parts:
                    rg = loc.get("reverseGeocoding", {})
                    locations_list = (
                        rg.get("locations", []) if isinstance(rg, dict) else []
                    )
                    for loc_item in locations_list:
                        name = loc_item.get("name", "")
                        if name:
                            location_parts.append(name)

            location_str = ", ".join(location_parts) if location_parts else ""

            # Thumbnail
            thumb = None
            images = item.get("images", [])
            if images and isinstance(images, list):
                first_img = images[0]
                if isinstance(first_img, dict):
                    thumb = (
                        first_img.get("large")
                        or first_img.get("medium")
                        or first_img.get("small")
                    )
                elif isinstance(first_img, str):
                    thumb = first_img

            listings.append(
                ListingSummary(
                    id=offer_id,
                    title=title,
                    slug=slug,
                    url=url,
                    price=price,
                    area=area,
                    terrain_area=terrain_area,
                    location=location_str,
                    thumbnail_url=thumb,
                )
            )
        except Exception as e:
            logger.warning("Failed to parse listing item: %s", e)
            continue

    return listings


def _parse_listings_from_dom(driver: webdriver.Chrome) -> list[ListingSummary]:
    """Fallback: parse listing summaries from the DOM using data-cy selectors."""
    listings = []
    try:
        links = driver.find_elements(By.CSS_SELECTOR, 'a[data-cy="listing-item-link"]')
    except Exception:
        return listings

    for link in links:
        try:
            href = link.get_attribute("href") or ""
            if "/pl/oferta/" not in href:
                continue

            offer_id = _extract_offer_id_from_url(href)

            # Title
            title = ""
            try:
                title_el = link.find_element(
                    By.CSS_SELECTOR, '[data-cy="listing-item-title"]'
                )
                title = title_el.text.strip()
            except NoSuchElementException:
                title = href.split("/")[-1]

            slug = (
                href.split("/pl/oferta/")[-1].split("?")[0]
                if "/pl/oferta/" in href
                else ""
            )

            listings.append(
                ListingSummary(
                    id=offer_id,
                    title=title,
                    slug=slug,
                    url=href,
                )
            )
        except Exception as e:
            logger.warning("Failed to parse DOM listing: %s", e)
            continue

    return listings


def get_listings(driver: webdriver.Chrome, search_url: str) -> list[ListingSummary]:
    """
    Navigate to a search results page and extract all listing summaries.

    Tries __NEXT_DATA__ first (most reliable), falls back to DOM scraping.
    """
    logger.info("Fetching search page: %s", search_url)
    driver.get(search_url)

    # Dismiss cookie banner on first visit
    dismiss_cookies(driver, timeout=5)

    # Wait for listings to be present
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, '[data-cy="listing-item-link"]')
            )
        )
    except TimeoutException:
        logger.warning("Timed out waiting for listings to load on: %s", search_url)
        # Still try to extract data in case the DOM is partially loaded

    # Give a moment for hydration
    time.sleep(2)

    # Try __NEXT_DATA__ first
    next_data = _extract_next_data(driver)
    if next_data:
        listings = _parse_listings_from_next_data(next_data)
        if listings:
            logger.info("Extracted %d listings from __NEXT_DATA__", len(listings))
            return listings
        logger.debug("__NEXT_DATA__ found but no listings parsed, trying DOM")

    # Fallback to DOM
    listings = _parse_listings_from_dom(driver)
    logger.info("Extracted %d listings from DOM", len(listings))
    return listings


# ---------------------------------------------------------------------------
# Detail page extraction
# ---------------------------------------------------------------------------


def _parse_details_from_next_data(
    data: dict[str, Any], url: str
) -> ListingDetails | None:
    """Parse full listing details from __NEXT_DATA__ detail page JSON."""
    try:
        page_props = data.get("props", {}).get("pageProps", {})
        ad = page_props.get("ad")
        if not ad:
            # Try alternate structure
            ad = page_props.get("adData") or page_props
            if "id" not in ad:
                return None
    except (AttributeError, TypeError):
        return None

    offer_id = str(ad.get("id", _extract_offer_id_from_url(url)))
    title = ad.get("title", "")
    description = ad.get("description", "")

    # Price
    price = None
    price_raw = ad.get("target", {}).get("Price") or ad.get("totalPrice")
    if price_raw is not None:
        try:
            if isinstance(price_raw, list):
                price = float(price_raw[0])
            else:
                price = float(price_raw)
        except (ValueError, TypeError, IndexError):
            pass

    # Also try characteristics
    if price is None:
        for char in ad.get("characteristics", []):
            if char.get("key") == "price":
                try:
                    price = float(char.get("value", 0))
                except (ValueError, TypeError):
                    pass
                break

    currency = ad.get("target", {}).get("Currency", "PLN")
    if isinstance(currency, list):
        currency = currency[0] if currency else "PLN"

    # Areas
    area = None
    terrain_area = None
    target = ad.get("target", {})

    area_raw = target.get("Area") or ad.get("areaInSquareMeters")
    if area_raw is not None:
        try:
            val = area_raw[0] if isinstance(area_raw, list) else area_raw
            area = float(val)
        except (ValueError, TypeError, IndexError):
            pass

    terrain_raw = target.get("Terrain_area") or ad.get("terrainAreaInSquareMeters")
    if terrain_raw is not None:
        try:
            val = terrain_raw[0] if isinstance(terrain_raw, list) else terrain_raw
            terrain_area = float(val)
        except (ValueError, TypeError, IndexError):
            pass

    # Location
    location_parts = []
    loc = ad.get("location", {})
    if isinstance(loc, dict):
        address = loc.get("address", {})
        if isinstance(address, dict):
            for level in ("street", "district", "city", "county", "province"):
                addr = address.get(level)
                if isinstance(addr, dict):
                    name = addr.get("name") or addr.get("code", "")
                    if name:
                        location_parts.append(name)
    location_str = ", ".join(location_parts) if location_parts else ""

    # Coordinates
    coords = {}
    geo = loc.get("coordinates", {}) if isinstance(loc, dict) else {}
    if isinstance(geo, dict) and geo.get("latitude") and geo.get("longitude"):
        coords = {
            "latitude": geo["latitude"],
            "longitude": geo["longitude"],
        }

    # Characteristics (key-value pairs)
    characteristics = {}
    for char in ad.get("characteristics", []):
        key = char.get("key", "")
        value = char.get("value", "")
        label = char.get("label", key)
        if key:
            characteristics[key] = {"value": value, "label": label}

    # Features
    features = []
    for feat in ad.get("features", []):
        if isinstance(feat, str):
            features.append(feat)
        elif isinstance(feat, dict):
            features.append(feat.get("label", str(feat)))

    # Also extract from featuresByCategory
    for cat in ad.get("featuresByCategory", []):
        for feat in cat.get("features", []):
            features.append(feat)

    # Image URLs
    image_urls = []
    for img in ad.get("images", []):
        if isinstance(img, dict):
            # Prefer large, then medium, then small
            img_url = img.get("large") or img.get("medium") or img.get("small") or ""
            if img_url:
                image_urls.append(img_url)
        elif isinstance(img, str):
            image_urls.append(img)

    # Owner type
    owner_type = ""
    is_private = ad.get("isPrivateOwner")
    if is_private is True:
        owner_type = "private"
    elif is_private is False:
        owner_type = "agency"

    agency_name = ""
    agency = ad.get("agency", {})
    if isinstance(agency, dict):
        agency_name = agency.get("name", "")

    return ListingDetails(
        id=offer_id,
        title=title,
        url=url,
        description=description,
        price=price,
        currency=currency,
        area=area,
        terrain_area=terrain_area,
        location=location_str,
        location_coordinates=coords,
        characteristics=characteristics,
        features=features,
        image_urls=image_urls,
        owner_type=owner_type,
        agency_name=agency_name,
        date_created=ad.get("dateCreated", ""),
        date_modified=ad.get("dateModified", ""),
        raw_target=target,
    )


def _parse_details_from_dom(
    driver: webdriver.Chrome, url: str
) -> ListingDetails | None:
    """Fallback: extract listing details by scraping the DOM."""
    offer_id = _extract_offer_id_from_url(url)

    # Title
    title = ""
    try:
        title_el = driver.find_element(
            By.CSS_SELECTOR, 'h1[data-cy="adPageAdTitle"], h1'
        )
        title = title_el.text.strip()
    except NoSuchElementException:
        pass

    # Description
    description = ""
    try:
        desc_el = driver.find_element(
            By.CSS_SELECTOR,
            '[data-sentry-component="AdDescriptionBase"], [data-cy="adPageAdDescription"]',
        )
        description = desc_el.text.strip()
    except NoSuchElementException:
        pass

    # Price
    price = None
    try:
        price_el = driver.find_element(
            By.CSS_SELECTOR, '[data-cy="adPageHeaderPrice"], strong[aria-label*="cena"]'
        )
        price_text = price_el.text.strip()
        price_clean = re.sub(r"[^\d,.]", "", price_text).replace(",", ".")
        if price_clean:
            price = float(price_clean)
    except (NoSuchElementException, ValueError):
        pass

    # Images from gallery
    image_urls = []
    try:
        img_elements = driver.find_elements(By.CSS_SELECTOR, "picture source, img")
        seen_urls = set()
        for img in img_elements:
            srcset = img.get_attribute("srcset") or ""
            src = img.get_attribute("src") or ""
            for candidate_url in [src] + srcset.split(","):
                candidate_url = candidate_url.strip().split(" ")[0]
                if (
                    "apollo.olxcdn.com" in candidate_url
                    and candidate_url not in seen_urls
                    and "x100" not in candidate_url  # skip tiny thumbs
                ):
                    seen_urls.add(candidate_url)
                    image_urls.append(candidate_url)
    except Exception:
        pass

    return ListingDetails(
        id=offer_id,
        title=title,
        url=url,
        description=description,
        price=price,
        image_urls=image_urls,
    )


def get_listing_details(driver: webdriver.Chrome, url: str) -> ListingDetails | None:
    """
    Navigate to a listing's detail page and extract all information.

    Tries __NEXT_DATA__ first, falls back to DOM scraping.
    """
    logger.info("Fetching detail page: %s", url)

    try:
        driver.get(url)
    except WebDriverException as e:
        logger.error("Failed to load detail page %s: %s", url, e)
        return None

    # Wait for page to load
    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "h1"))
        )
    except TimeoutException:
        logger.warning("Timed out waiting for detail page: %s", url)

    time.sleep(1)

    # Try __NEXT_DATA__ first
    next_data = _extract_next_data(driver)
    if next_data:
        details = _parse_details_from_next_data(next_data, url)
        if details and details.title:
            logger.info(
                "Extracted details from __NEXT_DATA__: %s (images: %d)",
                details.title[:60],
                len(details.image_urls),
            )
            return details
        logger.debug("__NEXT_DATA__ found but details incomplete, trying DOM")

    # Fallback to DOM
    details = _parse_details_from_dom(driver, url)
    if details:
        logger.info(
            "Extracted details from DOM: %s (images: %d)",
            details.title[:60] if details.title else "?",
            len(details.image_urls),
        )
    return details


def get_total_pages(driver: webdriver.Chrome) -> int | None:
    """
    Try to extract total number of pages from the current search page.
    Returns None if unable to determine.
    """
    next_data = _extract_next_data(driver)
    if next_data:
        try:
            pagination = (
                next_data.get("props", {})
                .get("pageProps", {})
                .get("data", {})
                .get("searchAds", {})
                .get("pagination", {})
            )
            return pagination.get("totalPages")
        except (AttributeError, TypeError):
            pass

    # Fallback: try to find pagination info in the DOM
    try:
        counter = driver.find_element(
            By.CSS_SELECTOR, '[data-sentry-component="ItemsCounter"]'
        )
        text = counter.text  # e.g. "1-36 ogłoszeń z 147681"
        match = re.search(r"z\s+([\d\s]+)", text)
        if match:
            total = int(match.group(1).replace(" ", ""))
            return (total + 35) // 36  # ceil division
    except (NoSuchElementException, ValueError):
        pass

    return None
