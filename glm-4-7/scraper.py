import time
import re
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
import logging


class OtodomScraper:
    def __init__(self, config: dict, logger: logging.Logger):
        self.config = config
        self.logger = logger

        self.otodom_config = config.get("otodom", {})
        self.base_url = self.otodom_config.get("base_url", "https://www.otodom.pl")
        self.search_filters = self.otodom_config.get("search_filters", {})
        self.pagination_config = self.otodom_config.get("pagination", {})
        self.detail_page_config = self.otodom_config.get("detail_page", {})

        self.driver = None

    def set_driver(self, driver):
        self.driver = driver

    def build_search_url(self, page: int = 1) -> str:
        location = self.search_filters.get("location", "Warszawa")
        property_types = self.search_filters.get("property_types", ["dzialka", "dom"])
        min_area = self.search_filters.get("min_area", 500)
        max_price = self.search_filters.get("max_price", 2000000)
        has_building = self.search_filters.get("has_building", True)

        url = f"{self.base_url}/pl/wyniki/sprzedaz/dzialka"

        params = []
        params.append(f"[location]={location}")

        for ptype in property_types:
            if ptype == "dzialka":
                params.append("[type_1]=0")
            elif ptype == "dom":
                params.append("[type_1]=2")

        params.append(f"[filter_float_area:from]={min_area}")
        params.append(f"[filter_float_price:to]={max_price}")

        if page > 1:
            params.append(f"page={page}")

        query_string = "&".join(params)
        search_url = f"{url}?{query_string}"

        self.logger.info(f"Built search URL: {search_url}")
        return search_url

    def scrape_search_results(
        self, max_pages: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        if not self.driver:
            raise ValueError("Driver not set. Call set_driver() first.")

        if max_pages is None:
            max_pages = self.pagination_config.get("max_pages", 5)

        all_offers = []
        delay_between_pages = self.pagination_config.get("delay_between_pages", 2)

        self.logger.info(f"Starting search for {max_pages} pages")

        for page in range(1, max_pages + 1):
            self.logger.info(f"Scraping page {page}/{max_pages}")

            url = self.build_search_url(page)
            self.driver.get(url)

            time.sleep(2)

            page_offers = self._extract_offers_from_page()

            if not page_offers:
                self.logger.warning(
                    f"No offers found on page {page}, stopping pagination"
                )
                break

            all_offers.extend(page_offers)
            self.logger.info(
                f"Found {len(page_offers)} offers on page {page}, total so far: {len(all_offers)}"
            )

            if page < max_pages:
                time.sleep(delay_between_pages)

        self.logger.info(f"Search complete. Total offers found: {len(all_offers)}")
        return all_offers

    def _extract_offers_from_page(self) -> List[Dict[str, Any]]:
        offers = []

        try:
            page_source = self.driver.page_source
            soup = BeautifulSoup(page_source, "lxml")

            offer_elements = soup.find_all(
                "article", {"data-cy": re.compile("listing-item")}
            )

            if not offer_elements:
                self.logger.warning("No offer elements found on page")
                offer_elements = soup.find_all("a", {"data-cy": "listing-item-link"})
                if offer_elements:
                    self.logger.info(
                        f"Found {len(offer_elements)} offer links instead of articles"
                    )
                    for elem in offer_elements:
                        href = elem.get("href", "")
                        offer_id = self._extract_offer_id(href)
                        if offer_id:
                            offers.append(
                                {
                                    "id": offer_id,
                                    "url": self._normalize_url(href),
                                    "title": elem.get("title", ""),
                                    "scraped_from_page": True,
                                }
                            )
            else:
                self.logger.info(f"Found {len(offer_elements)} offer elements")

                for elem in offer_elements:
                    offer = self._parse_offer_element(elem)
                    if offer:
                        offers.append(offer)

        except Exception as e:
            self.logger.error(f"Error extracting offers from page: {e}")

        return offers

    def _parse_offer_element(self, element) -> Optional[Dict[str, Any]]:
        try:
            link_element = element.find("a", {"data-cy": "listing-item-link"})
            if not link_element:
                return None

            href = link_element.get("href", "")
            offer_id = self._extract_offer_id(href)

            if not offer_id:
                return None

            title_element = element.find("p", {"data-cy": "listing-item-title"})
            title = title_element.get_text(strip=True) if title_element else ""

            price_element = element.find("span", {"data-cy": "listing-item-price"})
            price = price_element.get_text(strip=True) if price_element else ""

            location_element = element.find("p", {"data-cy": "listing-item-address"})
            location = location_element.get_text(strip=True) if location_element else ""

            area_element = element.find(
                "li", {"data-cy": "listing-item-parameters-area"}
            )
            area = area_element.get_text(strip=True) if area_element else ""

            return {
                "id": offer_id,
                "url": self._normalize_url(href),
                "title": title,
                "price": price,
                "location": location,
                "area": area,
                "scraped_from_page": True,
            }

        except Exception as e:
            self.logger.error(f"Error parsing offer element: {e}")
            return None

    def scrape_offer_details(self, offer_url: str) -> Dict[str, Any]:
        if not self.driver:
            raise ValueError("Driver not set. Call set_driver() first.")

        offer_id = self._extract_offer_id(offer_url)
        self.logger.info(f"Scraping details for offer {offer_id}")

        self.driver.get(offer_url)

        timeout = self.detail_page_config.get("timeout", 30)
        time.sleep(2)

        try:
            page_source = self.driver.page_source
            soup = BeautifulSoup(page_source, "lxml")

            offer_data = {
                "id": offer_id,
                "url": offer_url,
                "title": self._extract_title(soup),
                "price": self._extract_price(soup),
                "location": self._extract_location(soup),
                "description": self._extract_description(soup),
                "details": self._extract_details(soup),
                "area": self._extract_area_from_details(soup),
                "land_area": self._extract_land_area_from_details(soup),
                "images": self._extract_image_urls(soup),
                "seller": self._extract_seller_info(soup),
                "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }

            self.logger.info(f"Successfully scraped offer {offer_id}")
            return offer_data

        except Exception as e:
            self.logger.error(f"Error scraping offer details for {offer_id}: {e}")
            raise

    def _extract_title(self, soup: BeautifulSoup) -> str:
        try:
            title_elem = soup.find("h1", {"data-cy": "ad-title"})
            return title_elem.get_text(strip=True) if title_elem else ""
        except:
            return ""

    def _extract_price(self, soup: BeautifulSoup) -> str:
        try:
            price_elem = soup.find(
                "strong", {"aria-label": re.compile("Cena", re.IGNORECASE)}
            )
            return price_elem.get_text(strip=True) if price_elem else ""
        except:
            return ""

    def _extract_location(self, soup: BeautifulSoup) -> str:
        try:
            location_elem = soup.find(
                "a", {"aria-label": re.compile("Lokalizacja", re.IGNORECASE)}
            )
            return location_elem.get_text(strip=True) if location_elem else ""
        except:
            return ""

    def _extract_description(self, soup: BeautifulSoup) -> str:
        try:
            desc_elem = soup.find("div", {"data-cy": "ad-description"})
            return desc_elem.get_text(strip=True) if desc_elem else ""
        except:
            return ""

    def _extract_details(self, soup: BeautifulSoup) -> Dict[str, str]:
        details = {}
        try:
            details_section = soup.find("div", {"data-cy": "ad-details"})
            if details_section:
                rows = details_section.find_all("li", {"role": "definition"})
                for row in rows:
                    key_elem = row.find("span", {"aria-label": True})
                    value_elem = row.find("div")
                    if key_elem and value_elem:
                        key = key_elem.get("aria-label", "").strip(":")
                        value = value_elem.get_text(strip=True)
                        details[key] = value
        except Exception as e:
            self.logger.debug(f"Error extracting details: {e}")

        return details

    def _extract_area_from_details(self, soup: BeautifulSoup) -> str:
        try:
            details = self._extract_details(soup)
            for key, value in details.items():
                if "powierzchnia" in key.lower() and "m²" in value:
                    return value
        except:
            pass
        return ""

    def _extract_land_area_from_details(self, soup: BeautifulSoup) -> str:
        try:
            details = self._extract_details(soup)
            for key, value in details.items():
                if "działka" in key.lower() and "m²" in value:
                    return value
        except:
            pass
        return ""

    def _extract_image_urls(self, soup: BeautifulSoup) -> List[str]:
        images = []
        try:
            gallery = soup.find("div", {"data-cy": "ad-gallery"})
            if gallery:
                img_elements = gallery.find_all("img")
                for img in img_elements:
                    src = img.get("src", "")
                    if src and "otodom" in src and "image" in src:
                        images.append(src)
        except Exception as e:
            self.logger.debug(f"Error extracting images: {e}")

        return list(set(images))

    def _extract_seller_info(self, soup: BeautifulSoup) -> Dict[str, str]:
        seller = {}
        try:
            seller_section = soup.find("div", {"data-cy": "ad-contact-bar"})
            if seller_section:
                name_elem = seller_section.find("p", {"data-cy": "ad-contact-name"})
                seller["name"] = name_elem.get_text(strip=True) if name_elem else ""
        except Exception as e:
            self.logger.debug(f"Error extracting seller info: {e}")

        return seller

    def _extract_offer_id(self, url: str) -> Optional[str]:
        match = re.search(r"/oferta/([^/?]+)", url)
        if match:
            return match.group(1)
        return None

    def _normalize_url(self, url: str) -> str:
        if url.startswith("http"):
            return url
        if url.startswith("/"):
            return f"{self.base_url}{url}"
        return f"{self.base_url}/{url}"
