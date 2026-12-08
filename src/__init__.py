"""
Vinted Sniping Bot - Source Package
"""

__version__ = "1.0.0"
__author__ = "Vinted Bot Developer"
__description__ = (
    "A bot for monitoring Vinted listings and sending Telegram notifications"
)

from .bot import VintedBot
from .config import Config
from .scraper import VintedScraper, VintedListing
from .telegram_notifier import TelegramNotifier
from .listing_tracker import ListingTracker

__all__ = [
    "VintedBot",
    "Config",
    "VintedScraper",
    "VintedListing",
    "TelegramNotifier",
    "ListingTracker",
]
