import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# OpenRouter Configuration
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4-turbo")

# Platform Credentials
OTODOM_EMAIL = os.getenv("OTODOM_EMAIL")
OTODOM_PASSWORD = os.getenv("OTODOM_PASSWORD")
OLX_EMAIL = os.getenv("OLX_EMAIL")
OLX_PASSWORD = os.getenv("OLX_PASSWORD")

# Search Configuration
LOCATION = os.getenv("LOCATION", "Warsaw")
MAX_PRICE = int(os.getenv("MAX_PRICE", "200000"))
PROPERTY_TYPES = os.getenv("PROPERTY_TYPES", "plot,house,farm").split(",")
RESULTS_PER_RUN = int(os.getenv("RESULTS_PER_RUN", "10"))

# Selenium Configuration
CHROME_DEBUG_PORT = 9222
HEADLESS = True

# Directories
DATA_DIR = "data"
RESULTS_DIR = "results"
