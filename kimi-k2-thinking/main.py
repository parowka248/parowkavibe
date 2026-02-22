"""
Main application entry point
"""

import os
import sys
import yaml
import logging
from pathlib import Path

from config import config
from models.property import SearchCriteria, PropertyListing
from core.scraper import OtoDOMScraper
from core.llm_ranker import LLMRanker
from core.downloader import PropertyDownloader

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def load_criteria():
    """Load search criteria from config"""
    return SearchCriteria.from_config(config.search_config)


def main():
    """Main execution flow"""
    logger.info("Starting Property Finder")

    try:
        scraper = OtoDOMScraper()
        ranker = LLMRanker()
        downloader = PropertyDownloader()

        criteria = load_criteria()
        logger.info(f"Search criteria loaded: {criteria.__dict__}")

        logger.info("Starting property search...")
        listing_urls = scraper.get_listing_urls(
            criteria, max_pages=config.search_config.get("max_pages", 5)
        )

        logger.info(f"Found {len(listing_urls)} total listings")

        new_listings_count = 0
        for i, url in enumerate(listing_urls, 1):
            try:
                offer_id = scraper.extract_offer_id(url)

                if downloader.is_already_processed(offer_id):
                    logger.info(
                        f"[{i}/{len(listing_urls)}] Skipping already processed: {url}"
                    )
                    continue

                logger.info(f"[{i}/{len(listing_urls)}] Processing: {url}")

                details = scraper.extract_listing_details(url)
                if not details.get("title"):
                    logger.warning(f"Failed to extract title for {url}, skipping")
                    continue

                score, reasoning = ranker.score_property(details)

                listing = PropertyListing(
                    id=offer_id,
                    title=details.get("title", ""),
                    url=url,
                    price=details.get("price"),
                    location=details.get("location"),
                    description=details.get("description"),
                    land_size=details.get("land_size"),
                    building_size=details.get("building_size"),
                    score=score,
                    match_reasoning=reasoning,
                )

                for img_url in details.get("images", []):
                    from models.property import PropertyImage

                    listing.images.append(PropertyImage(url=img_url, filename=""))

                if downloader.process_listing(listing):
                    new_listings_count += 1
                    logger.info(
                        f"Score: {score}/100 - {details.get('title', '')[:50]}..."
                    )

            except Exception as e:
                logger.error(f"Error processing listing {url}: {e}")
                continue

        logger.info(f"Completed! Processed {new_listings_count} new listings")

    except KeyboardInterrupt:
        logger.info("Execution interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)
    finally:
        try:
            scraper.quit()
        except:
            pass


if __name__ == "__main__":
    main()
