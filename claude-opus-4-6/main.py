#!/usr/bin/env python3
"""
Otodom Property Search & Scoring Tool
======================================
Searches otodom.pl for properties matching configured criteria,
visits each listing, scores it with an LLM, and saves results
with images to a local folder structure.

Usage:
    python main.py                  # Run with default config.yaml
    python main.py -c myconfig.yaml # Run with custom config file
    python main.py --dry-run        # List what would be processed, don't score/download
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

import yaml

from models import SearchConfig
from scraper import init_driver, get_listings, get_listing_details
from scorer import create_client, score_listing
from storage import (
    get_results_dir,
    is_processed,
    mark_processed,
    save_listing,
    load_processed_ids,
)

logger = logging.getLogger("otodom")


# ---------------------------------------------------------------------------
# Configuration loading
# ---------------------------------------------------------------------------


def load_config(config_path: str) -> dict[str, Any]:
    """Load and validate the YAML configuration file."""
    path = Path(config_path)
    if not path.exists():
        logger.error("Config file not found: %s", config_path)
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if not config:
        logger.error("Config file is empty: %s", config_path)
        sys.exit(1)

    # Override API key from environment if set
    env_key = os.environ.get("OPENROUTER_API_KEY")
    if env_key:
        config["openrouter_api_key"] = env_key

    # Validate required fields
    if not config.get("openrouter_api_key"):
        logger.error(
            "OpenRouter API key not configured. Set it in config.yaml "
            "or via OPENROUTER_API_KEY environment variable."
        )
        sys.exit(1)

    if not config.get("searches"):
        logger.error("No searches defined in config")
        sys.exit(1)

    return config


def build_search_configs(config: dict[str, Any]) -> list[SearchConfig]:
    """Build SearchConfig objects from the raw config dict."""
    searches = []
    for s in config.get("searches", []):
        searches.append(
            SearchConfig(
                type=s.get("type", "dzialka"),
                location=s.get("location", "mazowieckie/warszawa"),
                distance_radius=s.get("distance_radius", 50),
                price_min=s.get("price_min"),
                price_max=s.get("price_max", 500000),
                area_min=s.get("area_min"),
                area_max=s.get("area_max"),
                extra_params=s.get("extra_params", {}),
            )
        )
    return searches


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------


def setup_logging(verbose: bool = False) -> None:
    """Configure logging with console output."""
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(levelname)-7s] %(name)s: %(message)s"
    datefmt = "%H:%M:%S"

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter(fmt, datefmt=datefmt))

    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(handler)

    # Quiet noisy libraries
    logging.getLogger("selenium").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------


def run(config: dict[str, Any], dry_run: bool = False) -> None:
    """Execute the full search-scrape-score-save pipeline."""
    results_dir = get_results_dir(config.get("results_dir", "./results"))
    searches = build_search_configs(config)
    pages_per_search = config.get("pages_per_search", 2)
    page_delay = config.get("page_delay_seconds", 2)
    search_delay = config.get("search_delay_seconds", 3)
    scoring_criteria = config.get("scoring_criteria", "")
    model = config.get("openrouter_model", "anthropic/claude-sonnet-4")

    # Stats
    total_found = 0
    total_new = 0
    total_scored = 0
    total_skipped = 0
    total_errors = 0

    # Initialize browser
    logger.info("=" * 60)
    logger.info("Otodom Property Search — starting")
    logger.info("=" * 60)

    driver = None
    llm_client = None

    try:
        driver = init_driver(
            headless=config.get("headless", True),
            remote_debug_port=config.get("chrome_remote_debug_port", 9222),
            extra_args=config.get("chrome_extra_args"),
        )

        if not dry_run:
            llm_client = create_client(config["openrouter_api_key"])

        # Load already-processed IDs once (we'll reload per-check for safety)
        processed_cache = load_processed_ids(results_dir)
        logger.info("Already processed: %d listings", len(processed_cache))

        for search_idx, search_cfg in enumerate(searches, start=1):
            logger.info("-" * 50)
            logger.info(
                "Search %d/%d: type=%s, location=%s, radius=%dkm, price_max=%s",
                search_idx,
                len(searches),
                search_cfg.type,
                search_cfg.location,
                search_cfg.distance_radius,
                search_cfg.price_max,
            )

            for page_num in range(1, pages_per_search + 1):
                search_url = search_cfg.to_otodom_url(page=page_num)
                logger.info("Page %d/%d: %s", page_num, pages_per_search, search_url)

                listings = get_listings(driver, search_url)
                total_found += len(listings)
                logger.info("Found %d listings on this page", len(listings))

                if not listings:
                    logger.warning("No listings found, moving to next search")
                    break

                for listing_idx, listing in enumerate(listings, start=1):
                    # Check if already processed
                    if listing.id in processed_cache or is_processed(
                        listing.id, results_dir
                    ):
                        logger.debug(
                            "  [%d/%d] SKIP (already processed): %s",
                            listing_idx,
                            len(listings),
                            listing.title[:50],
                        )
                        total_skipped += 1
                        continue

                    total_new += 1
                    logger.info(
                        "  [%d/%d] NEW: %s | %s | %s PLN",
                        listing_idx,
                        len(listings),
                        listing.title[:50],
                        listing.location,
                        listing.price,
                    )

                    if dry_run:
                        logger.info("    (dry run — skipping detail fetch & scoring)")
                        continue

                    # Fetch detail page
                    time.sleep(page_delay)
                    details = get_listing_details(driver, listing.url)

                    if not details:
                        logger.error("    Failed to get details for: %s", listing.url)
                        total_errors += 1
                        continue

                    # Score with LLM
                    score = score_listing(
                        details=details,
                        criteria=scoring_criteria,
                        client=llm_client,
                        model=model,
                    )

                    # Save everything
                    offer_dir = save_listing(details, score, results_dir)
                    mark_processed(details.id, details.title, results_dir)
                    processed_cache[details.id] = True  # update local cache

                    total_scored += 1
                    logger.info(
                        "    SAVED -> %s (overall score: %d/10)",
                        offer_dir.name,
                        score.overall,
                    )

                # Delay between pages
                if page_num < pages_per_search:
                    logger.debug("Waiting %ds before next page...", search_delay)
                    time.sleep(search_delay)

            # Delay between searches
            if search_idx < len(searches):
                logger.debug("Waiting %ds before next search...", search_delay)
                time.sleep(search_delay)

    except KeyboardInterrupt:
        logger.info("\nInterrupted by user — shutting down gracefully")
    except Exception as e:
        logger.error("Unexpected error: %s", e, exc_info=True)
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass

    # Print summary
    logger.info("=" * 60)
    logger.info("SUMMARY")
    logger.info("=" * 60)
    logger.info("  Total listings found:    %d", total_found)
    logger.info("  Already processed:       %d", total_skipped)
    logger.info("  New listings:            %d", total_new)
    logger.info("  Successfully scored:     %d", total_scored)
    logger.info("  Errors:                  %d", total_errors)
    logger.info("  Results saved to:        %s", results_dir.resolve())
    logger.info("=" * 60)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Otodom Property Search & Scoring Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
  python main.py                      # Run with default config.yaml
  python main.py -c myconfig.yaml     # Use a custom config file
  python main.py --dry-run            # Preview what would be processed
  python main.py -v                   # Verbose/debug logging

Environment variables:
  OPENROUTER_API_KEY    Override the API key from config
""",
    )
    parser.add_argument(
        "-c",
        "--config",
        default="config.yaml",
        help="Path to YAML config file (default: config.yaml)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List new listings without scoring or downloading",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )

    args = parser.parse_args()

    setup_logging(verbose=args.verbose)
    config = load_config(args.config)
    run(config, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
