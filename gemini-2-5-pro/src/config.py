import os
from dotenv import load_dotenv

load_dotenv()

OTODOM_URL = os.getenv("OTODOM_URL")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL_NAME = os.getenv("OPENROUTER_MODEL_NAME")
REMOTE_DEBUGGING_PORT = os.getenv("REMOTE_DEBUGGING_PORT")
