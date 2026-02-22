import json
import os
import re
from typing import Dict, List, Set, Any
import logging


class StorageManager:
    def __init__(self, config: dict, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.storage_config = config.get("storage", {})
        self.results_dir = self.storage_config.get("results_dir", "results")
        self.processed_ids_file = self.storage_config.get(
            "processed_ids_file", "processed_ids.json"
        )
        self.max_folder_name_length = self.storage_config.get(
            "max_folder_name_length", 100
        )
        self.processed_ids: Set[str] = set()

        self._init_storage()
        self._load_processed_ids()

    def _init_storage(self):
        os.makedirs(self.results_dir, exist_ok=True)
        self.logger.info(
            f"Storage initialized with results directory: {self.results_dir}"
        )

    def _load_processed_ids(self):
        if os.path.exists(self.processed_ids_file):
            try:
                with open(self.processed_ids_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.processed_ids = set(data.get("processed_ids", []))
                self.logger.info(
                    f"Loaded {len(self.processed_ids)} processed IDs from {self.processed_ids_file}"
                )
            except Exception as e:
                self.logger.error(f"Failed to load processed IDs: {e}")
                self.processed_ids = set()
        else:
            self.logger.info("No processed IDs file found, starting fresh")
            self.processed_ids = set()

    def _save_processed_ids(self):
        try:
            data = {"processed_ids": sorted(list(self.processed_ids))}
            with open(self.processed_ids_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self.logger.debug(f"Saved {len(self.processed_ids)} processed IDs")
        except Exception as e:
            self.logger.error(f"Failed to save processed IDs: {e}")

    def is_processed(self, offer_id: str) -> bool:
        return offer_id in self.processed_ids

    def mark_processed(self, offer_id: str):
        if offer_id not in self.processed_ids:
            self.processed_ids.add(offer_id)
            self._save_processed_ids()
            self.logger.info(f"Marked offer {offer_id} as processed")

    def sanitize_folder_name(self, name: str) -> str:
        sanitized = re.sub(r'[<>:"/\\|?*]', "", name)
        sanitized = re.sub(r"[\s\n\r\t]+", " ", sanitized).strip()
        sanitized = sanitized[: self.max_folder_name_length]
        return sanitized

    def create_offer_folder(self, offer_id: str, title: str) -> str:
        safe_title = self.sanitize_folder_name(title)
        folder_name = f"{offer_id}-{safe_title}"
        folder_path = os.path.join(self.results_dir, folder_name)

        os.makedirs(folder_path, exist_ok=True)
        self.logger.info(f"Created offer folder: {folder_path}")
        return folder_path

    def save_offer_data(self, folder_path: str, offer_data: Dict[str, Any]):
        json_path = os.path.join(folder_path, "opis-metadane-i-ocena.json")
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(offer_data, f, indent=2, ensure_ascii=False)
            self.logger.info(f"Saved offer data to: {json_path}")
        except Exception as e:
            self.logger.error(f"Failed to save offer data: {e}")
            raise

    def get_existing_offers(self) -> Dict[str, str]:
        offers = {}
        if os.path.exists(self.results_dir):
            for folder_name in os.listdir(self.results_dir):
                folder_path = os.path.join(self.results_dir, folder_name)
                if os.path.isdir(folder_path):
                    parts = folder_name.split("-", 1)
                    if len(parts) == 2:
                        offer_id = parts[0]
                        offers[offer_id] = folder_path
        return offers

    def get_new_offers(self, all_offers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        new_offers = []
        for offer in all_offers:
            offer_id = offer.get("id")
            if offer_id and not self.is_processed(offer_id):
                new_offers.append(offer)

        self.logger.info(
            f"Found {len(new_offers)} new offers out of {len(all_offers)} total"
        )
        return new_offers

    def offer_exists_locally(self, offer_id: str) -> bool:
        existing_offers = self.get_existing_offers()
        return offer_id in existing_offers

    def cleanup_empty_folders(self):
        if os.path.exists(self.results_dir):
            for folder_name in os.listdir(self.results_dir):
                folder_path = os.path.join(self.results_dir, folder_name)
                if os.path.isdir(folder_path):
                    try:
                        if not os.listdir(folder_path):
                            os.rmdir(folder_path)
                            self.logger.info(f"Removed empty folder: {folder_path}")
                    except Exception as e:
                        self.logger.warning(
                            f"Could not remove folder {folder_path}: {e}"
                        )
