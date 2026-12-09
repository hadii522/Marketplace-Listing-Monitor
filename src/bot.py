"""
Main Vinted Sniping Bot
"""

import time
import logging
import signal
import sys
from datetime import datetime
from typing import Optional

from .config import Config
from .scraper import VintedScraper
from .telegram_notifier import TelegramNotifier
from .listing_tracker import ListingTracker


class VintedBot:
    """Main bot class that coordinates all components"""

    def __init__(self, config_path: str = "config.json"):
        self.config = Config(config_path)
        self.running = False
        self.logger = self._setup_logging()

        # Initialize components
        self.scraper = VintedScraper(self.config)
        self.notifier = TelegramNotifier(self.config)
        self.tracker = ListingTracker(self.config)

        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        self.logger.info("Vinted Bot initialized successfully")

    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration"""
        # Ensure log directory exists
        self.config.ensure_directories()

        # Create logger
        logger = logging.getLogger("vinted_bot")
        logger.setLevel(getattr(logging, self.config.log_level.upper()))

        # Remove existing handlers
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)

        # Create formatters
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

        # File handler with rotation
        from logging.handlers import RotatingFileHandler

        file_handler = RotatingFileHandler(
            self.config.log_file,
            maxBytes=self.config.max_log_file_size_mb * 1024 * 1024,
            backupCount=self.config.log_backup_count,
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        return logger

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.logger.info(f"Received signal {signum}, shutting down gracefully...")
        self.stop()

    def start(self):
        """Start the bot"""
        self.logger.info("Starting Vinted Bot...")
        self.running = True

        # Send startup notification
        try:
            self.notifier.send_status_message(
                "Bot started and monitoring for new listings"
            )
        except Exception as e:
            self.logger.warning(f"Failed to send startup notification: {e}")

        # Send test notification to verify setup
        try:
            if not self.notifier.test_notification():
                self.logger.warning(
                    "Test notification failed - check Telegram configuration"
                )
        except Exception as e:
            self.logger.warning(f"Failed to send test notification: {e}")

        try:
            self._main_loop()
        except Exception as e:
            self.logger.error(f"Fatal error in main loop: {e}")
            self.notifier.send_error_message(f"Bot crashed: {str(e)}")
            raise
        finally:
            self.stop()

    def stop(self):
        """Stop the bot"""
        if self.running:
            self.logger.info("Stopping Vinted Bot...")
            self.running = False
            self.notifier.send_status_message("Bot stopped")

    def _main_loop(self):
        """Main monitoring loop"""
        consecutive_errors = 0
        max_consecutive_errors = 5

        while self.running:
            try:
                # Add a small delay before each cycle to be respectful
                time.sleep(2)
                self.logger.info("Starting scraping cycle...")
                cycle_start = datetime.now()

                # Scrape current listings
                current_listings = self.scraper.scrape_listings()

                if not current_listings:
                    self.logger.info("Catalog is empty; polling will continue")
                    consecutive_errors = 0
                else:
                    # Detect new listings
                    new_listings = self.tracker.detect_new_listings(current_listings)

                    # Send notifications for new listings
                    for listing in new_listings:
                        success = self.notifier.send_listing_notification(listing)
                        if success:
                            self.tracker.mark_delivered(listing)
                            self.logger.info(
                                f"Notification sent for listing: {listing.listing_id}"
                            )
                        else:
                            self.logger.error(
                                f"Failed to send notification for listing: {listing.listing_id}"
                            )

                    # Reset error counter on successful cycle
                    consecutive_errors = 0

                # Log cycle statistics
                cycle_duration = (datetime.now() - cycle_start).total_seconds()
                stats = self.tracker.get_stats()
                self.logger.info(
                    f"Cycle completed in {cycle_duration:.2f}s. "
                    f"Found {len(current_listings)} listings, "
                    f"total tracked: {stats['total_seen']}"
                )

                # Check for too many consecutive errors
                if consecutive_errors >= max_consecutive_errors:
                    error_msg = f"Too many consecutive errors ({consecutive_errors}), stopping bot"
                    self.logger.error(error_msg)
                    self.notifier.send_error_message(error_msg)
                    break

                # Wait before next cycle
                if self.running:
                    self._wait_for_next_cycle()

            except KeyboardInterrupt:
                self.logger.info("Received keyboard interrupt")
                break
            except Exception as e:
                consecutive_errors += 1
                self.logger.error(
                    f"Error in main loop (attempt {consecutive_errors}): {e}"
                )

                if consecutive_errors >= max_consecutive_errors:
                    error_msg = f"Too many consecutive errors, stopping bot: {str(e)}"
                    self.logger.error(error_msg)
                    self.notifier.send_error_message(error_msg)
                    break

                # Wait a bit before retrying
                if self.running:
                    time.sleep(min(30, consecutive_errors * 5))

    def _wait_for_next_cycle(self):
        """Wait for the next scraping cycle"""
        wait_time = self.config.check_interval
        self.logger.info(f"Waiting {wait_time} seconds until next check...")

        # Sleep in small increments to allow for graceful shutdown
        slept = 0
        while slept < wait_time and self.running:
            sleep_chunk = min(5, wait_time - slept)
            time.sleep(sleep_chunk)
            slept += sleep_chunk

    def run_once(self) -> bool:
        """Run a single scraping cycle (useful for testing)"""
        try:
            self.logger.info("Running single scraping cycle...")

            current_listings = self.scraper.scrape_listings()
            if not current_listings:
                self.logger.info("Catalog is empty; collection succeeded")
                return True

            new_listings = self.tracker.detect_new_listings(current_listings)

            delivered = True
            for listing in new_listings:
                if self.notifier.send_listing_notification(listing):
                    self.tracker.mark_delivered(listing)
                else:
                    delivered = False

            self.logger.info(
                f"Single cycle completed. Found {len(new_listings)} new listings"
            )
            return delivered

        except Exception as e:
            self.logger.error(f"Error in single run: {e}")
            return False

    def get_status(self) -> dict:
        """Get bot status information"""
        stats = self.tracker.get_stats()
        return {
            "running": self.running,
            "config_file": self.config.config_path,
            "check_interval": self.config.check_interval,
            "total_tracked_listings": stats["total_seen"],
            "log_file": self.config.log_file,
            "vinted_url": self.config.vinted_url,
        }
