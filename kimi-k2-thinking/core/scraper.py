"""
Selenium-based browser automation for OTODOM
"""

import logging
import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from typing import List, Optional
import re

from config import config


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class OtoDOMScraper:
    def __init__(self):
        self.driver = self._setup_driver()
        self.wait = WebDriverWait(self.driver, config.search_config["wait_timeout"])

    def _setup_driver(self):
        options = Options()

        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)

        remote_debugging_port = config.selenium_debug_port
        options.add_argument(f"--remote-debugging-port={remote_debugging_port}")

        options.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )

        try:
            driver = webdriver.Chrome(options=options)
            logger.info(
                f"Chrome driver initialized with remote debugging on port {remote_debugging_port}"
            )
            return driver
        except Exception as e:
            logger.error(f"Failed to initialize Chrome driver: {e}")
            raise

    def login(self, username: str, password: str):
        """Login to OTODOM if required"""
        try:
            self.driver.get(f"{config.otodom_base_url}/pl")
            time.sleep(2)

            try:
                login_button = self.wait.until(
                    EC.element_to_be_clickable(
                        (By.CSS_SELECTOR, '[data-cy="header-sign-in-button"]')
                    )
                )
                login_button.click()
                time.sleep(2)

                email_input = self.wait.until(
                    EC.presence_of_element_located((By.NAME, "email"))
                )
                password_input = self.driver.find_element(By.NAME, "password")

                email_input.send_keys(username)
                password_input.send_keys(password)

                submit_button = self.driver.find_element(
                    By.CSS_SELECTOR, 'button[type="submit"]'
                )
                submit_button.click()

                logger.info("Login successful")
                time.sleep(3)
            except TimeoutException:
                logger.info("Login not required or already logged in")
        except Exception as e:
            logger.warning(f"Login attempt failed: {e}")

    def build_search_url(self, criteria, page: int = 1) -> str:
        """Build OTODOM search URL based on criteria"""
        base_url = f"{config.otodom_base_url}/pl/wyniki/sprzedaz"

        category_mapping = {"houses": "dom", "plots": "dzialka"}

        valid_categories = [
            cat for cat in criteria.categories if cat in category_mapping
        ]
        if not valid_categories:
            valid_categories = ["dom"]

        category_path = category_mapping.get(valid_categories[0], "wszystkie")

        url = (
            f"{base_url}/{category_path}/{criteria.location.lower().replace(' ', '-')}"
        )

        params = []
        if criteria.price_min:
            params.append(f"priceMin={criteria.price_min}")
        if criteria.price_max:
            params.append(f"priceMax={criteria.price_max}")
        if criteria.land_min_m2:
            params.append(f"areaMin={criteria.land_min_m2}")

        if params:
            url += "?" + "&".join(params)

        if page > 1:
            sep = "&" if "?" in url else "?"
            url += f"{sep}page={page}"

        return url

    def scroll_to_bottom(self):
        """Scroll to bottom of page to load all content"""
        last_height = self.driver.execute_script("return document.body.scrollHeight")

        while True:
            self.driver.execute_script(
                "window.scrollTo(0, document.body.scrollHeight);"
            )
            time.sleep(config.search_config["scroll_delay"])

            new_height = self.driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height

    def get_listing_urls(self, criteria, max_pages: int = 5) -> List[str]:
        """Extract listing URLs from search results"""
        all_urls = []
        page = 1

        while page <= max_pages:
            try:
                search_url = self.build_search_url(criteria, page)
                logger.info(f"Scraping page {page}: {search_url}")

                self.driver.get(search_url)
                time.sleep(3)

                self.scroll_to_bottom()

                listing_elements = self.driver.find_elements(
                    By.CSS_SELECTOR,
                    '[data-cy="listing-item"] a, a[data-cy="listing-item-link"]',
                )

                page_urls = []
                for element in listing_elements:
                    href = element.get_attribute("href")
                    if href and "/oferta/" in href and href not in page_urls:
                        page_urls.append(href)

                logger.info(f"Found {len(page_urls)} listings on page {page}")
                all_urls.extend(page_urls)

                page += 1
                time.sleep(2)

            except Exception as e:
                logger.error(f"Error on page {page}: {e}")
                break

        unique_urls = list(set(all_urls))
        logger.info(f"Total unique listings found: {len(unique_urls)}")
        return unique_urls

    def extract_offer_id(self, url: str) -> str:
        """Extract offer ID from URL"""
        match = re.search(r"/oferta/([a-zA-Z0-9-]+)", url)
        if match:
            return match.group(1)

        parts = url.strip("/").split("/")
        return parts[-1] if parts else "unknown"

    def extract_listing_details(self, url: str) -> dict:
        """Extract details from a single listing"""
        logger.info(f"Extracting details from: {url}")

        self.driver.get(url)
        time.sleep(3)

        details = {
            "url": url,
            "title": "",
            "price": "",
            "location": "",
            "description": "",
            "images": [],
            "land_size": "",
            "building_size": "",
        }

        try:
            try:
                title_elem = self.wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "h1, h2"))
                )
                details["title"] = title_elem.text.strip()
            except:
                details["title"] = self.extract_offer_id(url)

            try:
                price_elem = self.driver.find_element(
                    By.CSS_SELECTOR, '[data-cy="adPageHeaderPrice"], .css-1vr19rh'
                )
                details["price"] = price_elem.text.strip()
            except:
                pass

            try:
                location_elem = self.driver.find_element(
                    By.CSS_SELECTOR, '[data-cy="adPageLocation"], .css-1rd1y7q'
                )
                details["location"] = location_elem.text.strip()
            except:
                pass

            try:
                desc_elems = self.driver.find_elements(
                    By.CSS_SELECTOR,
                    '[data-cy="adDescription"], [data-testid="ad.description"]',
                )
                if desc_elems:
                    details["description"] = desc_elems[0].text.strip()
            except:
                pass

            image_elements = self.driver.find_elements(
                By.CSS_SELECTOR, 'img[src*=".jpg"], img[src*=".jpeg"], img[src*=".png"]'
            )

            for i, img_elem in enumerate(image_elements[:20]):
                src = img_elem.get_attribute("src")
                if src:
                    details["images"].append(f"{src.split('?')[0]}")

            details["images"] = list(set(details["images"]))

            try:
                param_elements = self.driver.find_elements(
                    By.CSS_SELECTOR, '[data-testid="table-value"]'
                )
            except:
                pass

        except Exception as e:
            logger.error(f"Error extracting details from {url}: {e}")

        return details

    def quit(self):
        """Close the browser"""
        if self.driver:
            self.driver.quit()
            logger.info("Browser closed")
