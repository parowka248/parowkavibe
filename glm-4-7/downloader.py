import os
import time
import requests
from typing import List, Dict
import logging
from urllib.parse import urlparse


class ImageDownloader:
    def __init__(self, config: dict, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.downloader_config = config.get("downloader", {})
        self.timeout = self.downloader_config.get("timeout", 30)
        self.max_retries = self.downloader_config.get("max_retries", 3)
        self.delay = self.downloader_config.get("delay_between_downloads", 0.5)
        self.image_formats = self.downloader_config.get(
            "image_formats", [".jpg", ".jpeg", ".png", ".webp"]
        )

        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.config.get("selenium", {}).get(
                    "user_agent", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
                )
            }
        )

    def download_images(self, image_urls: List[str], folder_path: str) -> List[str]:
        if not image_urls:
            self.logger.warning("No image URLs provided")
            return []

        downloaded_files = []

        for idx, url in enumerate(image_urls, start=1):
            try:
                file_path = self._download_single_image(url, folder_path, idx)
                if file_path:
                    downloaded_files.append(file_path)
                    self.logger.info(
                        f"Downloaded image {idx}/{len(image_urls)}: {os.path.basename(file_path)}"
                    )

                if idx < len(image_urls):
                    time.sleep(self.delay)

            except Exception as e:
                self.logger.error(f"Failed to download image {idx} from {url}: {e}")

        self.logger.info(
            f"Successfully downloaded {len(downloaded_files)}/{len(image_urls)} images"
        )
        return downloaded_files

    def _download_single_image(self, url: str, folder_path: str, index: int) -> str:
        for attempt in range(self.max_retries):
            try:
                response = self.session.get(url, timeout=self.timeout, stream=True)
                response.raise_for_status()

                content_type = response.headers.get("content-type", "")
                ext = self._get_extension_from_url(
                    url
                ) or self._get_extension_from_content_type(content_type)

                if not ext:
                    ext = ".jpg"

                filename = f"zdjecie{index}{ext}"
                file_path = os.path.join(folder_path, filename)

                with open(file_path, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)

                return file_path

            except requests.exceptions.RequestException as e:
                self.logger.warning(
                    f"Attempt {attempt + 1}/{self.max_retries} failed for {url}: {e}"
                )
                if attempt < self.max_retries - 1:
                    time.sleep(1)
                else:
                    raise

        raise Exception(f"Failed to download image after {self.max_retries} attempts")

    def _get_extension_from_url(self, url: str) -> str:
        parsed = urlparse(url)
        path = parsed.path.lower()
        for ext in self.image_formats:
            if path.endswith(ext):
                return ext
        return ""

    def _get_extension_from_content_type(self, content_type: str) -> str:
        content_map = {
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "image/gif": ".gif",
        }
        return content_map.get(content_type.lower(), "")

    def get_image_info(self, url: str) -> Dict[str, any]:
        try:
            response = self.session.head(url, timeout=self.timeout)
            size = int(response.headers.get("content-length", 0))
            content_type = response.headers.get("content-type", "")
            return {
                "url": url,
                "size_bytes": size,
                "size_mb": round(size / (1024 * 1024), 2) if size > 0 else 0,
                "content_type": content_type,
            }
        except Exception as e:
            self.logger.warning(f"Failed to get image info for {url}: {e}")
            return {"url": url, "error": str(e)}
