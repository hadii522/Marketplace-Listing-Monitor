#!/usr/bin/env python3
"""
Vinted Sniping Bot - Main Entry Point
"""

import sys
import os
import argparse
import logging
from pathlib import Path

# Add src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from src.bot import VintedBot
from src.config import Config


def setup_basic_logging():
    """Setup basic logging before config is loaded"""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Vinted Sniping Bot")
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to configuration file (default: config.json)",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Run a single test cycle instead of continuous monitoring",
    )
    parser.add_argument(
        "--test-notification",
        action="store_true",
        help="Send a test notification and exit",
    )
    parser.add_argument(
        "--status", action="store_true", help="Show bot status and configuration"
    )
    parser.add_argument(
        "--reset-seen",
        action="store_true",
        help="Reset all seen listings (use with caution)",
    )

    args = parser.parse_args()

    # Setup basic logging
    setup_basic_logging()
    logger = logging.getLogger(__name__)

    try:
        # Check if config file exists
        if not Path(args.config).exists():
            logger.error(f"Configuration file not found: {args.config}")
            logger.info(
                "Please copy config.json.example to config.json and configure it"
            )
            return 1

        # Initialize bot
        logger.info(f"Loading configuration from: {args.config}")
        bot = VintedBot(args.config)

        # Handle different modes
        if args.test_notification:
            logger.info("Sending test notification...")
            success = bot.notifier.test_notification()
            if success:
                logger.info("Test notification sent successfully!")
                return 0
            else:
                logger.error("Failed to send test notification")
                return 1

        elif args.status:
            status = bot.get_status()
            logger.info("Bot Status:")
            for key, value in status.items():
                logger.info(f"  {key}: {value}")
            return 0

        elif args.reset_seen:
            logger.warning("Resetting all seen listings...")
            bot.tracker.reset_seen_listings()
            logger.info("All seen listings have been reset")
            return 0

        elif args.test:
            logger.info("Running single test cycle...")
            success = bot.run_once()
            if success:
                logger.info("Test cycle completed successfully!")
                return 0
            else:
                logger.error("Test cycle failed")
                return 1

        else:
            # Normal operation - start continuous monitoring
            logger.info("Starting continuous monitoring...")
            bot.start()
            return 0

    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        return 0

    except Exception as e:
        logger.error(f"Fatal error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
