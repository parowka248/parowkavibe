# Property Finder

Automated property search tool for Warsaw and surrounding areas

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Configure your settings:
   - Copy `.env.example` to `.env` and add your API keys
   - Edit `config/search_config.yaml` for search parameters

3. Run:
   ```bash
   python main.py
   ```

## Features

- Automated OTODOM scraping
- LLM-powered property ranking
- Image downloading
- Duplicate detection
- Headless Selenium with remote debugging

## Remote Debugging

Connect to Chrome remotely:
Chrome DevTools: `chrome://inspect` and configure to connect to VPS:9222
Or use SSH tunnel: `ssh -L 9222:localhost:9222 your-vps`