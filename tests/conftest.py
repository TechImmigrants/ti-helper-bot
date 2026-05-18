import sys
import os

# Set required env vars before src/ modules are imported during collection.
# TELEGRAM_BOT_TOKEN is required by config.py at import time.
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "fake_token_for_testing")
os.environ.setdefault("ANTHROPIC_API_KEY", "")

# Make src/ importable as a package root so `from config import ...` works.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
