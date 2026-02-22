import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.firefox.service import Service as FirefoxService
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.firefox import GeckoDriverManager
from typing import Optional
import logging


class BrowserManager:
    def __init__(self, config: dict, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.driver: Optional[webdriver.Remote] = None

    def setup_driver(self) -> webdriver.Remote:
        selenium_config = self.config.get("selenium", {})
        driver_type = selenium_config.get("webdriver", "chrome").lower()
        headless = selenium_config.get("headless", True)
        debug_port = selenium_config.get("remote_debugging_port", 9222)
        timeout = selenium_config.get("timeout", 30)
        implicit_wait = selenium_config.get("implicit_wait", 10)
        window_size = selenium_config.get("window_size", "1920,1080")
        user_agent = selenium_config.get("user_agent")

        self.logger.info(
            f"Setting up {driver_type} driver (headless={headless}, debug_port={debug_port})"
        )

        if driver_type == "chrome":
            self.driver = self._setup_chrome(headless, debug_port, user_agent)
        elif driver_type == "firefox":
            self.driver = self._setup_firefox(headless, debug_port, user_agent)
        else:
            raise ValueError(f"Unsupported webdriver: {driver_type}")

        self.driver.set_page_load_timeout(timeout)
        self.driver.implicitly_wait(implicit_wait)

        if window_size:
            width, height = map(int, window_size.split(","))
            self.driver.set_window_size(width, height)

        self.logger.info("Driver setup complete")
        return self.driver

    def _setup_chrome(
        self, headless: bool, debug_port: int, user_agent: Optional[str]
    ) -> webdriver.Chrome:
        options = ChromeOptions()

        if headless:
            options.add_argument("--headless=new")

        options.add_argument(f"--remote-debugging-port={debug_port}")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)

        if user_agent:
            options.add_argument(f"--user-agent={user_agent}")

        options.add_argument("--disable-web-security")
        options.add_argument("--allow-running-insecure-content")

        service = ChromeService(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        return driver

    def _setup_firefox(
        self, headless: bool, debug_port: int, user_agent: Optional[str]
    ) -> webdriver.Firefox:
        options = FirefoxOptions()

        if headless:
            options.add_argument("--headless")

        options.add_argument(f"--remote-debugging-port={debug_port}")
        options.set_preference("devtools.debugger.remote-enabled", True)
        options.set_preference("devtools.chrome.enabled", True)
        options.set_preference("devtools.debugger.prompt-connection", False)

        if user_agent:
            options.set_preference("general.useragent.override", user_agent)

        service = FirefoxService(GeckoDriverManager().install())
        driver = webdriver.Firefox(service=service, options=options)

        return driver

    def navigate_to(self, url: str, wait_time: float = 1.0):
        self.logger.info(f"Navigating to: {url}")
        self.driver.get(url)
        time.sleep(wait_time)

    def close(self):
        if self.driver:
            self.logger.info("Closing browser driver")
            self.driver.quit()
            self.driver = None

    def __enter__(self):
        return self.setup_driver()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
