import json
import os
import requests
import re
import urllib.parse

def load_json(filepath, default=[]):
    if not os.path.exists(filepath):
        return default
    with open(filepath, 'r', encoding='utf-8') as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return default

def save_json(filepath, data):
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def sanitize_filename(name):
    # Remove invalid characters for filenames
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    return name.strip()[:50] # Limit length

def create_offer_dir(offer_id, title):
    safe_title = sanitize_filename(title)
    dir_name = f"results/{offer_id}-{safe_title}"
    if not os.path.exists(dir_name):
        os.makedirs(dir_name)
    return dir_name

def download_image(url, save_path):
    try:
        # Decode URL if needed
        url = urllib.parse.unquote(url)
        response = requests.get(url, stream=True, timeout=10)
        response.raise_for_status()
        with open(save_path, 'wb') as file:
            for chunk in response.iter_content(chunk_size=8192):
                file.write(chunk)
        return True
    except Exception as e:
        print(f"Failed to download {url}: {e}")
        return False
