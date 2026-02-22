from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time


class Scraper:
    def __init__(self, remote_debugging_port):
        chrome_options = Options()
        chrome_options.add_argument("--headless")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        )
        chrome_options.add_argument(f"--remote-debugging-port={remote_debugging_port}")
        self.driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()), options=chrome_options
        )

    def get_property_urls(self, url):
        self.driver.get(url)
        time.sleep(10)
        try:
            # Wait for the cookie acceptance button and click it
            WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.ID, "onetrust-accept-btn-handler"))
            ).click()
        except Exception as e:
            print(f"Could not find or click cookie button: {e}")

        time.sleep(5)

        # This is a placeholder selector. It needs to be adjusted for otodom's actual structure
        WebDriverWait(self.driver, 20).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "a"))
        )
        property_links = self.driver.find_elements(
            By.CSS_SELECTOR, "a[data-cy='listing-item-link']"
        )
        return [link.get_attribute("href") for link in property_links]

    def get_property_details(self, url):
        self.driver.get(url)
        try:
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "div[data-cy='adPageAdDescription']")
                )
            )
            description = self.driver.find_element(
                By.CSS_SELECTOR, "div[data-cy='adPageAdDescription']"
            ).text
        except:
            description = "Could not find description."

        # This is a placeholder selector.
        image_urls = []
        images = self.driver.find_elements(By.CSS_SELECTOR, "img[src*='otodom']")
        for img in images:
            image_urls.append(img.get_attribute("src"))

        return {"description": description, "image_urls": image_urls}

    def close(self):
        self.driver.quit()
