"""
Configuration management for Vinted Sniping Bot
"""

import json
import os
from typing import Dict, Any
from pathlib import Path


class Config:
    """Configuration loader and manager"""

    def __init__(self, config_path: str = "config.json"):
        self.config_path = config_path
        self._config = self._load_config()
        telegram = self._config.setdefault("telegram", {})
        telegram["bot_token"] = os.getenv(
            "TELEGRAM_BOT_TOKEN", telegram.get("bot_token", "")
        )
        telegram["chat_id"] = os.getenv("TELEGRAM_CHAT_ID", telegram.get("chat_id", ""))
        self._validate_config()

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from JSON file"""
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in configuration file: {e}")

    def _validate_config(self):
        """Validate required configuration fields"""
        required_fields = [
            "vinted.url",
            "vinted.check_interval_seconds",
            "telegram.bot_token",
            "telegram.chat_id",
        ]

        for field in required_fields:
            if not self._get_nested_value(field):
                raise ValueError(f"Missing required configuration field: {field}")

        # Validate Telegram credentials are not default values
        if self.telegram_bot_token == "YOUR_BOT_TOKEN_HERE":
            raise ValueError("Please set your Telegram bot token in config.json")

        if self.telegram_chat_id == "YOUR_CHAT_ID_HERE":
            raise ValueError("Please set your Telegram chat ID in config.json")

    def _get_nested_value(self, key: str) -> Any:
        """Get nested configuration value using dot notation"""
        keys = key.split(".")
        value = self._config

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return None

        return value

    @property
    def vinted_url(self) -> str:
        return self._config["vinted"]["url"]

    @property
    def check_interval(self) -> int:
        return self._config["vinted"]["check_interval_seconds"]

    @property
    def max_retries(self) -> int:
        return self._config["vinted"].get("max_retries", 3)

    @property
    def timeout_seconds(self) -> int:
        return self._config["vinted"].get("timeout_seconds", 30)

    @property
    def telegram_bot_token(self) -> str:
        return self._config["telegram"]["bot_token"]

    @property
    def telegram_chat_id(self) -> str:
        return self._config["telegram"]["chat_id"]

    @property
    def notification_format(self) -> str:
        return self._config["telegram"]["notification_format"]

    @property
    def log_level(self) -> str:
        return self._config["logging"].get("level", "INFO")

    @property
    def log_file(self) -> str:
        return self._config["logging"].get("file", "logs/vinted_bot.log")

    @property
    def max_log_file_size_mb(self) -> int:
        return self._config["logging"].get("max_file_size_mb", 10)

    @property
    def log_backup_count(self) -> int:
        return self._config["logging"].get("backup_count", 5)

    @property
    def use_playwright(self) -> bool:
        return self._config["scraping"].get("use_playwright", False)

    @property
    def user_agent(self) -> str:
        return self._config["scraping"]["user_agent"]

    @property
    def headers(self) -> Dict[str, str]:
        return self._config["scraping"]["headers"]

    @property
    def seen_listings_file(self) -> str:
        return self._config["data"]["seen_listings_file"]

    @property
    def max_seen_listings(self) -> int:
        return self._config["data"].get("max_seen_listings", 1000)

    def ensure_directories(self):
        """Create necessary directories if they don't exist"""
        # Create logs directory
        log_dir = Path(self.log_file).parent
        log_dir.mkdir(parents=True, exist_ok=True)

        # Create data directory
        data_dir = Path(self.seen_listings_file).parent
        data_dir.mkdir(parents=True, exist_ok=True)

    @property
    def empty_state_selector(self):
        return self._config.get("scraping", {}).get(
            "empty_state_selector", '[data-testid="search-empty-state"], .empty-state'
        )
