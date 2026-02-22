import os
import json
import requests
from src.scraper import Scraper
from src.llm_analyzer import LLMAnalyzer
from src.config import OTODOM_URL, REMOTE_DEBUGGING_PORT


def main():
    if not os.path.exists("results"):
        os.makedirs("results")

    processed_urls = set()
    if os.path.exists("processed.txt"):
        with open("processed.txt", "r") as f:
            processed_urls = set(f.read().splitlines())

    scraper = Scraper(REMOTE_DEBUGGING_PORT)
    llm_analyzer = LLMAnalyzer()

    # Pagination: You would need to implement a loop to go through pages
    # For now, it just processes the first 5 listings
    property_urls = scraper.get_property_urls(OTODOM_URL)[:5]

    for url in property_urls:
        if url in processed_urls:
            print(f"Skipping {url} as it has already been processed.")
            continue

        print(f"Processing {url}...")
        details = scraper.get_property_details(url)

        try:
            analysis = llm_analyzer.analyze_property(details["description"])
            score = analysis["score"]
            justification = analysis["justification"]
        except Exception as e:
            print(f"Error analyzing property: {e}")
            score = "N/A"
            justification = "Error during analysis."

        property_id = url.split("/")[-1]
        folder_name = f"results/{property_id}"
        os.makedirs(folder_name, exist_ok=True)

        metadata = {
            "url": url,
            "description": details["description"],
            "score": score,
            "justification": justification,
            "image_urls": details["image_urls"],
        }

        with open(f"{folder_name}/opis-metadane-i-ocena.json", "w") as f:
            json.dump(metadata, f, indent=4)

        for i, img_url in enumerate(details["image_urls"]):
            try:
                img_data = requests.get(img_url).content
                with open(f"{folder_name}/zdjecie{i + 1}.jpg", "wb") as handler:
                    handler.write(img_data)
            except Exception as e:
                print(f"Could not download image {img_url}: {e}")

        processed_urls.add(url)
        with open("processed.txt", "a") as f:
            f.write(url + "\n")

    scraper.close()


if __name__ == "__main__":
    main()
