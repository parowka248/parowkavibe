import time
import re
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
import json

def get_browser(headless=True, debug_port=9222):
    options = uc.ChromeOptions()
    if headless:
        options.add_argument('--headless')
    options.add_argument(f'--remote-debugging-port={debug_port}')
    options.add_argument('--disable-gpu')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')

    try:
        driver = uc.Chrome(options=options)
        return driver
    except Exception as e:
        print(f"Failed to initialize Chrome: {e}")
        return None

def extract_offer_id(url):
    # Otodom ID format usually like /oferta/...-ID...
    match = re.search(r'-ID([^.?]+)', url)
    if match:
        return match.group(1)
    
    # Generic fallback
    return url.split('/')[-1].split('-')[0][:15]

def extract_offer_links(driver):
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    links = []
    
    # Try finding otodom links
    for a in soup.find_all('a', href=True):
        href = a['href']
        if '/oferta/' in href:
            if href.startswith('/'):
                href = 'https://www.otodom.pl' + href
            links.append(href)
    
    return list(set(links)) # Unique links

def get_page_details(driver, url):
    print(f"Loading details for: {url}")
    driver.get(url)
    
    # Random sleep to look human
    time.sleep(2)
    
    try:
        # Wait for either title or some container to be sure it loaded
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, 'h1'))
        )
    except Exception as e:
        print("Timeout waiting for h1 on details page.")

    soup = BeautifulSoup(driver.page_source, 'html.parser')
    
    # Title
    title_elem = soup.find('h1')
    title = title_elem.text.strip() if title_elem else "Brak Tytułu"
    
    # Price
    price = "N/A"
    price_elem = soup.find('strong', {'aria-label': 'Cena'})
    if price_elem:
        price = price_elem.text.strip()
        
    # Metadata (details table)
    metadata = {}
    details_divs = soup.find_all('div', {'role': 'region'})
    for div in details_divs:
        # Looking for key-value pairs
        if 'Szczegóły' in div.text:
            items = div.find_all('div', class_=re.compile(r'css-.*'))
            for item in items:
                text_parts = item.get_text(separator='|').split('|')
                if len(text_parts) >= 2:
                    metadata[text_parts[0]] = text_parts[1]
                    
    # Description
    description = ""
    desc_elem = soup.find('div', {'data-cy': 'adPageAdDescription'})
    if desc_elem:
        description = desc_elem.get_text(separator='\n', strip=True)
        
    # Extract minimal HTML for image scraping
    # We want script tags with __NEXT_DATA__ where React stores all images
    next_data = soup.find('script', id='__NEXT_DATA__')
    image_chunk = ""
    if next_data:
        try:
            # We don't send the full JSON, just the substring around "images"
            raw_json = json.loads(next_data.string)
            props = raw_json.get('props', {}).get('pageProps', {}).get('ad', {})
            images = props.get('images', [])
            image_chunk = json.dumps([img.get('large') for img in images if img.get('large')])
            # Return images immediately to avoid LLM call if possible
            if image_chunk and image_chunk != "[]":
               return {
                   "title": title,
                   "price": price,
                   "metadata": metadata,
                   "description": description,
                   "images": json.loads(image_chunk)
               }
        except:
            pass

    # If the JSON extraction failed, grab the gallery HTML chunk
    gallery = soup.find('div', {'data-cy': 'adPhotos'})
    if gallery:
        image_chunk = str(gallery)[:15000]

    return {
        "title": title,
        "price": price,
        "metadata": metadata,
        "description": description,
        "html_for_images": image_chunk
    }

def go_to_next_page(driver):
    try:
        next_btn = driver.find_element(By.CSS_SELECTOR, 'button[data-cy="pagination.next-page"]')
        if next_btn.is_enabled():
            # Scroll to it
            driver.execute_script("arguments[0].scrollIntoView();", next_btn)
            time.sleep(1)
            next_btn.click()
            time.sleep(3) # Wait for load
            return True
        return False
    except:
        # Check if it's an a tag instead of button
        try:
            next_a = driver.find_element(By.CSS_SELECTOR, 'a[data-cy="pagination.next-page"]')
            if next_a:
                url = next_a.get_attribute('href')
                driver.get(url)
                time.sleep(3)
                return True
        except:
            return False
        return False
