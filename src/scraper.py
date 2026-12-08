"""
Vinted scraper module for monitoring Nintendo 3DS XL listings
"""

import requests
import time
import logging
from typing import List, Dict, Optional
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import re
from datetime import datetime


class VintedListing:
    """Represents a Vinted listing"""

    def __init__(
        self,
        listing_id: str,
        title: str,
        price: str,
        url: str,
        location: str = "",
        image_url: str = "",
        timestamp: str = "",
    ):
        self.listing_id = listing_id
        self.title = title
        self.price = price
        self.url = url
        self.location = location
        self.image_url = image_url
        self.timestamp = timestamp or datetime.now().isoformat()

    def to_dict(self) -> Dict:
        """Convert listing to dictionary"""
        return {
            "listing_id": self.listing_id,
            "title": self.title,
            "price": self.price,
            "url": self.url,
            "location": self.location,
            "image_url": self.image_url,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "VintedListing":
        """Create listing from dictionary"""
        return cls(
            listing_id=data["listing_id"],
            title=data["title"],
            price=data["price"],
            url=data["url"],
            location=data.get("location", ""),
            image_url=data.get("image_url", ""),
            timestamp=data.get("timestamp", ""),
        )


class VintedScraper:
    """Scraper for Vinted listings"""

    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.session = requests.Session()
        self._setup_session()

    def _setup_session(self):
        """Setup requests session with headers"""
        self.session.headers.update(self.config.headers)
        self.session.headers["User-Agent"] = self.config.user_agent
        self._last_session_refresh = time.time()

    def _refresh_session_if_needed(self):
        """Refresh session periodically to avoid rate limiting"""
        current_time = time.time()
        # Refresh session every 5 minutes or if it's the first request
        if (
            not hasattr(self, "_last_session_refresh")
            or (current_time - self._last_session_refresh) > 300
        ):
            self.logger.info("Refreshing session to avoid rate limiting")
            self.session.close()
            self.session = requests.Session()
            self._setup_session()
            # Add a small delay to be respectful
            time.sleep(1)

    def scrape_listings(self) -> List[VintedListing]:
        """Scrape listings from Vinted URL"""
        try:
            self.logger.info(
                f"Starting scrape_listings - URL: {self.config.vinted_url}"
            )
            # Refresh session periodically to avoid rate limiting
            self._refresh_session_if_needed()

            if self.config.use_playwright:
                self.logger.info("Using Playwright for scraping")
                return self._scrape_with_playwright()
            else:
                self.logger.info("Using requests for scraping")
                return self._scrape_with_requests()
        except Exception as e:
            self.logger.error(f"Error scraping listings: {e}")
            return []

    def _scrape_with_requests(self) -> List[VintedListing]:
        """Scrape using requests and BeautifulSoup"""
        listings = []

        for attempt in range(self.config.max_retries):
            try:
                self.logger.info(
                    f"Scraping attempt {attempt + 1}/{self.config.max_retries}"
                )

                # Add random delay to avoid being detected as a bot
                if attempt > 0:
                    delay = 2**attempt + (
                        attempt * 0.5
                    )  # Exponential backoff with jitter
                    self.logger.info(f"Waiting {delay:.1f} seconds before retry...")
                    time.sleep(delay)

                response = self.session.get(
                    self.config.vinted_url, timeout=self.config.timeout_seconds
                )
                response.raise_for_status()

                # Check if we got a valid response
                if len(response.content) < 1000:  # Suspiciously small response
                    self.logger.warning(
                        f"Received suspiciously small response ({len(response.content)} bytes)"
                    )
                    continue

                soup = BeautifulSoup(response.content, "html.parser")
                self.logger.info(
                    f"Parsed HTML content, length: {len(response.content)} bytes"
                )
                listings = self._parse_listings_from_html(soup)

                if listings:
                    self.logger.info(f"Successfully scraped {len(listings)} listings")
                    break
                else:
                    self.logger.warning("No listings found in HTML")
                    # Log some debug info about the HTML
                    self.logger.debug(
                        f"HTML content preview: {response.content[:500]}..."
                    )
                    # If no listings found, try refreshing session for next attempt
                    if attempt < self.config.max_retries - 1:
                        self.logger.info("Refreshing session for next attempt")
                        self._refresh_session_if_needed()

            except requests.RequestException as e:
                self.logger.warning(f"Request failed (attempt {attempt + 1}): {e}")
                if attempt < self.config.max_retries - 1:
                    # Refresh session on request failure
                    self._refresh_session_if_needed()
                else:
                    self.logger.error("All scraping attempts failed")

        return listings

    def _parse_listings_from_html(self, soup: BeautifulSoup) -> List[VintedListing]:
        """Parse listings from HTML soup"""
        listings = []

        # Try multiple selectors as Vinted's structure may vary
        selectors = [
            'div[data-testid="item"]',
            ".feed-grid__item",
            ".item-box",
            'article[data-testid="item"]',
            ".c-item-box",
        ]

        items = []
        for selector in selectors:
            items = soup.select(selector)
            self.logger.info(f"Tried selector '{selector}': found {len(items)} items")
            if items:
                self.logger.info(f"Using selector: {selector}")
                break

        if not items:
            self.logger.warning("No items found with any selector")
            self.logger.info("Available selectors in HTML:")
            # Log some sample elements to help debug
            all_divs = soup.find_all("div")[:10]  # First 10 divs
            for i, div in enumerate(all_divs):
                classes = div.get("class", [])
                data_testid = div.get("data-testid", "")
                self.logger.info(
                    f"  Div {i}: classes={classes}, data-testid='{data_testid}'"
                )
            return listings

        for item in items:
            try:
                listing = self._extract_listing_from_item(item)
                if listing:
                    listings.append(listing)
            except Exception as e:
                self.logger.warning(f"Error parsing item: {e}")
                continue

        return listings

    def _extract_listing_from_item(self, item) -> Optional[VintedListing]:
        """Extract listing information from HTML item"""
        try:
            # Extract listing ID from various possible attributes
            listing_id = None
            for attr in ["data-item-id", "data-id", "id"]:
                if item.get(attr):
                    listing_id = item.get(attr)
                    break

            if not listing_id:
                # Try to extract from URL
                link_elem = item.find("a", href=True)
                if link_elem:
                    href = link_elem["href"]
                    id_match = re.search(r"/items/(\d+)", href)
                    if id_match:
                        listing_id = id_match.group(1)

            if not listing_id:
                return None

            # Extract title
            title_elem = item.find(["h3", "h2", "h1"]) or item.find(
                class_=re.compile(r"title|name")
            )
            title = title_elem.get_text(strip=True) if title_elem else "Unknown Title"

            # Clean up title - remove any price information that might be mixed in
            if title and re.search(r"€\s*\d+", title):
                # If title contains price, we'll extract it separately in the price section
                pass

            # Extract price - try multiple approaches
            price = "Unknown Price"

            # Method 1: Look for elements with price-related classes
            price_elem = item.find(class_=re.compile(r"price|cost|amount|money"))
            if price_elem:
                price = price_elem.get_text(strip=True)

            # Method 2: Look for text containing Euro symbol and numbers
            if price == "Unknown Price":
                price_text_elem = item.find(text=re.compile(r"€\s*\d+"))
                if price_text_elem:
                    price = price_text_elem.strip()

            # Method 3: Look for any element containing price pattern
            if price == "Unknown Price":
                all_text = item.get_text()
                price_match = re.search(r"€\s*\d+(?:,\d+)?", all_text)
                if price_match:
                    price = price_match.group(0)

            # Method 4: Check if title contains price (fallback)
            if price == "Unknown Price" and title and re.search(r"€\s*\d+", title):
                price_match = re.search(r"€\s*\d+(?:,\d+)?", title)
                if price_match:
                    price = price_match.group(0)
                    # Remove price from title if it's at the beginning
                    title = re.sub(r"^€\s*\d+(?:,\d+)?\s*", "", title).strip()

            # Extract URL
            link_elem = item.find("a", href=True)
            if link_elem:
                url = urljoin("https://www.vinted.at", link_elem["href"])
            else:
                url = f"https://www.vinted.at/items/{listing_id}"

            # Extract location - try multiple approaches
            location = ""

            # Method 1: Look for elements with location-related classes
            location_elem = item.find(class_=re.compile(r"location|city|place|address"))
            if location_elem:
                location = location_elem.get_text(strip=True)

            # Method 2: Look for text patterns that might indicate location
            if not location:
                all_text = item.get_text()
                # Look for common location patterns (this is a basic approach)
                location_patterns = [
                    r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*",  # City names
                ]
                for pattern in location_patterns:
                    matches = re.findall(pattern, all_text)
                    if matches:
                        # Filter out common non-location words
                        filtered_matches = [
                            m
                            for m in matches
                            if m not in ["Nintendo", "Console", "Game", "Accessory"]
                        ]
                        if filtered_matches:
                            location = filtered_matches[0]
                            break

            # Extract image URL
            img_elem = item.find("img")
            image_url = img_elem.get("src", "") if img_elem else ""

            return VintedListing(
                listing_id=listing_id,
                title=title,
                price=price,
                url=url,
                location=location,
                image_url=image_url,
            )

        except Exception as e:
            self.logger.warning(f"Error extracting listing data: {e}")
            return None

    def _scrape_with_playwright(self) -> List[VintedListing]:
        """Scrape using Playwright for JavaScript-heavy pages"""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.logger.error(
                "Playwright not installed. Install with: pip install playwright"
            )
            return self._scrape_with_requests()

        listings = []

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    user_agent=self.config.user_agent,
                    viewport={"width": 1920, "height": 1080},
                )
                page = context.new_page()

                # Navigate to the page
                self.logger.info("Loading page with Playwright...")
                page.goto(
                    self.config.vinted_url, timeout=self.config.timeout_seconds * 1000
                )

                # Wait for listings to load
                page.wait_for_selector(
                    '[data-testid="item"], .feed-grid__item, .item-box', timeout=10000
                )

                # Get page content
                content = page.content()
                soup = BeautifulSoup(content, "html.parser")
                listings = self._parse_listings_from_html(soup)

                browser.close()

            except Exception as e:
                self.logger.error(f"Playwright scraping failed: {e}")
                if "browser" in locals():
                    browser.close()

        return listings
