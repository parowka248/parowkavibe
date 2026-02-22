import json
import time
import os
import sys

from scraper import get_browser, extract_offer_links, get_page_details, go_to_next_page, extract_offer_id
from evaluator import init_client, evaluate_offer, extract_images_from_html
from storage import load_json, save_json, create_offer_dir, download_image

def main():
    # Load config
    try:
        with open('config.json', 'r', encoding='utf-8') as f:
            config = json.load(f)
    except FileNotFoundError:
        print("config.json not found. Creating a default one.")
        sys.exit(1)

    api_key = config.get("openrouter_api_key")
    if not api_key or api_key == "YOUR_OPENROUTER_API_KEY":
        print("Please set your openrouter_api_key in config.json")
        sys.exit(1)

    model = config.get("llm_model", "anthropic/claude-3.5-sonnet")
    criteria = config.get("evaluation_criteria", "")
    urls = config.get("search_urls", [])
    max_pages = config.get("max_pages", 3)
    
    # Initialize OpenRouter Client
    llm_client = init_client(api_key)

    # Load seen offers
    seen_offers_path = 'seen_offers.json'
    seen_offers = load_json(seen_offers_path)

    # Initialize Browser
    headless = config.get("selenium", {}).get("headless", True)
    port = config.get("selenium", {}).get("remote_debugging_port", 9222)
    driver = get_browser(headless=headless, debug_port=port)
    if not driver:
        print("Driver failed to initialize.")
        sys.exit(1)

    try:
        for search_url in urls:
            print(f"Opening search URL: {search_url}")
            driver.get(search_url)
            time.sleep(5) # Allow Cloudflare/Datadome checks to pass
            
            # Dismiss cookies if present
            try:
                accept_btn = driver.find_element("id", "onetrust-accept-btn-handler")
                accept_btn.click()
                time.sleep(1)
            except:
                pass

            for page in range(1, max_pages + 1):
                print(f"--- Processing Page {page} ---")
                
                # Extract links
                links = extract_offer_links(driver)
                print(f"Found {len(links)} links on this page.")
                
                new_links = []
                for link in links:
                    offer_id = extract_offer_id(link)
                    if offer_id not in seen_offers:
                        new_links.append((offer_id, link))

                print(f"Found {len(new_links)} NEW offers to process.")

                # Process each new offer
                for offer_id, link in new_links:
                    print(f"Processing new offer: {offer_id}")
                    
                    try:
                        # Extract data
                        details = get_page_details(driver, link)
                        
                        # Use LLM for evaluation
                        evaluation = evaluate_offer(
                            llm_client,
                            model,
                            criteria,
                            details['title'],
                            details['metadata'],
                            details['description']
                        )

                        # Check for images (either from JSON fastpath or LLM fallback)
                        images = details.get('images')
                        if not images and details.get('html_for_images'):
                            # Fallback to LLM extraction if JSON extraction failed
                            images = extract_images_from_html(llm_client, model, details['html_for_images'])
                        
                        if not images:
                            images = []

                        # Save output
                        dir_path = create_offer_dir(offer_id, details['title'])
                        
                        output_data = {
                            "id": offer_id,
                            "url": link,
                            "title": details['title'],
                            "price": details['price'],
                            "metadata": details['metadata'],
                            "description": details['description'],
                            "evaluation": evaluation,
                            "images_found": len(images)
                        }
                        
                        json_path = os.path.join(dir_path, "opis-metadane-i-ocena.json")
                        save_json(json_path, output_data)
                        
                        # Download images
                        for idx, img_url in enumerate(images[:10]): # Limit to 10 images max per offer
                            ext = img_url.split('.')[-1].split('?')[0] # Get extension
                            if len(ext) > 4: ext = "jpg" # Default if weird url
                            img_path = os.path.join(dir_path, f"zdjecie{idx+1}.{ext}")
                            download_image(img_url, img_path)

                        # Mark as seen
                        seen_offers.append(offer_id)
                        save_json(seen_offers_path, seen_offers)
                        
                        print(f"Finished {offer_id}. Score: {evaluation.get('score')}/10")
                        
                    except Exception as e:
                        print(f"Error processing {link}: {e}")
                    
                    # Back to search results (we need to navigate back or open in new tab)
                    driver.get(search_url)
                    time.sleep(2)

                # Pagination
                if page < max_pages:
                    has_next = go_to_next_page(driver)
                    if not has_next:
                        print("No more pages found. Ending search for this URL.")
                        break

    finally:
        driver.quit()
        print("Browser closed. Run complete.")

if __name__ == "__main__":
    main()
