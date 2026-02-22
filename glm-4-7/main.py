import yaml
import time
import sys
from pathlib import Path
from typing import Dict, List, Any

from logger import get_logger
from browser import BrowserManager
from storage import StorageManager
from downloader import ImageDownloader
from llm_ranker import LLMRanker
from scraper import OtodomScraper


class OtodomPropertySearcher:
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = config_path
        self.config = self._load_config()
        self.logger = get_logger("OtodomSearcher", self.config)

        self.browser_manager = None
        self.driver = None
        self.storage_manager = None
        self.image_downloader = None
        self.llm_ranker = None
        self.scraper = None

        self._initialize_components()

    def _load_config(self) -> Dict[str, Any]:
        config_file = Path(self.config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        with open(config_file, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _initialize_components(self):
        self.logger.info("Initializing components...")

        self.storage_manager = StorageManager(self.config, self.logger)
        self.image_downloader = ImageDownloader(self.config, self.logger)
        self.llm_ranker = LLMRanker(self.config, self.logger)
        self.browser_manager = BrowserManager(self.config, self.logger)
        self.scraper = OtodomScraper(self.config, self.logger)

        self.logger.info("All components initialized")

    def run(self):
        self.logger.info("Starting Otodom property search")

        try:
            with self.browser_manager.setup_driver() as driver:
                self.driver = driver
                self.scraper.set_driver(driver)

                self._execute_search()

        except KeyboardInterrupt:
            self.logger.info("Search interrupted by user")
        except Exception as e:
            self.logger.error(f"Search failed with error: {e}", exc_info=True)
            raise
        finally:
            self.logger.info("Search completed")

    def _execute_search(self):
        max_pages = (
            self.config.get("otodom", {}).get("pagination", {}).get("max_pages", 5)
        )

        self.logger.info(f"Searching for offers across {max_pages} pages")

        all_offers = self.scraper.scrape_search_results(max_pages)

        if not all_offers:
            self.logger.warning("No offers found")
            return

        self.logger.info(f"Found {len(all_offers)} total offers")

        new_offers = self.storage_manager.get_new_offers(all_offers)

        if not new_offers:
            self.logger.info("No new offers to process")
            return

        self.logger.info(f"Processing {len(new_offers)} new offers")

        processed_count = 0
        for idx, offer in enumerate(new_offers, 1):
            try:
                self.logger.info(
                    f"Processing offer {idx}/{len(new_offers)}: {offer.get('id', 'unknown')}"
                )

                offer_data = self._process_single_offer(offer)

                if offer_data:
                    processed_count += 1
                    self.storage_manager.mark_processed(offer.get("id"))

                delay = (
                    self.config.get("otodom", {})
                    .get("detail_page", {})
                    .get("delay_between_offers", 1)
                )
                if idx < len(new_offers):
                    time.sleep(delay)

            except Exception as e:
                self.logger.error(
                    f"Failed to process offer {offer.get('id', 'unknown')}: {e}"
                )
                continue

        self.logger.info(
            f"Successfully processed {processed_count}/{len(new_offers)} new offers"
        )

    def _process_single_offer(self, offer: Dict[str, Any]) -> Dict[str, Any]:
        offer_url = offer.get("url")
        if not offer_url:
            self.logger.warning("Offer has no URL, skipping")
            return None

        offer_id = offer.get("id")
        self.logger.info(f"Fetching details for offer {offer_id}")

        offer_details = self.scraper.scrape_offer_details(offer_url)

        if not offer_details:
            self.logger.warning(f"Failed to get details for offer {offer_id}")
            return None

        self.logger.info(f"Ranking offer {offer_id} with LLM")
        ranking = self.llm_ranker.rank_offer(offer_details)
        offer_details["ranking"] = ranking

        self.logger.info(f"Creating folder for offer {offer_id}")
        folder_path = self.storage_manager.create_offer_folder(
            offer_id, offer_details.get("title", "")
        )

        image_urls = offer_details.get("images", [])
        if image_urls:
            self.logger.info(
                f"Downloading {len(image_urls)} images for offer {offer_id}"
            )
            downloaded_images = self.image_downloader.download_images(
                image_urls, folder_path
            )
            offer_details["downloaded_images"] = downloaded_images
        else:
            self.logger.warning(f"No images found for offer {offer_id}")
            offer_details["downloaded_images"] = []

        self.logger.info(f"Saving offer data for {offer_id}")
        self.storage_manager.save_offer_data(folder_path, offer_details)

        self.logger.info(
            f"Offer {offer_id} processed successfully (score: {ranking.get('score', 'N/A')})"
        )

        return offer_details

    def cleanup(self):
        if self.browser_manager:
            self.browser_manager.close()


def main():
    config_path = "config.yaml"

    if len(sys.argv) > 1:
        config_path = sys.argv[1]

    print(f"Starting Otodom Property Searcher with config: {config_path}")

    try:
        searcher = OtodomPropertySearcher(config_path)
        searcher.run()
        print("Search completed successfully")
        return 0
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("Please ensure config.yaml exists in the current directory")
        return 1
    except Exception as e:
        print(f"Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
