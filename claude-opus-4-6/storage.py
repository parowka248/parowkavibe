"""File I/O, deduplication tracking, and image downloads for otodom scraper."""

from __future__ import annotations

import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from models import ListingDetails, Score

logger = logging.getLogger(__name__)

PROCESSED_IDS_FILE = "processed_ids.json"
METADATA_FILE = "opis-metadane-i-ocena.json"


def _sanitize_dirname(name: str, max_length: int = 80) -> str:
    """Sanitize a string to be safe as a directory name."""
    # Replace problematic characters with hyphens
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", name)
    # Collapse multiple hyphens/spaces
    name = re.sub(r"[-\s]+", "-", name)
    # Strip leading/trailing hyphens and dots
    name = name.strip("-. ")
    # Truncate
    if len(name) > max_length:
        name = name[:max_length].rstrip("-")
    return name or "unnamed"


def get_results_dir(config_results_dir: str) -> Path:
    """Get and ensure the results directory exists."""
    results_dir = Path(config_results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    return results_dir


def load_processed_ids(results_dir: Path) -> dict[str, Any]:
    """Load the set of already-processed offer IDs with metadata."""
    path = results_dir / PROCESSED_IDS_FILE
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            logger.warning("Failed to load %s: %s — starting fresh", path, e)
    return {}


def save_processed_ids(results_dir: Path, processed: dict[str, Any]) -> None:
    """Persist the processed IDs tracking file."""
    path = results_dir / PROCESSED_IDS_FILE
    with open(path, "w", encoding="utf-8") as f:
        json.dump(processed, f, ensure_ascii=False, indent=2)


def is_processed(offer_id: str, results_dir: Path) -> bool:
    """Check whether an offer has already been processed."""
    processed = load_processed_ids(results_dir)
    return offer_id in processed


def mark_processed(offer_id: str, title: str, results_dir: Path) -> None:
    """Mark an offer as processed with timestamp."""
    processed = load_processed_ids(results_dir)
    processed[offer_id] = {
        "title": title,
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }
    save_processed_ids(results_dir, processed)


def _build_offer_dirname(offer_id: str, title: str) -> str:
    """Build the directory name for an offer: <id>-<sanitized_title>."""
    safe_title = _sanitize_dirname(title)
    return f"{offer_id}-{safe_title}"


def _download_image(url: str, dest_path: Path, timeout: int = 30) -> bool:
    """Download a single image. Returns True on success."""
    try:
        resp = requests.get(url, timeout=timeout, stream=True)
        resp.raise_for_status()

        with open(dest_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)

        logger.debug("Downloaded image: %s", dest_path.name)
        return True
    except Exception as e:
        logger.warning("Failed to download image %s: %s", url, e)
        return False


def _guess_extension(url: str) -> str:
    """Guess image file extension from URL."""
    # Strip query params
    clean = url.split("?")[0].split("#")[0]
    if "." in clean.split("/")[-1]:
        ext = clean.rsplit(".", 1)[-1].lower()
        if ext in ("jpg", "jpeg", "png", "webp", "gif", "bmp", "avif"):
            return f".{ext}"
    return ".jpg"  # default


def save_listing(
    details: ListingDetails,
    score: Score,
    results_dir: Path,
) -> Path:
    """
    Save a listing's metadata, score, and images to a dedicated folder.

    Returns the path to the offer's folder.
    """
    dirname = _build_offer_dirname(details.id, details.title)
    offer_dir = results_dir / dirname
    offer_dir.mkdir(parents=True, exist_ok=True)

    # --- Save metadata + score JSON ---
    metadata = {
        "id": details.id,
        "tytul": details.title,
        "url": details.url,
        "cena": details.price,
        "waluta": details.currency,
        "powierzchnia_m2": details.area,
        "powierzchnia_dzialki_m2": details.terrain_area,
        "lokalizacja": details.location,
        "wspolrzedne": details.location_coordinates,
        "opis": details.description,
        "cechy": details.characteristics,
        "udogodnienia": details.features,
        "typ_wlasciciela": details.owner_type,
        "nazwa_agencji": details.agency_name,
        "data_utworzenia": details.date_created,
        "data_modyfikacji": details.date_modified,
        "raw_target": details.raw_target,
        "liczba_zdjec": len(details.image_urls),
        "ocena": {
            "potencjal_warsztatowy": score.workshop_potential,
            "wielkosc_dzialki": score.land_size,
            "dostep_komunikacyjny": score.transport_access,
            "wartosc_cenowa": score.price_value,
            "istniejace_budynki": score.existing_buildings,
            "ocena_ogolna": score.overall,
            "uzasadnienie": score.reasoning,
        },
        "przetworzono": datetime.now(timezone.utc).isoformat(),
    }

    metadata_path = offer_dir / METADATA_FILE
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    logger.info("Saved metadata: %s", metadata_path)

    # --- Download images ---
    for idx, img_url in enumerate(details.image_urls, start=1):
        ext = _guess_extension(img_url)
        img_filename = f"zdjecie{idx}{ext}"
        img_path = offer_dir / img_filename

        if img_path.exists():
            logger.debug("Image already exists, skipping: %s", img_filename)
            continue

        _download_image(img_url, img_path)

        # Small delay between image downloads to be polite
        if idx < len(details.image_urls):
            time.sleep(0.2)

    return offer_dir
