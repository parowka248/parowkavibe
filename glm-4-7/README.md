# Otodom Property Search Automation

Automated property search and ranking tool for Otodom.pl. Scrapes property listings, ranks them using LLM (OpenRouter), and downloads images and metadata.

## Features

- Automated Otodom.pl scraping with configurable search filters
- LLM-based property ranking via OpenRouter API
- Image downloading for each property
- Deduplication - only processes new offers
- Headless Selenium with remote debugging support
- File logging of all operations
- Periodic execution support (cron jobs)

## Installation

1. Install Python 3.9+
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Install Chrome or Firefox (required for Selenium)

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install -y chromium-browser
# or
sudo apt-get install -y firefox-esr
```

**CentOS/RHEL:**
```bash
sudo yum install -y chromium
# or
sudo yum install -y firefox
```

## Configuration

1. Copy `.env.example` to `.env` and add your OpenRouter API key:

```bash
cp .env.example .env
# Edit .env and add: OPENROUTER_API_KEY=your-actual-api-key
```

2. Edit `config.yaml` to customize:
   - Search filters (location, property type, price range, etc.)
   - OpenRouter API settings (model name)
   - Selenium options (headless mode, debugging port)
   - LLM ranking prompt and criteria
   - Storage paths and logging

## Usage

### Basic Usage

Run the script:

```bash
python main.py
```

### With Custom Config

```bash
python main.py /path/to/custom-config.yaml
```

### Remote Debugging

To connect to the browser from your local machine while it runs on the VPS:

1. Ensure `remote_debugging_port` is set in `config.yaml` (default: 9222)
2. SSH tunnel to the VPS:

```bash
ssh -L 9222:localhost:9222 user@your-vps-ip
```

3. Open Chrome on your local machine with remote debugging:

```bash
chrome --remote-debugging-port=9222
```

### Periodic Execution (Cron)

Set up a cron job to run the scraper periodically:

```bash
crontab -e
```

Add a line to run every 6 hours:

```
0 */6 * * * cd /path/to/otodom-scraper && python main.py
```

## Output Structure

```
results/
├── <offer_id>-<sanitized-title>/
│   ├── opis-metadane-i-ocena.json
│   ├── zdjecie1.jpg
│   ├── zdjecie2.jpg
│   └── ...
└── ...

processed_ids.json
otodom_scraper.log
```

### Offer Data JSON

Each `opis-metadane-i-ocena.json` contains:

```json
{
  "id": "offer-id",
  "url": "https://www.otodom.pl/...",
  "title": "Property title",
  "price": "1 500 000 zł",
  "location": "Warszawa, Białołęka",
  "description": "Full property description...",
  "details": {
    "Powierzchnia": "2000 m²",
    "Działka": "5000 m²"
  },
  "images": ["url1", "url2", ...],
  "downloaded_images": ["zdjecie1.jpg", ...],
  "ranking": {
    "score": 8.5,
    "reasoning": "Large plot with existing barn...",
    "key_points": [
      "5000 m² land suitable for workshop",
      "Existing barn building",
      "Good transportation access"
    ],
    "land_suitable": true,
    "buildings_present": true,
    "transportation_good": true
  },
  "scraped_at": "2024-01-15 10:30:00"
}
```

## Configuration Options

### Search Filters

```yaml
otodom:
  search_filters:
    location: "Warszawa"
    property_types: ["dzialka", "dom"]
    min_area: 500
    max_price: 2000000
    has_building: true
```

### OpenRouter LLM

```yaml
openrouter:
  api_key: "your-api-key"
  model: "openai/gpt-4-turbo"
  base_url: "https://openrouter.ai/api/v1"
```

### Selenium

```yaml
selenium:
  headless: true
  remote_debugging_port: 9222
  webdriver: "chrome"
  timeout: 30
```

### Ranking Criteria

Customize the LLM prompt in `config.yaml` under `llm_ranking.scoring_prompt` to match your specific needs.

## Troubleshooting

### Chrome/Driver Issues

If you encounter Chrome driver issues:

```bash
# Reinstall Chrome and dependencies
sudo apt-get install -y chromium-browser chromium-chromedriver
```

### Rate Limiting

Otodom may rate-limit requests. Adjust delays in `config.yaml`:

```yaml
otodom:
  pagination:
    delay_between_pages: 3  # Increase to avoid rate limiting
  detail_page:
    delay_between_offers: 2
```

### Memory Issues

On resource-constrained VPS, reduce `max_pages` or use lighter browsers:

```yaml
selenium:
  webdriver: "firefox"  # Generally lighter than Chrome
otodom:
  pagination:
    max_pages: 2
```

## Security Notes

- Never commit `.env` or `config.yaml` with real API keys to version control
- Use SSH keys for VPS access
- Consider using a proxy if running frequent scrapes
- Respect Otodom's Terms of Service

## License

Use responsibly and respect website terms of service.
