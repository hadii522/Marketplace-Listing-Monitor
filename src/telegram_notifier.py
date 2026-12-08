"""
Telegram notification system for Vinted bot
"""

import requests
import logging
from typing import Optional
from datetime import datetime
import json


class TelegramNotifier:
    """Handles Telegram notifications"""

    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.base_url = f"https://api.telegram.org/bot{self.config.telegram_bot_token}"

        # Test connection on initialization
        # Connection checks are explicit; construction never contacts Telegram.

    def _test_connection(self) -> bool:
        """Test Telegram bot connection"""
        try:
            response = requests.get(f"{self.base_url}/getMe", timeout=10)
            if response.status_code == 200:
                bot_info = response.json()
                if bot_info.get("ok"):
                    self.logger.info(
                        f"Telegram bot connected: {bot_info['result']['username']}"
                    )
                    return True
                else:
                    self.logger.error(
                        f"Telegram API error: {bot_info.get('description', 'Unknown error')}"
                    )
            else:
                self.logger.error(
                    f"Failed to connect to Telegram API: HTTP {response.status_code}"
                )
        except Exception as e:
            self.logger.error("Telegram connection check failed (details redacted)")

        return False

    def send_listing_notification(self, listing) -> bool:
        """Send notification for a new listing"""
        try:
            message = self._format_message(listing)
            return self._send_message(message)
        except Exception as e:
            self.logger.error(f"Error sending listing notification: {e}")
            return False

    def _format_message(self, listing) -> str:
        """Format notification message"""
        try:
            # Format timestamp
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            # Use the configured notification format
            message = self.config.notification_format.format(
                price=listing.price,
                location=listing.location or "Unknown",
                url=listing.url,
                timestamp=timestamp,
                title=listing.title,
            )

            return message

        except Exception as e:
            self.logger.warning(f"Error formatting message, using fallback: {e}")
            # Fallback message format
            return (
                f"🎮 New Nintendo 3DS XL listing found!\n\n"
                f"💰 Price: {listing.price}\n"
                f"📍 Location: {listing.location or 'Unknown'}\n"
                f"🔗 Link: {listing.url}\n\n"
                f"⏰ Found at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )

    def _send_message(self, message: str) -> bool:
        """Send message to Telegram"""
        try:
            payload = {
                "chat_id": self.config.telegram_chat_id,
                "text": message,
                "disable_web_page_preview": False,
            }

            response = requests.post(
                f"{self.base_url}/sendMessage", json=payload, timeout=30
            )

            if response.status_code == 200:
                result = response.json()
                if result.get("ok"):
                    self.logger.info("Telegram notification sent successfully")
                    return True
                else:
                    self.logger.error(
                        f"Telegram API error: {result.get('description', 'Unknown error')}"
                    )
            else:
                self.logger.error(
                    f"Failed to send Telegram message: HTTP {response.status_code}"
                )

        except Exception as e:
            self.logger.error("Telegram request failed (details redacted)")

        return False

    def send_status_message(self, message: str) -> bool:
        """Send a status/info message"""
        try:
            return self._send_message(f"🤖 Vinted Bot Status: {message}")
        except Exception as e:
            self.logger.error(f"Error sending status message: {e}")
            return False

    def send_error_message(self, error_msg: str) -> bool:
        """Send an error notification"""
        try:
            message = f"❌ Vinted Bot Error: {error_msg}\n\n⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            return self._send_message(message)
        except Exception as e:
            self.logger.error(f"Error sending error message: {e}")
            return False

    def test_notification(self) -> bool:
        """Send a test notification"""
        try:
            test_message = (
                f"✅ Vinted Bot Test Notification\n\n"
                f"Bot is working correctly!\n"
                f"⏰ Test time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )

            return self._send_message(test_message)
        except Exception as e:
            self.logger.error(f"Error sending test notification: {e}")
            return False
