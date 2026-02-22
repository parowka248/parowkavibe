"""
Image downloader and file manager
"""

import os
import json
import requests
from pathlib import Path
from typing import List
from models.property import PropertyListing, PropertyImage
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PropertyDownloader:
    def __init__(self, base_results_dir: str = "results"):
        self.base_results_dir = Path(base_results_dir)
        self.base_results_dir.mkdir(exist_ok=True)
        self.processed_ids_file = Path("processed_ids.json")

    def load_processed_ids(self) -> set:
        """Load set of already processed offer IDs"""
        if self.processed_ids_file.exists():
            try:
                with open(self.processed_ids_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return set(data.get("processed_ids", []))
            except Exception as e:
                logger.error(f"Error loading processed IDs: {e}")
        return set()

    def save_processed_id(self, offer_id: str):
        """Save processed offer ID"""
        processed_ids = self.load_processed_ids()
        processed_ids.add(offer_id)

        try:
            with open(self.processed_ids_file, "w", encoding="utf-8") as f:
                json.dump({"processed_ids": list(processed_ids)}, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving processed ID: {e}")

    def is_already_processed(self, offer_id: str) -> bool:
        """Check if offer was already processed"""
        return offer_id in self.load_processed_ids()

    def create_property_folder(self, listing: PropertyListing) -> Path:
        """Create folder for property data"""
        folder_name = listing.get_folder_name()
        folder_path = self.base_results_dir / folder_name
        folder_path.mkdir(exist_ok=True)
        return folder_path

    def save_metadata(self, listing: PropertyListing, folder_path: Path):
        """Save property metadata and scoring"""
        metadata_file = folder_path / "opis-metadane-i-ocena.json"

        try:
            with open(metadata_file, "w", encoding="utf-8") as f:
                json.dump(listing.to_dict(), f, ensure_ascii=False, indent=2)
            logger.info(f"Metadata saved to {metadata_file}")
        except Exception as e:
            logger.error(f"Error saving metadata: {e}")

    def download_image(self, img_url: str, folder_path: Path, filename: str) -> bool:
        """Download single image"""
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }

            response = requests.get(img_url, headers=headers, timeout=30)
            response.raise_for_status()

            file_path = folder_path / filename
            with open(file_path, "wb") as f:
                f.write(response.content)

            file_size = file_path.stat().st_size
            if file_size > 10 * 1024:
                logger.info(f"Downloaded: {filename}")
                return True
            else:
                file_path.unlink()
                return False

        except Exception as e:
            logger.warning(f"Failed to download {img_url}: {e}")
            return False

    def download_property_images(self, listing: PropertyListing, folder_path: Path):
        """Download all images for a property"""
        downloaded_count = 0

        if not listing.images:
            logger.info("No images to download")
            return

        for i, img_obj in enumerate(listing.images[:20]):
            if not img_obj or not img_obj.url:
                continue

            ext = ".jpg"
            if ".png" in img_obj.url:
                ext = ".png"
            elif ".jpeg" in img_obj.url:
                ext = ".jpeg"

            filename = f"zdjecie_{i + 1:02d}{ext}"

            if self.download_image(img_obj.url, folder_path, filename):
                downloaded_count += 1

        logger.info(f"Downloaded {downloaded_count}/{len(listing.images)} images")

    def process_listing(self, listing: PropertyListing):
        """Complete processing of a listing"""
        if self.is_already_processed(listing.id):
            logger.info(f"Skipping already processed listing: {listing.id}")
            return False

        try:
            folder_path = self.create_property_folder(listing)
            self.save_metadata(listing, folder_path)
            self.download_property_images(listing, folder_path)
            self.save_processed_id(listing.id)

            logger.info(f"Successfully processed listing: {listing.title}")
            return True

        except Exception as e:
            logger.error(f"Error processing listing {listing.id}: {e}")
            return False
